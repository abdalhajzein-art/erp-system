/* ============================================================
   UIE — CUSTOMER VIEW ENGINE (Material Calm PRO)
   Abd & Copilot — V3
============================================================ */

const customerView = {

    id: null,
    data: null,
    timeline: [],

    async init(customerId) {
        this.id = customerId;
        await this.loadCustomer();
        await this.loadTimeline();
    },

    async loadCustomer() {
        try {
            const res = await fetch(`/customers/api/details/${this.id}`);
            this.data = await res.json();
        } catch (err) {
            console.error("Customer load error:", err);
        }
    },

    async loadTimeline() {
        const container = document.getElementById("timelineContainer");
        if (!container) return;

        try {
            const res = await fetch(`/customers/api/${this.id}/timeline`);
            const json = await res.json();

            this.timeline = json.items || [];
            this.renderTimeline();
        } catch (err) {
            console.error("Timeline load error:", err);
            container.innerHTML = `<p class="uie-empty-text">تعذر تحميل السجل.</p>`;
        }
    },

    renderTimeline() {
        const container = document.getElementById("timelineContainer");
        if (!container) return;

        if (!this.timeline.length) {
            container.innerHTML = `<p class="uie-empty-text">لا يوجد أي نشاطات بعد.</p>`;
            return;
        }

        container.innerHTML = this.timeline
            .map(item => this.renderTimelineItem(item))
            .join("");
    },

    renderTimelineItem(item) {
        return `
            <div class="uie-timeline-item">
                <div class="uie-timeline-dot"></div>
                <div class="uie-timeline-content">
                    <div class="uie-timeline-title">${item.title}</div>
                    <div class="uie-timeline-text">${item.text}</div>
                    <div class="uie-timeline-date">${item.created_at}</div>
                </div>
            </div>
        `;
    },

    async addNote() {
        const text = await (window.UIE && window.UIE.prompt ? window.UIE.prompt({ message: "أدخل الملاحظة:" }) : window.prompt("أدخل الملاحظة:"));
        if (!text || !text.trim()) return;

        await this.addTimelineEvent("ملاحظة", text.trim());
        this.loadTimeline();
    },

    async addTimelineEvent(title, text) {
        try {
            await fetch(`/customers/api/${this.id}/timeline`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ title, text })
            });
        } catch (err) {
            console.error("Timeline event error:", err);
        }
    },

    async call(phone) {
        if (!phone) {
            (window.UIE && window.UIE.notify ? window.UIE.notify.info("لا يوجد رقم هاتف للاتصال.") : console.info("لا يوجد رقم هاتف للاتصال."));
            return;
        }

        await this.addTimelineEvent("اتصال", `تم الاتصال على الرقم ${phone}`);
        window.location.href = `tel:${phone}`;
    },

    async whatsapp(phone) {
        if (!phone) {
            (window.UIE && window.UIE.notify ? window.UIE.notify.info("لا يوجد رقم هاتف لإرسال رسالة.") : console.info("لا يوجد رقم هاتف لإرسال رسالة."));
            return;
        }

        await this.addTimelineEvent("واتساب", `تم إرسال رسالة واتساب إلى ${phone}`);

        const msg = encodeURIComponent("مرحبًا، كيف يمكنني مساعدتك؟");
        window.open(`https://wa.me/${phone}?text=${msg}`, "_blank");
    },

    /* 🔥 دالة البريد الإلكتروني الجديدة */
    async email(email) {
        if (!email) {
            (window.UIE && window.UIE.notify ? window.UIE.notify.info("لا يوجد بريد إلكتروني لهذا العميل.") : console.info("لا يوجد بريد إلكتروني لهذا العميل."));
            return;
        }

        await this.addTimelineEvent("بريد إلكتروني", `تم فتح تطبيق البريد لإرسال رسالة إلى ${email}`);

        const subject = encodeURIComponent("مراسلة من نظام ERP");
        const body = encodeURIComponent("مرحبًا، كيف يمكنني مساعدتك؟");

        window.location.href = `mailto:${email}?subject=${subject}&body=${body}`;
    },

    async edit() {
        await this.addTimelineEvent("تعديل", "تم فتح نافذة تعديل بيانات العميل");

        if (window.CustomerEditModal) {
            CustomerEditModal.open(this.data);
        }
    },

    async delete() {
        if (!(window.UIE && window.UIE.confirm ? await window.UIE.confirm({ message: "هل أنت متأكد من حذف هذا العميل؟", danger: true }) : window.confirm("هل أنت متأكد من حذف هذا العميل؟"))) return;

        await this.addTimelineEvent("حذف", "تم حذف العميل");

        try {
            const res = await fetch(`/customers/api/delete/${this.id}`, {
                method: "DELETE"
            });

            const json = await res.json();

            if (json.ok) {
                (window.UIE && window.UIE.notify ? window.UIE.notify.info("تم حذف العميل بنجاح.") : console.info("تم حذف العميل بنجاح."));
                window.location.href = "/customers";
            } else {
                (window.UIE && window.UIE.notify ? window.UIE.notify.info("حدث خطأ أثناء الحذف.") : console.info("حدث خطأ أثناء الحذف."));
            }
        } catch (err) {
            console.error("Delete error:", err);
            (window.UIE && window.UIE.notify ? window.UIE.notify.info("تعذر حذف العميل.") : console.info("تعذر حذف العميل."));
        }
    },

    async reload() {
        await this.loadCustomer();
        await this.loadTimeline();
    }
};