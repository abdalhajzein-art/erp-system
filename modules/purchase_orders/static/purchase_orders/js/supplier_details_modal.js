// ============================================================
//  Supplier Details Modal — UIE Native Version (Final Polished)
// ============================================================

window.SupplierDetailsModal = {

    async open(id) {
        UIEModal.open({
            title: "📇 تفاصيل المورد",
            size: "md",
            closeOnBg: true,
            body: `
                <div class="uie-loading-box">
                    ⏳ جاري جلب بيانات المورد...
                </div>
            `,
            onOpen: () => this.load(id)
        });
    },

    // ============================================================
    //  LOAD SUPPLIER DATA
    // ============================================================
    async load(id) {
        try {
            const res = await fetch(`/suppliers/api/details/${id}`);
            const data = await res.json();

            if (!data.ok || !data.supplier) {
                UIEModal.setBody(`
                    <div class="uie-error-box">
                        ❌ فشل تحميل بيانات المورد
                    </div>
                `);
                return;
            }

            UIEModal.setBody(this.render(data.supplier));
            this.initButtons(data.supplier);

        } catch (err) {
            console.error("API Error:", err);
            UIEModal.setBody(`
                <div class="uie-error-box">
                    ⚠️ خطأ في الاتصال بالخادم
                </div>
            `);
        }
    },

    // ============================================================
    //  RENDER SUPPLIER DETAILS — UIE NATIVE
    // ============================================================
    render(s) {
        return `
            <div class="uie-card uie-padded">

                <div class="uie-section-title"><span class="uie-icon uie-icon-sm" data-icon="user"></span> معلومات المورد</div>

                <div class="uie-field">
                    <label>الاسم</label>
                    <div class="uie-value">${s.name}</div>
                </div>

                <div class="uie-field">
                    <label>الشركة</label>
                    <div class="uie-value">${s.company || "—"}</div>
                </div>

                <div class="uie-field">
                    <label>الهاتف</label>
                    <div class="uie-value">${s.phone || "—"}</div>
                </div>

                <div class="uie-field">
                    <label>البريد الإلكتروني</label>
                    <div class="uie-value">${s.email || "—"}</div>
                </div>

                <div class="uie-field">
                    <label>العنوان</label>
                    <div class="uie-value">${s.address || "—"}</div>
                </div>

                <div class="uie-field">
                    <label>ملاحظات</label>
                    <div class="uie-value">${s.notes || "—"}</div>
                </div>

                <div class="uie-divider"></div>

                <div class="uie-actions-bar" style="justify-content: flex-end;">
                    <button id="supplier_full_profile_btn" class="uie-btn info"><span class="uie-icon uie-icon-sm" data-icon="user"></span> الملف الكامل</button>
                    <button id="supplier_close_btn" class="uie-btn light">إغلاق</button>
                </div>

            </div>
        `;
    },

    // ============================================================
    //  INIT BUTTONS
    // ============================================================
    initButtons(supplier) {
        const closeBtn = document.getElementById("supplier_close_btn");
        if (closeBtn) closeBtn.onclick = () => UIEModal.close();

        const profileBtn = document.getElementById("supplier_full_profile_btn");
        if (profileBtn) {
            profileBtn.onclick = () => {
                if (supplier.id) {
                    window.location.href = `/suppliers/profile/${supplier.id}`;
                }
            };
        }
    }
};