/* ============================================================
   ADD MODAL — CRM + SECTOR DYNAMIC FIELDS (PR #4)
   ------------------------------------------------------------
   الحقول الأساسية ثابتة، وحقول قطاع الشركة (التي يقررها SectorContext)
   يرسمها الخادم عبر /customers/api/ui-profile وتُجمع بـ UIEDynamicFields.
   قطاع بلا حقول تخص العملاء لا يعرض أي قسم إضافي.
============================================================ */
window.CustomerAddModal = {

    sectorProfile: null,

    async open() {
        await this.loadSectorProfile();
        UIEModal.open({
            title: "عميل جديد",
            size: "xl",
            closeOnBg: false,
            body: this.renderStaticModal(),
            footer: this.renderFooter(),
            onSubmit: () => CustomerAddModal.save()
        });
    },

    /* ============================================================
       SECTOR PROFILE — يُحمَّل مرة واحدة لكل صفحة
       ============================================================ */
    async loadSectorProfile() {
        if (this.sectorProfile) return this.sectorProfile;
        try {
            const res = await fetch("/customers/api/ui-profile");
            this.sectorProfile = (res && res.ok) ? await res.json() : { count: 0, html: "" };
        } catch (e) {
            this.sectorProfile = { count: 0, html: "" };
        }
        return this.sectorProfile;
    },

    /* ============================================================
       MODAL BODY
       ============================================================ */
    renderStaticModal() {
        const profile = this.sectorProfile || { count: 0, html: "" };
        const dynamicHtml = profile.count > 0 && profile.html
            ? `
                <div class="uie-customer-column">
                    <div class="uie-section-title">بيانات خاصة بالنشاط</div>
                    <div id="customer-dynamic-fields">${profile.html}</div>
                </div>
            `
            : "";

        return `
            <div class="uie-customer-grid">

                <!-- العمود الأساسي فقط -->
                <div class="uie-customer-column">
                    <div class="uie-section-title">المعلومات الأساسية</div>

                    ${this.input("add_name", "اسم العميل", "اكتب اسم العميل…")}
                    ${this.input("add_phone", "الهاتف", "09xxxxxxxx")}
                    ${this.input("add_address", "العنوان", "المدينة، الشارع…")}
                    ${this.input("add_email", "البريد الإلكتروني", "example@mail.com")}

                    <div class="uie-field">
                        <label>الحالة</label>
                        <select id="add_status" class="uie-select">
                            <option value="active">نشط</option>
                            <option value="inactive">غير نشط</option>
                            <option value="vip">VIP</option>
                            <option value="new">جديد</option>
                        </select>
                    </div>

                    <div class="uie-field">
                        <label>الوسوم</label>
                        <input id="add_tags" type="text" class="uie-input" placeholder="مثال: مهم, VIP, مستشفى">
                    </div>
                </div>

                ${dynamicHtml}

            </div>
        `;
    },

    /* ============================================================
       FIELD RENDERERS
       ============================================================ */
    input(id, label, placeholder) {
        return `
            <div class="uie-field">
                <label>${label}</label>
                <input id="${id}" type="text" class="uie-input" placeholder="${placeholder}">
            </div>
        `;
    },

    /* ============================================================
       COLLECT DATA
       ============================================================ */
    collectDynamic() {
        const root = document.getElementById("uie-modal-body") || document;
        return window.UIEDynamicFields ? UIEDynamicFields.collect(root) : {};
    },

    /* ============================================================
       SAVE CUSTOMER
       ============================================================ */
    save() {
        const payload = {
            name: document.getElementById("add_name").value.trim(),
            phone: document.getElementById("add_phone").value.trim(),
            address: document.getElementById("add_address").value.trim(),
            email: document.getElementById("add_email").value.trim(),
            status: document.getElementById("add_status").value,
            tags: document.getElementById("add_tags").value.trim(),
            dynamic_fields: this.collectDynamic()
        };

        if (!payload.name) {
            UIE.toast.error("اسم العميل مطلوب");
            return;
        }

        fetch("/customers/api/dynamic/add", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        })
        .then(r => r.json())
        .then(res => {
            if (res.ok) {
                UIE.toast.success("تم إضافة العميل بنجاح");
                UIEModal.close();
                if (window.listing) listing.load();
            } else {
                UIE.toast.error(res && res.error ? res.error : "حدث خطأ أثناء الحفظ");
            }
        });
    },

    /* ============================================================
       FOOTER
       ============================================================ */
    renderFooter() {
        return [
            { label: "إلغاء", type: "light", action: "close" },
            { label: "حفظ", type: "primary", action: "submit" }
        ];
    },

    close() {
        UIEModal.close();
    }
};
