// ============================================================
//  Supplier Add Modal — Dynamic UIE Version (Final)
// ============================================================

window.SupplierAddModal = {

    open() {
        UIEModal.open({
            title: "➕ إضافة مورد جديد",
            size: "md",
            closeOnBg: true,
            body: this.renderContent(),
            actions: this.renderActions(),
            onOpen: () => this.initEvents()
        });
    },

    // ============================================================
    //  CONTENT
    // ============================================================
    renderContent() {
        return `
            <div class="supplier-modal">

                <div class="uie-field">
                    <label>اسم المورد</label>
                    <input id="sup_name" class="uie-input" placeholder="اسم المورد">
                </div>

                <div class="uie-field">
                    <label>الشركة</label>
                    <input id="sup_company" class="uie-input" placeholder="اسم الشركة (اختياري)">
                </div>

                <div class="uie-field">
                    <label>الهاتف</label>
                    <input id="sup_phone" class="uie-input" placeholder="09xxxxxxxx">
                </div>

                <div class="uie-field">
                    <label>البريد الإلكتروني</label>
                    <input id="sup_email" class="uie-input" placeholder="example@mail.com">
                </div>

                <div class="uie-field">
                    <label>العنوان</label>
                    <input id="sup_address" class="uie-input" placeholder="المدينة، الشارع…">
                </div>

                <div class="uie-field">
                    <label>ملاحظات</label>
                    <textarea id="sup_notes" class="uie-input" placeholder="ملاحظات إضافية"></textarea>
                </div>

            </div>
        `;
    },

    // ============================================================
    //  ACTION BUTTONS
    // ============================================================
    renderActions() {
        return `
            <button class="uie-btn light" onclick="SupplierAddModal.close()">إلغاء</button>
            <button class="uie-btn primary" onclick="SupplierAddModal.save()">حفظ</button>
        `;
    },

    // ============================================================
    //  INIT EVENTS
    // ============================================================
    initEvents() {
        // لا يوجد أحداث إضافية الآن — جاهز للتوسعة لاحقًا
    },

    // ============================================================
    //  SAVE SUPPLIER
    // ============================================================
    async save() {
        const payload = {
            name: document.getElementById("sup_name")?.value.trim() || "",
            company: document.getElementById("sup_company")?.value.trim() || "",
            phone: document.getElementById("sup_phone")?.value.trim() || "",
            email: document.getElementById("sup_email")?.value.trim() || "",
            address: document.getElementById("sup_address")?.value.trim() || "",
            notes: document.getElementById("sup_notes")?.value.trim() || ""
        };

        if (!payload.name) {
            UIE.toast.error("اسم المورد مطلوب");
            return;
        }

        try {
            const res = await fetch(`/suppliers/api/create`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(payload)
            });

            const data = await res.json();

            if (data.ok) {
                UIE.toast.success("تم إنشاء المورد بنجاح");
                UIEModal.close();
                location.reload();
            } else {
                UIE.toast.error("فشل إنشاء المورد");
            }

        } catch (err) {
            console.error("خطأ في حفظ المورد:", err);
            UIE.toast.error("حدث خطأ أثناء الحفظ");
        }
    },

    close() {
        UIEModal.close();
    }
};