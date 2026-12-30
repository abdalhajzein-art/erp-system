/* ============================================================
   FULLVIEW — PURCHASE ORDERS — RETURN TAB
   ملف: fullview.po.return.js
   FRONT + BACK (مربوط مع API المرتجع)
============================================================ */

(function () {

    window.POReturnRender = function () {

        if (!window.FullView) {
            console.error("FullView is not available for POReturnRender");
            return;
        }

        FullView._bindDOM();
        const content = FullView.content;
        if (!content) return;

        const o      = FullView.state.data || {};
        const order  = o.order || {};
        const items  = o.items || [];
        const status = (order.status || "").toLowerCase();

        if (!items.length) {
            content.innerHTML = `<div class="fv-empty">لا توجد أصناف في هذا الطلب</div>`;
            return;
        }

        const totalReceived = Number(order.receiving?.total_received || 0);
        const hasReceiving  = totalReceived > 0;

        if (!hasReceiving) {
            content.innerHTML = `
                <div class="fv-section">
                    <h3>المرتجعات</h3>
                    <div class="fv-info-msg">
                        لا يمكن إنشاء مرتجع قبل وجود استلام فعلي على هذا الأمر.
                    </div>
                    <div class="fv-section" style="margin-top:18px;">
                        <div class="fv-section-title">سجل المرتجعات</div>
                        <div class="fv-section-body">
                            <div class="fv-empty">لا توجد عمليات مرتجع مسجلة</div>
                        </div>
                    </div>
                </div>
            `;
            return;
        }

        loadAndRenderReturnTab(order, items);
    };

    /* ============================
       LOAD + RENDER
    ============================= */
    async function loadAndRenderReturnTab(order, items) {
        FullView._bindDOM();
        const content = FullView.content;
        if (!content) return;

        const orderId = order.id;
        if (!orderId) {
            content.innerHTML = `<div class="fv-error">بيانات أمر الشراء غير متوفرة</div>`;
            return;
        }

        let headers = [];
        try {
            const res = await fetch(`/api/purchase-orders/${orderId}/returns`, {
                method: "GET",
                credentials: "include"
            });
            const data = await res.json().catch(() => ({}));

            if (!res.ok || !data.ok) {
                console.error("Failed to load returns", data);
            } else {
                headers = data.returns || [];
            }
        } catch (e) {
            console.error("Error loading returns", e);
        }

        const returnedByItem = {};
        const historyLines   = [];

        headers.forEach(h => {
            (h.lines || []).forEach(l => {
                const itemId = l.item_id;
                const qty    = Number(l.returned_qty || 0);

                returnedByItem[itemId] = (returnedByItem[itemId] || 0) + qty;

                historyLines.push({
                    created_at: h.confirmed_at || h.created_at,
                    item_id: itemId,
                    item_name: l.item_name || "",
                    returned_qty: qty,
                    reason: h.reason || "",
                    user: h.created_by_name || "-"   // ← هنا التعديل الصحيح
                });
            });
        });

        const lines = historyLines;

        content.innerHTML = `
            <div class="fv-section">
                <h3>إنشاء مرتجع مشتريات</h3>

                <div class="fv-info-msg">
                    يمكنك تحديد الكميات المراد إرجاعها لكل صنف من الأصناف المستلمة.
                </div>

                <table class="recv-table">
                    <thead>
                        <tr>
                            <th>الصنف</th>
                            <th>المطلوب</th>
                            <th>المستلم</th>
                            <th>المرتجع سابقاً</th>
                            <th>المتاح للمرتجع</th>
                            <th>كمية المرتجع الآن</th>
                        </tr>
                    </thead>

                    <tbody id="po-return-body">
                        ${items.map(it => {
                            const ordered   = Number(it.quantity || 0);
                            const received  = Number(it.received_qty || 0);
                            const returned  = Number(returnedByItem[it.item_id] || 0);
                            const maxReturn = Math.max(received - returned, 0);

                            return `
                                <tr data-po-item-id="${it.id}">
                                    <td>${it.name}</td>
                                    <td>${ordered}</td>
                                    <td>${received}</td>
                                    <td>${returned}</td>
                                    <td>${maxReturn}</td>
                                    <td>
                                        <input type="number"
                                               class="recv-qty po-return-qty"
                                               min="0"
                                               max="${maxReturn}"
                                               value="0"
                                               step="0.01">
                                    </td>
                                </tr>
                            `;
                        }).join("")}
                    </tbody>
                </table>

                <div class="fv-form" style="margin-top:16px;">
                    <div class="fv-form-row">
                        <label class="fv-label">سبب المرتجع</label>
                        <input type="text"
                               id="po-return-reason"
                               class="fv-input"
                               placeholder="مثال: بضاعة تالفة / خطأ في التوريد">
                    </div>
                    <div class="fv-form-row">
                        <label class="fv-label">ملاحظات إضافية</label>
                        <textarea id="po-return-notes"
                                  class="fv-input"
                                  rows="2"></textarea>
                    </div>
                </div>

                <div class="recv-actions">
                    <button class="fv-btn orange" id="po-return-confirm">
                        تنفيذ المرتجع
                    </button>
                </div>

                ${renderReturnHistory(lines)}
            </div>
        `;

        setTimeout(attachReturnEvents, 0);
    }

    /* ============================
       RETURN HISTORY
    ============================= */
    function renderReturnHistory(lines) {

        if (!lines || !lines.length) {
            return `
                <div class="fv-section" style="margin-top:18px;">
                    <div class="fv-section-title">سجل المرتجعات</div>
                    <div class="fv-section-body">
                        <div class="fv-empty">لا توجد عمليات مرتجع مسجلة</div>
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

    /* ============================
       EVENTS
    ============================= */
    function attachReturnEvents() {

        if (!window.FullView) return;

        FullView._bindDOM();
        const content = FullView.content;
        if (!content) return;

        content.querySelectorAll(".po-return-qty").forEach(input => {
            input.addEventListener("input", () => {
                const max = Number(input.max);
                let val   = Number(input.value);

                if (val > max) input.value = max;
                if (val < 0)   input.value = 0;
            });
        });

        const btn = document.getElementById("po-return-confirm");
        if (btn) {
            btn.addEventListener("click", confirmReturn);
        }
    }

    /* ============================
       CONFIRM RETURN
    ============================= */
    async function confirmReturn() {

        if (!window.FullView) return;

        FullView._bindDOM();
        const content = FullView.content;
        if (!content) return;

        const o       = FullView.state.data || {};
        const order   = o.order || {};
        const orderId = order.id;

        if (!orderId) {
            (window.UIE && window.UIE.notify ? window.UIE.notify.info("بيانات أمر الشراء غير متوفرة") : console.info("بيانات أمر الشراء غير متوفرة"));
            return;
        }

        let lines = [];

        content.querySelectorAll("#po-return-body tr").forEach(row => {

            const poItemId = Number(row.dataset.poItemId);
            const input  = row.querySelector(".po-return-qty");
            if (!input) return;

            const qty = Number(input.value || 0);
            if (qty <= 0) return;

            const max = Number(input.max || 0);
            const safeQty = Math.min(qty, max);

            if (safeQty > 0) {
                lines.push({
                    po_item_id: poItemId,
                    returned_qty: safeQty
                });
            }
        });

        if (lines.length === 0) {
            (window.UIE && window.UIE.notify ? window.UIE.notify.info("لم يتم إدخال أي كميات للمرتجع") : console.info("لم يتم إدخال أي كميات للمرتجع"));
            return;
        }

        const reason = document.getElementById("po-return-reason")?.value || null;
        const notes  = document.getElementById("po-return-notes")?.value || null;

        try {
            const resCreate = await fetch(`/api/purchase-orders/${orderId}/return/create`, {
                method: "POST",
                credentials: "include",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ reason, notes })
            });

            const dataCreate = await resCreate.json().catch(() => ({}));

            if (!resCreate.ok || !dataCreate.ok) {
                (window.UIE && window.UIE.notify ? window.UIE.notify.info(dataCreate.error || "تعذر إنشاء مستند المرتجع") : console.info(dataCreate.error || "تعذر إنشاء مستند المرتجع"));
                return;
            }

            const returnId = dataCreate.return_id;
            if (!returnId) {
                (window.UIE && window.UIE.notify ? window.UIE.notify.info("لم يتم استلام رقم مستند المرتجع") : console.info("لم يتم استلام رقم مستند المرتجع"));
                return;
            }

            const resConfirm = await fetch(`/api/purchase-orders/${orderId}/return/${returnId}/confirm`, {
                method: "POST",
                credentials: "include",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ lines })
            });

            const dataConfirm = await resConfirm.json().catch(() => ({}));

            if (!resConfirm.ok || !dataConfirm.ok) {
                (window.UIE && window.UIE.notify ? window.UIE.notify.info(dataConfirm.error || "تعذر تنفيذ المرتجع") : console.info(dataConfirm.error || "تعذر تنفيذ المرتجع"));
                return;
            }

            (window.UIE && window.UIE.notify ? window.UIE.notify.info("تم تنفيذ المرتجع بنجاح") : console.info("تم تنفيذ المرتجع بنجاح"));

            await FullView.invalidate("po", orderId);
            FullView.state.activeTab = "return";
            await FullView.open("po", orderId);

        } catch (e) {
            console.error(e);
            (window.UIE && window.UIE.notify ? window.UIE.notify.info("حدث خطأ أثناء تنفيذ المرتجع") : console.info("حدث خطأ أثناء تنفيذ المرتجع"));
        }
    }

})();