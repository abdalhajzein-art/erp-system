/* ============================================================
   EDIT MODAL — CRM + SECTOR DYNAMIC FIELDS (PR #4)
   ------------------------------------------------------------
   يعرض حقول قطاع الشركة (core/dna/sector_fields.py) بجانب الحقول الأساسية
   ويعبّئها من customer.dynamic_fields ثم يجمعها بـ UIEDynamicFields.
============================================================ */
window.CustomerEditModal = {

    id: null,

    sectorProfile: null,

    /* ============================================================
       1) OPEN BY ID
    ============================================================ */
    openById(id) {
        this.id = id;

        UIEModal.open({
            title: "تعديل العميل",
            size: "xl",
            closeOnBg: false,
            body: `<div class="uie-customer-modal"><p>جاري تحميل البيانات…</p></div>`
        });

        Promise.all([
            fetch(`/customers/api/details/${id}`).then(r => r.json()),
            this.loadSectorProfile()
        ])
            .then(([res]) => {
                if (!res.ok) {
                    UIE.toast.error("تعذّر تحميل بيانات العميل");
                    return;
                }
                this.open(res.customer);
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
       2) OPEN WITH CUSTOMER DATA
       ============================================================ */
    open(c) {
        UIEModal.open({
            title: "تعديل العميل",
            size: "xl",
            closeOnBg: false,
            body: this.renderStaticModal(c),
            footer: this.renderFooter(),
            onSubmit: () => CustomerEditModal.save()
        });

        const root = document.getElementById("customer-dynamic-fields");
        if (root && window.UIEDynamicFields) {
            UIEDynamicFields.fill(root, c.dynamic_fields || {});
        }
    },

    /* ============================================================
       MODAL BODY
       ============================================================ */
    renderStaticModal(c) {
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

                    ${this.input("edit_name", "اسم العميل", c.name)}
                    ${this.input("edit_phone", "الهاتف", c.phone)}
                    ${this.input("edit_address", "العنوان", c.address)}
                    ${this.input("edit_email", "البريد الإلكتروني", c.email)}

                    <div class="uie-field">
                        <label>الحالة</label>
                        <select id="edit_status" class="uie-select">
                            <option value="active" ${c.status === "active" ? "selected" : ""}>نشط</option>
                            <option value="inactive" ${c.status === "inactive" ? "selected" : ""}>غير نشط</option>
                            <option value="vip" ${c.status === "vip" ? "selected" : ""}>VIP</option>
                            <option value="new" ${c.status === "new" ? "selected" : ""}>جديد</option>
                        </select>
                    </div>

                    <div class="uie-field">
                        <label>الوسوم</label>
                        <input id="edit_tags" type="text" class="uie-input" value="${c.tags || ""}">
                    </div>
                </div>

                ${dynamicHtml}

            </div>
        `;
    },

    /* ============================================================
       FIELD RENDERER
       ============================================================ */
    input(id, label, value) {
        return `
            <div class="uie-field">
                <label>${label}</label>
                <input id="${id}" type="text" class="uie-input" value="${value || ""}">
            </div>
        `;
    },

    /* ============================================================
       COLLECT DYNAMIC FIELDS
       ============================================================ */
    collectDynamic() {
        const root = document.getElementById("uie-modal-body") || document;
        return window.UIEDynamicFields ? UIEDynamicFields.collect(root) : {};
    },

    /* ============================================================
       SAVE (UPDATE)
       ============================================================ */
    save() {
        const payload = {
            name: document.getElementById("edit_name").value.trim(),
            phone: document.getElementById("edit_phone").value.trim(),
            address: document.getElementById("edit_address").value.trim(),
            email: document.getElementById("edit_email").value.trim(),
            status: document.getElementById("edit_status").value,
            tags: document.getElementById("edit_tags").value.trim(),
            dynamic_fields: this.collectDynamic()
        };

        if (!payload.name) {
            UIE.toast.error("اسم العميل مطلوب");
            return;
        }

        fetch(`/customers/api/update/${this.id}`, {
            method: "PUT",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        })
        .then(r => r.json())
        .then(res => {
            if (res.ok) {
                UIE.toast.success("تم حفظ التعديلات بنجاح");
                UIEModal.close();

                if (window.listing) listing.load();
                if (window.customerView?.reload) customerView.reload();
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
            { label: "حفظ التعديلات", type: "primary", action: "submit" }
        ];
    },

    close() {
        UIEModal.close();
    }
};
