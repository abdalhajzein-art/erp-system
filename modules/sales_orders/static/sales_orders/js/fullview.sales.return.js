/* ============================================================
   FULLVIEW — SALES ORDERS — RETURN TAB (FINAL VERSION)
   بعد دمج إنشاء Credit Note + سجل Credit Notes
============================================================ */

(function () {

    window.SOReturnRender = function () {

        if (!window.FullView) {
            console.error("FullView is not available for SOReturnRender");
            return;
        }

        FullView._bindDOM();
        const content = FullView.content;
        if (!content) return;

        const o      = FullView.state.data || {};
        const order  = o.order || {};
        const items  = o.items || [];

        /* 🔥 readOnly logic */
        const status    = (o.workflow?.status || "").toLowerCase();
        const canReturn = o.workflow?.permissions?.can_return === true;

        const readOnly =
            !canReturn ||
            ["draft", "submitted", "closed", "cancelled"].includes(status);

        if (!items.length) {
            content.innerHTML = `<div class="fv-empty">لا توجد أصناف في هذا الطلب</div>`;
            return;
        }

        const totalShipped = Number(o.totals?.shipped_sum || 0);
        const hasShipping  = totalShipped > 0;

        if (!hasShipping) {
            content.innerHTML = `
                <div class="fv-section">
                    <h3>مرتجعات المبيعات</h3>
                    <div class="fv-info-msg">
                        لا يمكن إنشاء مرتجع قبل وجود شحن فعلي على هذا الأمر.
                    </div>
                    ${renderReturnHistory_SO([])}
                    ${renderCreditNotesHistory_SO([])}
                </div>
            `;
            return;
        }

        loadAndRenderReturnTab_SO(order, items, readOnly);
    };

    /* ============================
       LOAD + RENDER — SALES RETURN
    ============================= */
    async function loadAndRenderReturnTab_SO(order, items, readOnly) {
        FullView._bindDOM();
        const content = FullView.content;
        if (!content) return;

        const orderId = order.id;

        let headers = [];
        let creditNotes = [];

        try {
            const res = await fetch(`/api/sales-orders/${orderId}/returns`, {
                method: "GET",
                credentials: "include"
            });
            const data = await res.json().catch(() => ({}));
            if (res.ok && data.ok) headers = data.returns || [];
        } catch (e) {}

        try {
            const res = await fetch(`/api/sales-orders/${orderId}/credit-notes`, {
                method: "GET",
                credentials: "include"
            });
            const data = await res.json().catch(() => ({}));
            if (res.ok && data.ok) creditNotes = data.credit_notes || [];
        } catch (e) {}

        const returnedByItem = {};
        const historyLines   = [];

        headers.forEach(h => {
            (h.lines || []).forEach(l => {
                const itemId = l.item_id;
                const qty    = Number(l.returned_qty || 0);

                returnedByItem[itemId] = (returnedByItem[itemId] || 0) + qty;

                historyLines.push({
                    created_at: h.confirmed_at || h.created_at,
                    item_name: l.item_name || "",
                    returned_qty: qty,
                    reason: h.reason || "",
                    user: h.created_by_name || "-"
                });
            });
        });

        const lines = historyLines;

        content.innerHTML = `
            <div class="fv-section">
                <h3>إنشاء مرتجع مبيعات</h3>

                <div class="fv-info-msg">
                    يمكنك تحديد الكميات المراد إرجاعها لكل صنف من الأصناف المشحونة.
                </div>

                <div class="return-table-wrapper">
                    <table class="recv-table">
                        <thead>
                            <tr>
                                <th>الصنف</th>
                                <th>المطلوب</th>
                                <th>المشحون</th>
                                <th>المرتجع سابقاً</th>
                                <th>المتاح للمرتجع</th>
                                <th>كمية المرتجع الآن</th>
                            </tr>
                        </thead>

                        <tbody id="so-return-body">
                            ${items.map(it => {
                                const ordered   = Number(it.quantity || 0);
                                const shipped   = Number(it.shipped_qty || 0);
                                const returned  = Number(returnedByItem[it.item_id] || 0);
                                const maxReturn = Math.max(shipped - returned, 0);

                                return `
                                    <tr data-so-item-id="${it.id}">
                                        <td>${it.name}</td>
                                        <td>${ordered}</td>
                                        <td>${shipped}</td>
                                        <td>${returned}</td>
                                        <td>${maxReturn}</td>
                                        <td>
                                            ${
                                                readOnly
                                                ? `<span>${maxReturn}</span>`
                                                : `<input type="number"
                                                          class="recv-qty so-return-qty"
                                                          min="0"
                                                          max="${maxReturn}"
                                                          value="0"
                                                          step="0.01">`
                                            }
                                        </td>
                                    </tr>
                                `;
                            }).join("")}
                        </tbody>
                    </table>
                </div>

                <div class="fv-form" style="margin-top:16px;">
                    <div class="fv-form-row">
                        <label class="fv-label">سبب المرتجع</label>
                        ${
                            readOnly
                            ? `<div class="fv-readonly">لا تملك صلاحية إدخال سبب المرتجع</div>`
                            : `<input type="text" id="so-return-reason" class="fv-input">`
                        }
                    </div>
                    <div class="fv-form-row">
                        <label class="fv-label">ملاحظات إضافية</label>
                        ${
                            readOnly
                            ? `<div class="fv-readonly">لا تملك صلاحية إدخال ملاحظات</div>`
                            : `<textarea id="so-return-notes" class="fv-input" rows="2"></textarea>`
                        }
                    </div>
                </div>

                <div class="recv-actions">
                    ${
                        readOnly
                        ? `<div class="fv-info-msg">لا تملك صلاحية تنفيذ مرتجع المبيعات</div>`
                        : `<button class="fv-btn orange" id="so-return-confirm">تنفيذ مرتجع المبيعات</button>`
                    }
                </div>

                ${renderReturnHistory_SO(lines)}
                ${renderCreditNotesHistory_SO(creditNotes)}
            </div>
        `;

        if (!readOnly) setTimeout(attachReturnEvents_SO, 0);
    }

    /* ============================
       CREDIT NOTES HISTORY
    ============================= */
    function renderCreditNotesHistory_SO(notes) {

        if (!notes || !notes.length) {
            return `
                <div class="fv-section" style="margin-top:18px;">
                    <div class="fv-section-title">سجل الـ Credit Notes</div>
                    <div class="fv-section-body">
                        <div class="fv-empty">لا توجد Credit Notes مسجلة</div>
                    </div>
                </div>
            `;
        }

        return `
            <div class="fv-section" style="margin-top:18px;">
                <div class="fv-section-title">سجل الـ Credit Notes</div>
                <div class="fv-section-body">
                    <table class="fv-table fv-receiving-table">
                        <thead>
                            <tr>
                                <th>رقم المستند</th>
                                <th>التاريخ</th>
                                <th>القيمة</th>
                                <th>الحالة</th>
                                <th>السبب</th>
                                <th>المستخدم</th>
                            </tr>
                        </thead>
                        <tbody>
                            ${notes.map(n => `
                                <tr>
                                    <td>${n.id}</td>
                                    <td>${n.confirmed_at || n.created_at || "-"}</td>
                                    <td>${n.total_amount}</td>
                                    <td>${n.status}</td>
                                    <td>${n.reason || "-"}</td>
                                    <td>${n.created_by_name || "-"}</td>
                                </tr>
                            `).join("")}
                        </tbody>
                    </table>
                </div>
            </div>
        `;
    }

    /* ============================
       EVENTS — SALES RETURN
    ============================= */
    function attachReturnEvents_SO() {

        FullView._bindDOM();
        const content = FullView.content;
        if (!content) return;

        content.querySelectorAll(".so-return-qty").forEach(input => {
            input.addEventListener("input", () => {
                const max = Number(input.max);
                let val   = Number(input.value);

                if (val > max) input.value = max;
                if (val < 0)   input.value = 0;
            });
        });

        const btn = document.getElementById("so-return-confirm");
        if (btn) btn.addEventListener("click", confirmReturn_SO);
    }

    /* ============================
       CONFIRM RETURN — + CREDIT NOTE
    ============================= */
    async function confirmReturn_SO() {

        FullView._bindDOM();
        const content = FullView.content;
        if (!content) return;

        const o       = FullView.state.data || {};
        const order   = o.order || {};
        const orderId = order.id;

        let lines = [];

        content.querySelectorAll("#so-return-body tr").forEach(row => {

            const soItemId = Number(row.dataset.soItemId);
            const input    = row.querySelector(".so-return-qty");
            if (!input) return;

            const qty = Number(input.value || 0);
            if (qty <= 0) return;

            const max     = Number(input.max || 0);
            const safeQty = Math.min(qty, max);

            if (safeQty > 0) {
                lines.push({
                    so_item_id: soItemId,
                    returned_qty: safeQty
                });
            }
        });

        if (lines.length === 0) {
            (window.UIE && window.UIE.notify ? window.UIE.notify.info("لم يتم إدخال أي كميات للمرتجع") : console.info("لم يتم إدخال أي كميات للمرتجع"));
            return;
        }

        const reason = document.getElementById("so-return-reason")?.value || null;
        const notes  = document.getElementById("so-return-notes")?.value || null;

        try {
            /* CREATE RETURN */
            const resCreate = await fetch(`/api/sales-orders/${orderId}/return/create`, {
                method: "POST",
                credentials: "include",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    reason,
                    notes,
                    customer_id: order.customer.id,
                    warehouse_id: order.warehouse.id
                })
            });

            const dataCreate = await resCreate.json().catch(() => ({}));
            if (!resCreate.ok || !dataCreate.ok) {
                (window.UIE && window.UIE.notify ? window.UIE.notify.info(dataCreate.error || "تعذر إنشاء مستند مرتجع المبيعات") : console.info(dataCreate.error || "تعذر إنشاء مستند مرتجع المبيعات"));
                return;
            }

            const returnId = dataCreate.id;

            /* CONFIRM RETURN */
            const resConfirm = await fetch(`/api/sales-orders/${orderId}/return/${returnId}/confirm`, {
                method: "POST",
                credentials: "include",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    lines,
                    customer_id: order.customer.id,
                    warehouse_id: order.warehouse.id
                })
            });

            const dataConfirm = await resConfirm.json().catch(() => ({}));
            if (!resConfirm.ok || !dataConfirm.ok) {
                (window.UIE && window.UIE.notify ? window.UIE.notify.info(dataConfirm.error || "تعذر تنفيذ مرتجع المبيعات") : console.info(dataConfirm.error || "تعذر تنفيذ مرتجع المبيعات"));
                return;
            }

            (window.UIE && window.UIE.notify ? window.UIE.notify.info("تم تنفيذ مرتجع المبيعات بنجاح") : console.info("تم تنفيذ مرتجع المبيعات بنجاح"));

            /* ============================================================
               🔥 إنشاء Credit Note تلقائيًا
            ============================================================ */
            try {
                const resCN = await fetch(`/api/credit-notes/create`, {
                    method: "POST",
                    credentials: "include",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                        tenant_id: order.tenant_id,
                        so_id: order.id,
                        customer_id: order.customer.id,
                        return_id: returnId,
                        reason: reason || "مرتجع مبيعات",
                        notes: notes || null
                    })
                });

                const dataCN = await resCN.json().catch(() => ({}));
                if (!resCN.ok || !dataCN.ok) {
                    (window.UIE && window.UIE.notify ? window.UIE.notify.info(dataCN.error || "تعذر إنشاء Credit Note") : console.info(dataCN.error || "تعذر إنشاء Credit Note"));
                    return;
                }

                const creditId = dataCN.id;

                const cnLines = lines.map(l => ({
                    so_item_id: l.so_item_id,
                    qty: l.returned_qty,
                    unit_price: o.items.find(i => i.id === l.so_item_id)?.unit_price || 0,
                    return_line_id: null
                }));

                await fetch(`/api/credit-notes/${creditId}/add-lines`, {
                    method: "POST",
                    credentials: "include",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ lines: cnLines })
                });

                await fetch(`/api/credit-notes/${creditId}/confirm`, {
                    method: "POST",
                    credentials: "include"
                });

                (window.UIE && window.UIE.notify ? window.UIE.notify.info("تم إنشاء وتأكيد Credit Note تلقائيًا") : console.info("تم إنشاء وتأكيد Credit Note تلقائيًا"));

            } catch (e) {
                console.error(e);
                (window.UIE && window.UIE.notify ? window.UIE.notify.info("حدث خطأ أثناء إنشاء Credit Note") : console.info("حدث خطأ أثناء إنشاء Credit Note"));
            }

            /* ============================================================
               END CREDIT NOTE
            ============================================================ */

            await FullView.invalidate("so", orderId);
            FullView.state.activeTab = "return";
            await FullView.open("so", orderId);

        } catch (e) {
            console.error(e);
            (window.UIE && window.UIE.notify ? window.UIE.notify.info("حدث خطأ أثناء تنفيذ مرتجع المبيعات") : console.info("حدث خطأ أثناء تنفيذ مرتجع المبيعات"));
        }
    }

/* ============================
   RETURN HISTORY — SALES RETURN
============================ */
function renderReturnHistory_SO(lines) {

    if (!lines || !lines.length) {
        return `
            <div class="fv-section" style="margin-top:18px;">
                <div class="fv-section-title">سجل المرتجعات</div>
                <div class="fv-section-body">
                    <div class="fv-empty">لا توجد مرتجعات مسجلة</div>
                </div>
            </div>
        `;
    }

    return `
        <div class="fv-section" style="margin-top:18px;">
            <div class="fv-section-title">سجل المرتجعات</div>
            <div class="fv-section-body">
                <table class="fv-table fv-receiving-table">
                    <thead>
                        <tr>
                            <th>التاريخ</th>
                            <th>الصنف</th>
                            <th>الكمية</th>
                            <th>السبب</th>
                            <th>المستخدم</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${lines.map(l => `
                            <tr>
                                <td>${l.created_at || "-"}</td>
                                <td>${l.item_name || "-"}</td>
                                <td>${l.returned_qty}</td>
                                <td>${l.reason || "-"}</td>
                                <td>${l.user || "-"}</td>
                            </tr>
                        `).join("")}
                    </tbody>
                </table>
            </div>
        </div>
    `;
}

})();