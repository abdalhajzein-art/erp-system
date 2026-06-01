/* ============================================================
   EDIT MODAL — STATIC CRM VERSION (NO DYNAMIC FIELDS)
============================================================ */
window.CustomerEditModal = {

    id: null,

    /* ============================================================
       1) OPEN BY ID
    ============================================================ */
    openById(id) {
        this.id = id;

        UIEModal.open({
            title: "✏️ تعديل العميل",
            size: "xl",
            closeOnBg: false,
            body: `<div class="uie-customer-modal"><p>جاري تحميل البيانات…</p></div>`
        });

        fetch(`/customers/api/details/${id}`)
            .then(r => r.json())
            .then(res => {
                if (!res.ok) {
                    UIE.toast.error("تعذّر تحميل بيانات العميل");
                    return;
                }
                this.open(res.customer);
            });
    },

    /* ============================================================
       2) OPEN WITH CUSTOMER DATA (STATIC ONLY)
    ============================================================ */
    open(c) {
        UIEModal.open({
            title: "✏️ تعديل العميل",
            size: "xl",
            closeOnBg: false,
            body: this.renderStaticModal(c),
            footer: this.renderFooter(),
            onSubmit: () => CustomerEditModal.save()
        });
    },

    /* ============================================================
       STATIC MODAL ONLY — NO DYNAMIC FIELDS
    ============================================================ */
    renderStaticModal(c) {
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
       NO DYNAMIC FIELDS
    ============================================================ */
    collectDynamic() {
        return {}; // لا يوجد ديناميكية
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
            dynamic: {} // ثابت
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
                UIE.toast.error("حدث خطأ أثناء الحفظ");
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