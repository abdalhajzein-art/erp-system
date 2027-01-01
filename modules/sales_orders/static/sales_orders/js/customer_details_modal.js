// ============================================================
//  Customer Details Modal — UIE Native Version (Final Polished)
// ============================================================

window.CustomerDetailsModal = {

    async open(id) {
        UIEModal.open({
            title: "📇 تفاصيل العميل",
            size: "md",
            closeOnBg: true,
            body: `
                <div class="uie-loading-box">
                    ⏳ جاري جلب بيانات العميل...
                </div>
            `,
            onOpen: () => this.load(id)
        });
    },

    // ============================================================
    //  LOAD CUSTOMER DATA
    // ============================================================
    async load(id) {
        try {
            const res = await fetch(`/customers/api/details/${id}`);
            const data = await res.json();

            if (!data.ok || !data.customer) {
                UIEModal.setBody(`
                    <div class="uie-error-box">
                        ❌ فشل تحميل بيانات العميل
                    </div>
                `);
                return;
            }

            UIEModal.setBody(this.render(data.customer));
            this.initButtons(data.customer);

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
    //  RENDER CUSTOMER DETAILS — UIE NATIVE
    // ============================================================
    render(c) {
        return `
            <div class="uie-card uie-padded">

                <div class="uie-section-title"><span class="uie-icon uie-icon-sm" data-icon="user"></span> معلومات العميل</div>

                <div class="uie-field">
                    <label>الاسم</label>
                    <div class="uie-value">${c.name}</div>
                </div>

                <div class="uie-field">
                    <label>الشركة</label>
                    <div class="uie-value">${c.company || "—"}</div>
                </div>

                <div class="uie-field">
                    <label>الهاتف</label>
                    <div class="uie-value">${c.phone || "—"}</div>
                </div>

                <div class="uie-field">
                    <label>البريد الإلكتروني</label>
                    <div class="uie-value">${c.email || "—"}</div>
                </div>

                <div class="uie-field">
                    <label>العنوان</label>
                    <div class="uie-value">${c.address || "—"}</div>
                </div>

                <div class="uie-field">
                    <label>ملاحظات</label>
                    <div class="uie-value">${c.notes || "—"}</div>
                </div>

                <div class="uie-divider"></div>

                <div class="uie-actions-bar" style="justify-content: flex-end;">
                    <button id="customer_full_profile_btn" class="uie-btn info"><span class="uie-icon uie-icon-sm" data-icon="user"></span> الملف الكامل</button>
                    <button id="customer_close_btn" class="uie-btn light">إغلاق</button>
                </div>

            </div>
        `;
    },

    // ============================================================
    //  INIT BUTTONS
    // ============================================================
    initButtons(customer) {
        const closeBtn = document.getElementById("customer_close_btn");
        if (closeBtn) closeBtn.onclick = () => UIEModal.close();

        const profileBtn = document.getElementById("customer_full_profile_btn");
        if (profileBtn) {
            profileBtn.onclick = () => {
                if (customer.id) {
                    window.location.href = `/customers/profile/${customer.id}`;
                }
            };
        }
    }
};