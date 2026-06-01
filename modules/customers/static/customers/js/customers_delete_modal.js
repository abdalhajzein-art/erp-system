/* ============================================================
   DELETE MODAL — NEW LOGIC (ARCHIVE + TRANSFER + ORDERS)
   بدون حذف نهائي — فلسفة النظام الجديدة
============================================================ */

window.UIEDeleteModal = {
    id: null,
    name: null,
    afterDelete: null,
    ordersCache: null,
    customersCache: null,

    /* -----------------------------------------
       شاشة الخيارات الأساسية
    ----------------------------------------- */
    open(id, name) {
        this.id = id;
        this.name = name;

        // ✔ جلب الطلبات
        fetch(`/customers/api/${id}/orders`)
            .then(r => r.json())
            .then(res => {
                const hasOrders = res.ok && res.orders && res.orders.length > 0;
                this.ordersCache = res.orders || [];

                UIEModal.open({
                    title: "🗑️ إدارة العميل",
                    size: "auto",
                    closeOnBg: true,

                    body: `
                        <div style="line-height:1.8; margin-bottom: 12px;">
                            لا يجب حذف العميل نهائيًا من قاعدة البيانات، ذلك قد يؤثر على سياق عملك.
                            <br><br>
                            اختر الإجراء المناسب للعميل:
                            <br>
                            <strong style="color:#ff6b6b;">${name}</strong>
                        </div>

                        <div class="uie-list-actions">

                            <!-- أرشفة العميل -->
                            <button class="uie-btn warning full" onclick="UIEDeleteModal.archive()">
                                أرشفة العميل
                            </button>
                            <div style="font-size:11px; opacity:0.7; margin-bottom:10px;">
                                هذا الخيار ينقل العميل إلى الأرشيف ويخفيه من السجلات، ويمكنك استعادته لاحقًا.
                            </div>

                            ${hasOrders ? `
                                <!-- تحويل الطلبات -->
                                <button class="uie-btn primary full" onclick="UIEDeleteModal.showTransfer()">
                                    تحويل طلبات العميل
                                </button>
                                <div style="font-size:11px; opacity:0.7; margin-bottom:10px;">
                                    يمكنك نقل سجلات العميل لعميل آخر، ثم اختيار إبقائه أو أرشفته لاحقًا.
                                </div>
                            ` : ""}

                            <!-- عرض الطلبات المرتبطة -->
                            <button class="uie-btn light full" onclick="UIEDeleteModal.showOrders()">
                                عرض الطلبات المرتبطة
                            </button>
                        </div>
                    `,

                    actions: `
                        <button class="uie-btn light" onclick="UIEDeleteModal.close()">إلغاء</button>
                    `
                });
            });
    },

    /* -----------------------------------------
       أرشفة العميل
    ----------------------------------------- */
    archive() {
        if (!this.id) return;

        fetch(`/customers/api/archive/${this.id}`, { method: "POST" })
            .then(r => r.json())
            .then(res => {

                if (!res.ok) {
                    UIE.toast.error("تعذّر أرشفة العميل");
                    return;
                }

                UIEModal.close();
                UIE.toast.success("تمت أرشفة العميل");

                if (this.afterDelete) {
                    this.afterDelete();
                } else {
                    if (window.listing) listing.load();
                    if (window.customerView?.afterDelete) customerView.afterDelete();
                }

                this.afterDelete = null;
            });
    },

    /* -----------------------------------------
       عرض الطلبات المرتبطة
    ----------------------------------------- */
    showOrders() {
        if (!this.ordersCache) return;
        this.renderOrdersModal(this.ordersCache);
    },

    renderOrdersModal(orders) {
        let content = "";

        if (!orders.length) {
            content = `
                <div style="padding: 8px 0; color:#aaa;">
                    لا توجد طلبات مرتبطة بهذا العميل.
                </div>
            `;
        } else {
            const rows = orders.map(o => `
                <tr>
                    <td>#${o.id}</td>
                    <td>${o.date}</td>
                    <td>${o.total}</td>
                    <td>${o.status}</td>
                </tr>
            `).join("");

            content = `
                <div style="max-height:260px; overflow:auto; margin-top:8px;">
                    <table class="uie-table small">
                        <thead>
                            <tr>
                                <th>رقم</th>
                                <th>التاريخ</th>
                                <th>الإجمالي</th>
                                <th>الحالة</th>
                            </tr>
                        </thead>
                        <tbody>
                            ${rows}
                        </tbody>
                    </table>
                </div>
            `;
        }

        UIEModal.open({
            title: `📄 الطلبات المرتبطة — ${this.name}`,
            size: "lg",

            body: `
                <div style="line-height:1.6;">
                    هذه هي الطلبات المرتبطة بالعميل:
                    <br>
                    <strong>${this.name}</strong>
                </div>
                ${content}
            `,

            actions: `
                <button class="uie-btn light" onclick="UIEDeleteModal.open(UIEDeleteModal.id, UIEDeleteModal.name)">رجوع</button>
            `
        });
    },

    /* -----------------------------------------
       تحويل الطلبات لعميل آخر
    ----------------------------------------- */
    showTransfer() {
        if (this.customersCache) {
            this.renderTransferModal(this.customersCache);
            return;
        }

        fetch(`/customers/api/list`)
            .then(r => r.json())
            .then(res => {
                if (!res.ok) {
                    UIE.toast.error("تعذّر جلب قائمة العملاء");
                    return;
                }

                const items = (res.items || []).filter(c => c.id !== this.id);
                this.customersCache = items;
                this.renderTransferModal(items);
            });
    },

    renderTransferModal(customers) {
        const options = customers.map(c => `
            <option value="${c.id}">${c.name}</option>
        `).join("");

        UIEModal.open({
            title: "🔄 تحويل الطلبات لعميل آخر",
            size: "auto",

            body: `
                <div style="line-height:1.8; margin-bottom:8px;">
                    سيتم تحويل جميع الطلبات من:
                    <br>
                    <strong style="color:#ff6b6b;">${this.name}</strong>
                    <br><br>
                    اختر العميل الذي تريد نقل الطلبات إليه.
                </div>

                <label class="uie-label">اختر العميل البديل</label>
                <select id="uie-transfer-target" class="uie-input" style="width:100%;">
                    <option value="">اختر عميلًا...</option>
                    ${options}
                </select>
            `,

            actions: `
                <button class="uie-btn light" onclick="UIEDeleteModal.open(UIEDeleteModal.id, UIEDeleteModal.name)">رجوع</button>
                <button class="uie-btn primary" onclick="UIEDeleteModal.confirmTransfer()">متابعة</button>
            `
        });
    },

    /* -----------------------------------------
       تنفيذ التحويل مباشرة بدون صفحة
    ----------------------------------------- */
    confirmTransfer() {
        const select = document.getElementById("uie-transfer-target");
        if (!select) return;

        const newId = parseInt(select.value, 10);
        if (!newId) {
            UIE.toast.warning("يرجى اختيار العميل البديل أولاً");
            return;
        }

        fetch(`/customers/api/transfer-orders-and-delete/${this.id}`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ new_customer_id: newId })
        })
        .then(r => r.json())
        .then(res => {
            if (!res.ok) {
                UIE.toast.error("تعذّر تحويل الطلبات");
                return;
            }

            UIEModal.close();
            UIE.toast.success("تم تحويل الطلبات بنجاح");

            if (this.afterDelete) {
                this.afterDelete();
            } else {
                if (window.listing) listing.load();
                if (window.customerView?.afterDelete) customerView.afterDelete();
            }

            this.afterDelete = null;
        });
    },

    close() {
        UIEModal.close();
    }
};