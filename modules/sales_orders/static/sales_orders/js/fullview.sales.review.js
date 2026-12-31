/* ============================================================
   ملف ريفيو المبيعات — SO Review (نسخة كاملة + Locking Logic)
============================================================ */

(function () {

    /* ------------------------------------------------------------
       دالة الرسائل الصغيرة (Toast)
    ------------------------------------------------------------ */
    function uieToast(type, message) {
        let container = document.querySelector(".uie-toast-container");
        if (!container) {
            container = document.createElement("div");
            container.className = "uie-toast-container";
            document.body.appendChild(container);
        }

        const toast = document.createElement("div");
        toast.className = `uie-toast ${type}`;
        toast.innerHTML = `<div class="icon">•</div><div class="text">${message}</div>`;
        container.appendChild(toast);

        setTimeout(() => toast.classList.add("show"), 10);
        setTimeout(() => {
            toast.classList.remove("show");
            setTimeout(() => toast.remove(), 300);
        }, 2500);
    }

    /* ------------------------------------------------------------
       دوال بسيطة للتعامل مع التواريخ
    ------------------------------------------------------------ */
    function normalizeDate(v) {
        if (!v) return null;
        if (v === "None" || v === "null" || v === "undefined" || v === "") return null;
        return v;
    }

    function formatArabicDate(v) {
        if (!v) return null;

        const d = new Date(v);
        if (isNaN(d.getTime())) return null;

        const months = [
            "كانون الثاني","شباط","آذار","نيسان","أيار","حزيران",
            "تموز","آب","أيلول","تشرين الأول","تشرين الثاني","كانون الأول"
        ];

        const day = d.getDate();
        const month = months[d.getMonth()];
        const year = d.getFullYear();

        let hours = d.getHours();
        const minutes = d.getMinutes().toString().padStart(2,"0");
        const ampm = hours >= 12 ? "مساءً" : "صباحًا";

        hours = hours % 12;
        hours = hours ? hours : 12;

        return `${day} ${month} ${year} – ${hours}:${minutes} ${ampm}`;
    }

    /* ------------------------------------------------------------
       الدالة الرئيسية لعرض صفحة ريفيو المبيعات
    ------------------------------------------------------------ */
    function renderSOReview() {

        FullView._bindDOM();
        const content = FullView.content;
        if (!content) return;

        const root          = FullView.state.data || {};
        const order         = root.order || {};
        const items         = root.items || [];
        const shippingLines = root.delivery_lines || [];
        const returnLines   = root.return_lines || [];
        const workflow      = root.workflow || {};
        const wfPerms       = workflow.permissions || {};

        const status        = (workflow.status || order.status || "").toLowerCase();
        const approvalStat  = (workflow.approval_status || order.approval_status || "").toLowerCase();

        const roles       = FullView.state.role || [];
        const permissions = FullView.state.permissions || [];

        const can = p => permissions.includes(p);
        const is  = r => roles.includes(r.toLowerCase());

        /* ------------------------------------------------------------
           🔒 قفل تبويب المراجعة حسب حالة الطلب
        ------------------------------------------------------------ */
        const lockedStatuses = ["approved", "partial", "shipped", "closed", "cancelled", "rejected"];
        const forceLock = lockedStatuses.includes(status);

        /* ------------------------------------------------------------
           صلاحيات التعديل (مع Override القفل)
        ------------------------------------------------------------ */
        let canEditItems =
           (!!wfPerms.can_edit || !!wfPerms.can_edit_items || !!wfPerms.can_edit_prices)
           && !forceLock;

        const canSubmit   = !!wfPerms.can_submit;
        const canApprove  = !!wfPerms.can_approve;
        const canReject   = !!wfPerms.can_reject;
        const canOverride =
           can("sales_orders.override_approval") &&
             !!wfPerms.can_override;

        const statusLabel = workflow.status || order.status || "-";
        const statusSub   = workflow.status_sub || order.status_sub || "-";
        const apprStatus  = workflow.approval_status || order.approval_status || "-";

        const wfDates = [
            { label: "تاريخ الإرسال",      value: formatArabicDate(normalizeDate(workflow.submitted_at || order.submitted_at)) },
            { label: "تاريخ الاعتماد",     value: formatArabicDate(normalizeDate(workflow.approved_at  || order.approved_at)) },
            { label: "تاريخ الرفض",        value: formatArabicDate(normalizeDate(workflow.rejected_at  || order.rejected_at)) },
            { label: "تاريخ الإغلاق",      value: formatArabicDate(normalizeDate(workflow.closed_at    || order.closed_at)) },
            { label: "تاريخ إعادة الفتح",  value: formatArabicDate(normalizeDate(workflow.reopened_at  || order.reopened_at)) },
        ];

        const wfReasons = [
            { label: "سبب الرفض",  value: workflow.rejection_reason || order.rejection_reason },
            { label: "سبب الإغلاق", value: workflow.close_reason     || order.close_reason },
        ];

        let wfActions = [];
        if (canSubmit) {
            wfActions.push(
                `<button class="fv-btn fv-btn-dark" onclick="FullView.submitSO(${order.id})">إرسال للاعتماد</button>`
            );
        }

        const workflowCard = `
            <div class="fv-section fv-section-dark">
                <div class="fv-section-title">حالة أمر البيع</div>
                <div class="fv-section-body fv-wf-grid">

                    <div class="fv-wf-block">
                        <div class="fv-wf-title">الحالة</div>
                        <div class="fv-wf-kv"><span>الحالة الرئيسية:</span><span>${statusLabel}</span></div>
                        <div class="fv-wf-kv"><span>الحالة الفرعية:</span><span>${statusSub}</span></div>
                        <div class="fv-wf-kv"><span>حالة الاعتماد:</span><span>${apprStatus}</span></div>
                    </div>

                    <div class="fv-wf-block">
                        <div class="fv-wf-title">التواريخ</div>
                        ${wfDates.map(d => `
                            <div class="fv-wf-kv">
                                <span>${d.label}:</span>
                                <span>${d.value ?? "-"}</span>
                            </div>
                        `).join("")}
                    </div>

                    <div class="fv-wf-block">
                        <div class="fv-wf-title">الأسباب</div>
                        ${wfReasons.map(r => `
                            <div class="fv-wf-kv">
                                <span>${r.label}:</span>
                                <span>${r.value ?? "-"}</span>
                            </div>
                        `).join("")}
                    </div>

                    <div class="fv-wf-block fv-wf-actions">
                        <div class="fv-wf-title">إجراءات الحالة</div>
                        <div class="fv-wf-actions-row">
                            ${wfActions.join("") || `<span class="fv-empty fv-empty-dark">لا يوجد إجراءات متاحة لهذه الحالة</span>`}
                        </div>
                    </div>

                </div>
            </div>
        `;

        /* ============================================================
           🔥 سلسلة الاعتماد — النسخة الجديدة
        ============================================================ */
        const chain = workflow.approval_chain || [];
        let approvalChainHTML = "";

        if (chain.length > 0) {
            approvalChainHTML = `
                <div class="fv-section fv-section-dark">
                    <div class="fv-section-title">سلسلة الاعتماد</div>

                    <div id="fv-approval-chain" class="fv-approval-chain">
                        <div class="fv-empty fv-empty-dark">جاري التحميل...</div>
                    </div>

                    <div class="fv-approval-actions">
                        ${canApprove  ? `<button class="fv-btn fv-btn-success fv-btn-dark" id="fv-approve-step-btn">اعتماد المرحلة</button>` : ""}
                        ${canReject   ? `<button class="fv-btn fv-btn-danger fv-btn-dark" id="fv-reject-step-btn">رفض المرحلة</button>` : ""}
                        ${canOverride ? `<button class="fv-btn fv-btn-warning fv-btn-dark" id="fv-override-chain-btn">تجاوز السلسلة</button>` : ""}
                    </div>
                </div>
            `;
        }

        /* ============================================================
           جدول الأصناف
        ============================================================ */
        let itemsTable = `
            <div class="fv-section fv-section-dark">
                <div class="fv-section-title">مراجعة الأصناف</div>
                <div class="fv-section-body">

                    ${canEditItems ? `
                    <div class="fv-search-container" style="margin-bottom:12px;">
                        <input id="fv_review_item_search"
                               class="fv-input fv-input-dark"
                               placeholder="ابحث عن صنف لإضافته…">
                        <div id="fv_review_item_results" class="fv-search-results fv-search-results-dark"></div>
                    </div>
                    ` : ""}

                    <table class="fv-table fv-review-table fv-table-dark">
                        <thead>
                            <tr>
                                <th>الصنف</th>
                                <th>الكمية</th>
                                <th>السعر</th>
                                <th>الإجمالي</th>
                                ${canEditItems ? `<th>إجراءات</th>` : ""}
                            </tr>
                        </thead>
                        <tbody>
                        `;
        items.forEach(it => {
            const qty   = Number(it.quantity || 0);
            const price = Number(it.unit_price || 0);
            const total = (qty * price).toFixed(2);

            itemsTable += `
                <tr data-row-id="${it.id}" data-item-id="${it.item_id}">
                    <td>${it.name || "-"}</td>

                    <td>
                        ${canEditItems ? `
                            <input type="number"
                                   class="fv-input fv-input-dark fv-edit-qty"
                                   value="${qty}"
                                   min="0"
                                   step="0.01">
                        ` : qty}
                    </td>

                    <td>
                        ${canEditItems ? `
                            <input type="number"
                                   class="fv-input fv-input-dark fv-edit-price"
                                   value="${price}"
                                   min="0"
                                   step="0.01">
                        ` : price}
                    </td>

                    <td class="fv-line-total">${total}</td>

                    ${canEditItems ? `
                        <td>
                            <button class="fv-btn fv-btn-danger fv-btn-dark fv-delete-item">حذف</button>
                        </td>
                    ` : ""}
                </tr>
            `;
        });

        itemsTable += `
                        </tbody>
                    </table>

                    <div id="fv-review-totals" class="fv-review-totals fv-review-totals-dark"></div>

                    ${canEditItems ? `
                        <div class="fv-save-container" style="margin-top:16px;">
                            <button class="fv-btn fv-btn-success fv-btn-dark" id="fv-save-review-btn">حفظ التعديلات</button>
                        </div>
                    ` : ""}
                </div>
            </div>
        `;

        /* ============================================================
           جدول الشحن
        ============================================================ */
        let shippingTable = `
            <div class="fv-section fv-section-dark">
                <div class="fv-section-title">ملخص الشحن</div>
                <div class="fv-section-body">
        `;

        if (!items.length) {
            shippingTable += `<div class="fv-empty fv-empty-dark">لا توجد أصناف في هذا الطلب</div>`;
        } else {
            shippingTable += `
                <table class="fv-table fv-table-dark fv-receiving-table">
                    <thead>
                        <tr>
                            <th>الصنف</th>
                            <th>المطلوب</th>
                            <th>المشحون</th>
                            <th>المرتجع</th>
                            <th>الصافي</th>
                            <th>المتبقي للشحن</th>
                        </tr>
                    </thead>
                    <tbody>
            `;

            items.forEach(it => {
                const ordered = Number(it.quantity || 0);

                const root     = FullView.state.data || {};
                const delivery = root.delivery || (root.details ? root.details.delivery : {}) || {};

                const shipped = (delivery.shipments || [])
                    .flatMap(sh => sh.lines || [])
                    .filter(ln => ln.item_id === it.item_id)
                    .reduce((sum, ln) => sum + Number(ln.qty || 0), 0);

                const returned = returnLines
                    .filter(r => r.so_item_id === it.id)
                    .reduce((sum, r) => sum + Number(r.returned_qty || 0), 0);

                const net       = shipped - returned;
                const remaining = ordered - shipped;

                shippingTable += `
                    <tr>
                        <td>${it.name || "-"}</td>
                        <td>${ordered}</td>
                        <td>${shipped}</td>
                        <td class="fv-returned">${returned}</td>
                        <td class="fv-net">${net}</td>
                        <td>${remaining}</td>
                    </tr>
                `;
            });

            shippingTable += `
                    </tbody>
                </table>
            `;
        }

        shippingTable += `
                </div>
            </div>
        `;

        /* ============================================================
           تجميع الصفحة
        ============================================================ */
        content.innerHTML = `
            <div class="fv-review-wrapper fv-review-wrapper-dark">
                ${workflowCard}
                ${approvalChainHTML}
                ${itemsTable}
                ${shippingTable}
            </div>
        `;

        /* ============================================================
           ربط الأحداث + تحديث الإجماليات
        ============================================================ */
        bindReviewEvents_SO(canEditItems, { canApprove, canReject, canOverride });
        updateTotals_SO();

        /* ============================================================
           رسم سلسلة الاعتماد (النسخة الجديدة)
        ============================================================ */
        if (chain.length > 0) {
            renderApprovalChain_SO(chain);
        }
    }

    /* ============================================================
       RENDER APPROVAL CHAIN — رسم سلسلة الاعتماد
    ============================================================ */
    function renderApprovalChain_SO(chain) {
        const box = document.getElementById("fv-approval-chain");
        if (!box) return;

        if (!chain || chain.length === 0) {
            box.innerHTML = `<div class="fv-empty fv-empty-dark">لا توجد سلسلة اعتماد</div>`;
            return;
        }

        let html = "";

        chain.forEach(step => {
            const status = (step.status || "").toLowerCase();

            let statusClass = "pending";
            if (status === "approved") statusClass = "approved";
            else if (status === "rejected") statusClass = "rejected";
            else if (step.skipped) statusClass = "skipped";

            html += `
                <div class="fv-approval-step ${statusClass}">
                    <div class="fv-step-header">
                        <div class="fv-step-role">${step.role_required}</div>
                        <div class="fv-step-status">${step.status}</div>
                    </div>

                    <div class="fv-step-body">
                        <div><span>المستخدم:</span> ${step.user_name || "-"}</div>
                        <div><span>التاريخ:</span> ${step.approved_at || "-"}</div>
                        <div><span>ملاحظة:</span> ${step.comment || "-"}</div>
                    </div>
                </div>
            `;
        });

        box.innerHTML = html;
    }
    
/* ============================================================
       ADD NEW ITEM ROW
    ============================================================ */
    function addItemToReview_SO({ id, name, price }) {
        const tbody = FullView.content.querySelector(".fv-review-table tbody");
        if (!tbody) return;

        const newRowId = "new_" + Date.now();
        const p        = Number(price || 0);

        const row = document.createElement("tr");
        row.dataset.rowId  = newRowId;
        row.dataset.itemId = id;

        row.innerHTML = `
            <td>${name}</td>
            <td>
                <input type="number"
                       class="fv-input fv-input-dark fv-edit-qty"
                       value="1"
                       min="0"
                       step="0.01">
            </td>
            <td>
                <input type="number"
                       class="fv-input fv-input-dark fv-edit-price"
                       value="${p}"
                       min="0"
                       step="0.01">
            </td>
            <td class="fv-line-total">${p.toFixed(2)}</td>
            <td>
                <button class="fv-btn fv-btn-danger fv-btn-dark fv-delete-item">حذف</button>
            </td>
        `;

        tbody.appendChild(row);

        updateTotals_SO();

        const qtyInput   = row.querySelector(".fv-edit-qty");
        const priceInput = row.querySelector(".fv-edit-price");

        [qtyInput, priceInput].forEach(input => {
            input.addEventListener("input", () => {
                const qty = parseFloat(qtyInput.value || 0);
                const pr  = parseFloat(priceInput.value || 0);
                row.querySelector(".fv-line-total").textContent = (qty * pr).toFixed(2);
                updateTotals_SO();
            });
        });

        const delBtn = row.querySelector(".fv-delete-item");
        delBtn.addEventListener("click", async () => {
            const order = (FullView.state.data || {}).order || {};
            if (!(window.UIE && window.UIE.confirm ? await window.UIE.confirm({ message: "هل تريد حذف هذا الصنف؟", danger: true }) : window.confirm("هل تريد حذف هذا الصنف؟"))) return;

            const payload = {
                order: order,
                items: getUpdatedItemsAfterDelete_SO(newRowId)
            };

            const res  = await fetch(`/api/sales-orders/${order.id}/update-full`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(payload)
            });

            const data = await res.json();

            if (!data.ok) {
                uieToast("error", data.error || "فشل حذف الصنف");
                return;
            }

            uieToast("warning", "تم حذف الصنف");

            await FullView.invalidate("so", order.id);
            await FullView.open("so", order.id);
        });
    }

    /* ============================================================
       UPDATE TOTALS — تحديث الإجماليات
    ============================================================ */
    function updateTotals_SO() {
        const root      = FullView.content;
        const totalsBox = root.querySelector("#fv-review-totals");
        if (!totalsBox) return;

        const order = (FullView.state.data || {}).order || {};

        let subtotal = 0;

        root.querySelectorAll(".fv-review-table tbody tr").forEach(row => {
            const qtyInput   = row.querySelector(".fv-edit-qty");
            const priceInput = row.querySelector(".fv-edit-price");

            const qty   = parseFloat(qtyInput ? qtyInput.value || 0 : 0);
            const price = parseFloat(priceInput ? priceInput.value || 0 : 0);

            subtotal += qty * price;
        });

        const discount = Number(order.discount || 0);
        const taxRate  = Number(order.tax_rate || 0);

        const afterDiscount = subtotal - discount;
        const taxAmount     = (afterDiscount * taxRate) / 100;
        const grandTotal    = afterDiscount + taxAmount;

        totalsBox.innerHTML = `
            <div class="fv-totals-box fv-totals-box-dark">
                <div class="fv-total-row"><span>الإجمالي:</span><span>${subtotal.toFixed(2)}</span></div>
                <div class="fv-total-row"><span>الخصم:</span><span>${discount.toFixed(2)}</span></div>
                <div class="fv-total-row"><span>بعد الخصم:</span><span>${afterDiscount.toFixed(2)}</span></div>
                <div class="fv-total-row"><span>الضريبة (${taxRate}%):</span><span>${taxAmount.toFixed(2)}</span></div>
                <div class="fv-total-row total-grand"><span>الإجمالي النهائي:</span><span>${grandTotal.toFixed(2)}</span></div>
            </div>
        `;
    }

    /* ============================================================
       COLLECT UPDATED ITEMS — تجميع الأصناف بعد التعديل
    ============================================================ */
    function collectUpdatedItems_SO() {
        const rows  = FullView.content.querySelectorAll(".fv-review-table tbody tr");
        const items = [];

        rows.forEach(row => {
            const rowId      = row.dataset.rowId;
            const qtyInput   = row.querySelector(".fv-edit-qty");
            const priceInput = row.querySelector(".fv-edit-price");

            const qty   = parseFloat(qtyInput ? qtyInput.value || 0 : 0);
            const price = parseFloat(priceInput ? priceInput.value || 0 : 0);

            items.push({
                row_id: rowId,
                item_id: row.dataset.itemId || getItemIdFromRow_SO(rowId),
                quantity: qty,
                unit_price: price
            });
        });

        return items;
    }

    /* ============================================================
       GET ITEMS AFTER DELETE — بعد حذف صنف
    ============================================================ */
    function getUpdatedItemsAfterDelete_SO(deleteId) {
        const rows  = FullView.content.querySelectorAll(".fv-review-table tbody tr");
        const items = [];

        rows.forEach(row => {
            const rowId = row.dataset.rowId;
            if (rowId == deleteId) return;

            const qtyInput   = row.querySelector(".fv-edit-qty");
            const priceInput = row.querySelector(".fv-edit-price");

            const qty   = parseFloat(qtyInput ? qtyInput.value || 0 : 0);
            const price = parseFloat(priceInput ? priceInput.value || 0 : 0);

            items.push({
                row_id: rowId,
                item_id: row.dataset.itemId || getItemIdFromRow_SO(rowId),
                quantity: qty,
                unit_price: price
            });
        });

        return items;
    }

    /* ============================================================
       GET ITEM ID FROM ORIGINAL DATA
    ============================================================ */
    function getItemIdFromRow_SO(rowId) {
        const d   = (FullView.state.data.items || []);
        const row = d.find(x => String(x.id) === String(rowId));
        return row ? row.item_id : null;
    }

    /* ============================================================
       EVENTS — ربط الأحداث داخل صفحة ريفيو المبيعات
    ============================================================ */
    function bindReviewEvents_SO(canEditItems, rbac) {
        const root  = FullView.content;
        const order = (FullView.state.data || {}).order || {};

        const approveBtn = document.getElementById("fv-approve-step-btn");
        if (approveBtn && rbac.canApprove) {
            approveBtn.onclick = () => approveCurrentStep_SO(order.id);
        }

        const rejectBtn = document.getElementById("fv-reject-step-btn");
        if (rejectBtn && rbac.canReject) {
            rejectBtn.onclick = () => rejectCurrentStep_SO(order.id);
        }

        const overrideBtn = document.getElementById("fv-override-chain-btn");
        if (overrideBtn && rbac.canOverride) {
            overrideBtn.onclick = () => overrideApprovalChain_SO(order.id);
        }

        if (!canEditItems) return;

        root.querySelectorAll(".fv-edit-qty, .fv-edit-price").forEach(input => {
            input.addEventListener("input", () => {
                const row   = input.closest("tr");
                const qty   = parseFloat(row.querySelector(".fv-edit-qty").value || 0);
                const price = parseFloat(row.querySelector(".fv-edit-price").value || 0);

                row.querySelector(".fv-line-total").textContent = (qty * price).toFixed(2);
                updateTotals_SO();
            });
        });

        root.querySelectorAll(".fv-delete-item").forEach(btn => {
            btn.addEventListener("click", async () => {
                const row   = btn.closest("tr");
                const rowId = row.dataset.rowId;

                if (!(window.UIE && window.UIE.confirm ? await window.UIE.confirm({ message: "هل تريد حذف هذا الصنف؟", danger: true }) : window.confirm("هل تريد حذف هذا الصنف؟"))) return;

                const payload = {
                    order: order,
                    items: getUpdatedItemsAfterDelete_SO(rowId)
                };

                const res = await fetch(`/api/sales-orders/${order.id}/update-full`, {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify(payload)
                });

                const data = await res.json();
                if (!data.ok) {
                    uieToast("error", data.error || "فشل حذف الصنف");
                    return;
                }

                uieToast("warning", "تم حذف الصنف");

                await FullView.invalidate("so", order.id);
                await FullView.open("so", order.id);
            });
        });

        const saveBtn = root.querySelector("#fv-save-review-btn");
        if (saveBtn) {
            saveBtn.addEventListener("click", async () => {
                const payload = {
                    order: order,
                    items: collectUpdatedItems_SO()
                };

                const res = await fetch(`/api/sales-orders/${order.id}/update-full`, {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify(payload)
                });

                const data = await res.json();
                if (!data.ok) {
                    uieToast("error", data.error || "فشل حفظ التعديلات");
                    return;
                }

                uieToast("success", "تم حفظ التعديلات بنجاح");

                await FullView.invalidate("so", order.id);
                await FullView.open("so", order.id);
            });
        }

        const searchInput = document.getElementById("fv_review_item_search");
        if (searchInput) {
            let timer;
            searchInput.addEventListener("input", () => {
                clearTimeout(timer);
                timer = setTimeout(() => {
                    searchReviewItems_SO(searchInput.value);
                }, 250);
            });
        }
    }

    /* ============================================================
       SMART SEARCH — البحث الذكي عن الأصناف
    ============================================================ */
    async function searchReviewItems_SO(q) {
        const box = document.getElementById("fv_review_item_results");
        if (!box) return;

        let addBtn = document.getElementById("fv_review_add_new_item_btn");
        if (!addBtn) {
            addBtn = document.createElement("button");
            addBtn.id = "fv_review_add_new_item_btn";
            addBtn.className = "fv-btn fv-btn-primary fv-btn-dark";
            addBtn.style.display = "none";
            addBtn.style.marginTop = "6px";
            addBtn.textContent = "➕ إنشاء صنف جديد";
            addBtn.onclick = () => window.openReviewItemCreator && window.openReviewItemCreator();
            box.parentElement.appendChild(addBtn);
        }

        if (!q || q.trim().length < 2) {
            box.innerHTML = "";
            addBtn.style.display = "none";
            return;
        }

        const res  = await fetch(`/items/api/autocomplete?q=${encodeURIComponent(q)}`);
        const data = await res.json();

        if (!data.ok || !data.items || data.items.length === 0) {
            box.innerHTML = `<div class="fv-empty fv-empty-dark">لا يوجد نتائج</div>`;
            addBtn.style.display = "block";
            return;
        }

        addBtn.style.display = "none";

        box.innerHTML = data.items.map(i => `
            <div class="fv-search-row fv-search-row-dark"
                 data-id="${i.id}"
                 data-name="${i.name}"
                 data-price="${i.price}">
                ${i.name} — ${i.price}
            </div>
        `).join("");

        box.querySelectorAll(".fv-search-row").forEach(row => {
            row.addEventListener("click", () => {
                addOrMergeItem_SO({
                    id: Number(row.dataset.id),
                    name: row.dataset.name,
                    price: Number(row.dataset.price)
                });
                box.innerHTML = "";
            });
        });
    }

    /* ============================================================
       ADD OR MERGE ITEM — إضافة صنف أو دمجه
    ============================================================ */
    function addOrMergeItem_SO({ id, name, price }) {
        const tbody = FullView.content.querySelector(".fv-review-table tbody");
        if (!tbody) return;

        const existing = tbody.querySelector(`[data-item-id="${id}"]`);

        if (existing) {
            const qtyInput = existing.querySelector(".fv-edit-qty");
            qtyInput.value = Number(qtyInput.value || 0) + 1;

            const priceInput = existing.querySelector(".fv-edit-price");
            const qty        = Number(qtyInput.value);
            const pr         = Number(priceInput.value);

            existing.querySelector(".fv-line-total").textContent = (qty * pr).toFixed(2);

            existing.classList.add("fv-row-highlight");
            setTimeout(() => existing.classList.remove("fv-row-highlight"), 600);

            updateTotals_SO();
            uieToast("info", `تم زيادة كمية الصنف: ${name}`);
            return;
        }

        addItemToReview_SO({ id, name, price });
        updateTotals_SO();
        uieToast("success", `تم إضافة الصنف: ${name}`);
    }

    /* ============================================================
       SUBMIT SO — إرسال أمر البيع للاعتماد
    ============================================================ */
    FullView.submitSO = async function (id) {
        try {
            const res = await fetch(`/api/sales-orders/${id}/submit`, {
                method: "POST"
            });

            const data = await res.json().catch(() => ({}));

            if (!res.ok || !data.ok) {
                uieToast("error", data.error || "تعذر إرسال أمر البيع للاعتماد");
                return;
            }

            uieToast("success", "تم إرسال أمر البيع للاعتماد");

            await FullView.invalidate("so", id);
            await FullView.open("so", id);

        } catch (err) {
            console.error(err);
            uieToast("error", "حدث خطأ أثناء إرسال الطلب للاعتماد");
        }
    };

    /* ============================================================
       تسجيل الـ Renderer داخل FullView
    ============================================================ */
    window.SOReviewRender = renderSOReview;

    if (!window.FullViewRenderers) window.FullViewRenderers = {};
    window.FullViewRenderers["so_review"] = renderSOReview;

    /* ============================================================
       APPROVE CURRENT STEP — اعتماد المرحلة الحالية
    ============================================================ */
    async function approveCurrentStep_SO(id) {
        try {
            const res = await fetch(`/api/sales-orders/${id}/approve-step`, {
                method: "POST"
            });

            const data = await res.json().catch(() => ({}));

            if (!res.ok || !data.ok) {
                uieToast("error", data.error || "تعذر اعتماد المرحلة");
                return;
            }

            uieToast("success", "تم اعتماد المرحلة");

            await FullView.invalidate("so", id);
            await FullView.open("so", id);

        } catch (err) {
            console.error(err);
            uieToast("error", "حدث خطأ أثناء اعتماد المرحلة");
        }
    }

    /* ============================================================
       REJECT CURRENT STEP — رفض المرحلة الحالية
    ============================================================ */
    async function rejectCurrentStep_SO(id) {
        const reason = await (window.UIE && window.UIE.prompt ? window.UIE.prompt({ message: "أدخل سبب الرفض:" }) : window.prompt("أدخل سبب الرفض:"));
        if (reason === null) return;

        try {
            const res = await fetch(`/api/sales-orders/${id}/reject-step`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ reason })
            });

            const data = await res.json().catch(() => ({}));

            if (!res.ok || !data.ok) {
                uieToast("error", data.error || "تعذر رفض المرحلة");
                return;
            }

            uieToast("warning", "تم رفض المرحلة");

            await FullView.invalidate("so", id);
            await FullView.open("so", id);

        } catch (err) {
            console.error(err);
            uieToast("error", "حدث خطأ أثناء رفض المرحلة");
        }
    }

    /* ============================================================
       OVERRIDE APPROVAL CHAIN — تجاوز سلسلة الاعتماد
    ============================================================ */
    async function overrideApprovalChain_SO(id) {
        if (!(window.UIE && window.UIE.confirm ? await window.UIE.confirm({ message: "هل أنت متأكد من تجاوز سلسلة الاعتماد؟", danger: true }) : window.confirm("هل أنت متأكد من تجاوز سلسلة الاعتماد؟"))) return;

        try {
            const res = await fetch(`/api/sales-orders/${id}/override-approval`, {
                method: "POST"
            });

            const data = await res.json().catch(() => ({}));

            if (!res.ok || !data.ok) {
                uieToast("error", data.error || "تعذر تجاوز السلسلة");
                return;
            }

            uieToast("success", "تم تجاوز سلسلة الاعتماد");

            await FullView.invalidate("so", id);
            await FullView.open("so", id);

        } catch (err) {
            console.error(err);
            uieToast("error", "حدث خطأ أثناء تجاوز السلسلة");
        }
    }

})();    