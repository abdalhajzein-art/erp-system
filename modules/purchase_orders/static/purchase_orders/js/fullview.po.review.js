/* ============================================================
   FULLVIEW — PURCHASE ORDER REVIEW TAB (ULTRA DARK EDITION)
   نسخة محسّنة — Review + Receiving Summary + RBAC + Approval Chain
============================================================ */

(function () {

    /* ============================================================
       UIE TOAST — رسائل صغيرة لطيفة
    ============================================================ */
    function uieToast(type, message) {
        let container = document.querySelector(".uie-toast-container");
        if (!container) {
            container = document.createElement("div");
            container.className = "uie-toast-container";
            document.body.appendChild(container);
        }

        const toast = document.createElement("div");
        toast.className = `uie-toast ${type}`;
        toast.innerHTML = `
            <div class="icon">•</div>
            <div class="text">${message}</div>
        `;

        container.appendChild(toast);

        setTimeout(() => toast.classList.add("show"), 10);
        setTimeout(() => {
            toast.classList.remove("show");
            setTimeout(() => toast.remove(), 300);
        }, 2500);
    }

    // =======================
    // Helpers — Date Formatting
    // =======================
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
            "كانون الثاني", "شباط", "آذار", "نيسان", "أيار", "حزيران",
            "تموز", "آب", "أيلول", "تشرين الأول", "تشرين الثاني", "كانون الأول"
        ];

        const day = d.getDate();
        const month = months[d.getMonth()];
        const year = d.getFullYear();

        let hours = d.getHours();
        const minutes = d.getMinutes().toString().padStart(2, "0");
        const ampm = hours >= 12 ? "مساءً" : "صباحًا";

        hours = hours % 12;
        hours = hours ? hours : 12;

        return `${day} ${month} ${year} – ${hours}:${minutes} ${ampm}`;
    }

    /* ============================================================
       RENDER REVIEW TAB
    ============================================================ */
    function renderPOReview() {
        FullView._bindDOM();
        const content = FullView.content;
        if (!content) return;

        const root           = FullView.state.data || {};
        const order          = root.order || {};
        const items          = root.items || [];
        const receivingLines = root.receiving_lines || [];
        const returnLines    = root.return_lines || [];

        const status       = (order.status || "").toLowerCase();
        const hasReceiving = receivingLines.length > 0;

        // ===== RBAC CONTEXT =====
        const role        = (FullView.state.role || "").toLowerCase();
        const permissions = FullView.state.permissions || [];

        const can = p => permissions.includes(p);
        const is  = r => role === r.toLowerCase();

        const canApprove  = can("purchase_orders.approve")  || is("manager") || is("owner");
        const canReject   = can("purchase_orders.reject")   || is("manager") || is("owner");
        const canOverride = can("purchase_orders.override") || is("owner");
        const canClose    = can("purchase_orders.close")    || is("owner");
        const canReopen   = can("purchase_orders.reopen")   || is("owner");

        const canEditItems =
            (status === "draft" || status === "approved") &&
            !hasReceiving &&
            (can("purchase_orders.edit") || is("employee") || is("procurement") || is("owner"));

        /* ------------------------------
           WORKFLOW CARD
        ------------------------------ */
        const statusLabel = order.status || "-";
        const statusSub   = order.status_sub || "-";
        const apprStatus  = order.approval_status || "-";

        const wfDates = [
            { label: "تاريخ الإرسال",      value: formatArabicDate(normalizeDate(order.submitted_at)) },
            { label: "تاريخ الاعتماد",     value: formatArabicDate(normalizeDate(order.approved_at)) },
            { label: "تاريخ الرفض",        value: formatArabicDate(normalizeDate(order.rejected_at)) },
            { label: "تاريخ الإغلاق",      value: formatArabicDate(normalizeDate(order.closed_at)) },
            { label: "تاريخ إعادة الفتح",  value: formatArabicDate(normalizeDate(order.reopened_at)) },
        ];

        const wfReasons = [
            { label: "سبب الرفض",  value: order.rejection_reason },
            { label: "سبب الإغلاق", value: order.close_reason },
        ];

        let wfActions = [];

        if (status === "draft") {
            if (can("purchase_orders.submit") || is("employee") || is("procurement") || is("owner")) {
                wfActions.push(
                    `<button class="fv-btn fv-btn-dark" onclick="FullView.submitPO(${order.id})">إرسال للاعتماد</button>`
                );
            }
        } else if (status === "approved" || status === "partial" || status === "received") {
            if (canClose) {
                wfActions.push(
                    `<button class="fv-btn fv-btn-dark" onclick="FullView.closePOModal(${order.id})">إغلاق</button>`
                );
            }
        } else if (status === "closed") {
            if (canReopen) {
                wfActions.push(
                    `<button class="fv-btn fv-btn-dark" onclick="FullView.reopenPO(${order.id})">إعادة فتح</button>`
                );
            }
        }

        const workflowCard = `
            <div class="fv-section fv-section-dark">
                <div class="fv-section-title">حالة أمر الشراء</div>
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

        /* ------------------------------
           APPROVAL CHAIN — UI
        ------------------------------ */
        let approvalChainHTML = "";

        if (status === "submitted") {
            approvalChainHTML = `
                <div class="fv-section fv-section-dark">
                    <div class="fv-section-title">سلسلة الاعتماد</div>
                    <div id="fv-approval-chain" class="fv-approval-chain">
                        <div class="fv-empty fv-empty-dark">جاري التحميل...</div>
                    </div>

                    <div class="fv-approval-actions">
                        ${canApprove  ? `<button class="fv-btn fv-btn-success fv-btn-dark" id="fv-approve-step-btn">اعتماد المرحلة</button>` : ""}
                        ${canReject   ? `<button class="fv-btn fv-btn-danger" id="fv-reject-step-btn">رفض المرحلة</button>` : ""}
                        ${canOverride ? `<button class="fv-btn fv-btn-warning fv-btn-dark" id="fv-override-chain-btn">تجاوز السلسلة</button>` : ""}
                    </div>
                </div>
            `;
        }

        /* ------------------------------
           جدول الأصناف
        ------------------------------ */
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

        /* ------------------------------
           جدول ملخص الاستلام + المرتجع
        ------------------------------ */
        let receivingTable = `
            <div class="fv-section fv-section-dark">
                <div class="fv-section-title">ملخص الاستلام</div>
                <div class="fv-section-body">
        `;

        if (!items.length) {
            receivingTable += `<div class="fv-empty fv-empty-dark">لا توجد أصناف في هذا الطلب</div>`;
        } else {
            receivingTable += `
                <table class="fv-table fv-table-dark fv-receiving-table">
                    <thead>
                        <tr>
                            <th>الصنف</th>
                            <th>المطلوب</th>
                            <th>المستلم</th>
                            <th>المرتجع</th>
                            <th>الصافي</th>
                            <th>غير مستلم</th>
                        </tr>
                    </thead>
                    <tbody>
            `;

            items.forEach(it => {
                const ordered = Number(it.quantity || 0);

                const received = receivingLines
                    .filter(r => r.item_id === it.item_id)
                    .reduce((sum, r) => sum + Number(r.received_qty || 0), 0);

                const returned = returnLines
                    .filter(r => r.po_item_id === it.id)
                    .reduce((sum, r) => sum + Number(r.returned_qty || 0), 0);

                const net       = received - returned;
                const remaining = ordered - received;

                receivingTable += `
                    <tr>
                        <td>${it.name || "-"}</td>
                        <td>${ordered}</td>
                        <td>${received}</td>
                        <td class="fv-returned">${returned}</td>
                        <td class="fv-net">${net}</td>
                        <td>${remaining}</td>
                    </tr>
                `;
            });

            receivingTable += `
                    </tbody>
                </table>
            `;
        }

        receivingTable += `
                </div>
            </div>
        `;

        /* ------------------------------
           RENDER ALL
        ------------------------------ */
        content.innerHTML = `
            <div class="fv-review-wrapper fv-review-wrapper-dark">
                ${workflowCard}
                ${approvalChainHTML}
                ${itemsTable}
                ${receivingTable}
            </div>
        `;

        bindReviewEvents(canEditItems, { canApprove, canReject, canOverride });
        updateTotals();

        if (status === "submitted") {
            loadApprovalChain(order.id);
        }
    }

    window.POReviewRender = renderPOReview;

    /* ============================================================
       EVENTS — ربط الأحداث
    ============================================================ */
    function bindReviewEvents(canEditItems, rbac) {
        const root  = FullView.content;
        const order = (FullView.state.data || {}).order || {};

        // Approval buttons
        const approveBtn = document.getElementById("fv-approve-step-btn");
        if (approveBtn && rbac.canApprove) {
            approveBtn.onclick = () => approveCurrentStep(order.id);
        }

        const rejectBtn = document.getElementById("fv-reject-step-btn");
        if (rejectBtn && rbac.canReject) {
            rejectBtn.onclick = () => rejectCurrentStep(order.id);
        }

        const overrideBtn = document.getElementById("fv-override-chain-btn");
        if (overrideBtn && rbac.canOverride) {
            overrideBtn.onclick = () => overrideApprovalChain(order.id);
        }

        if (!canEditItems) return;

        // Live update line totals
        root.querySelectorAll(".fv-edit-qty, .fv-edit-price").forEach(input => {
            input.addEventListener("input", () => {
                const row   = input.closest("tr");
                const qty   = parseFloat(row.querySelector(".fv-edit-qty").value || 0);
                const price = parseFloat(row.querySelector(".fv-edit-price").value || 0);
                row.querySelector(".fv-line-total").textContent = (qty * price).toFixed(2);
                updateTotals();
            });
        });

        // Delete item
        root.querySelectorAll(".fv-delete-item").forEach(btn => {
            btn.addEventListener("click", async () => {
                const row   = btn.closest("tr");
                const rowId = row.dataset.rowId;

                if (!(window.UIE && window.UIE.confirm ? await window.UIE.confirm({ message: "هل تريد حذف هذا الصنف؟", danger: true }) : window.confirm("هل تريد حذف هذا الصنف؟"))) return;

                const payload = {
                    order: order,
                    items: getUpdatedItemsAfterDelete(rowId)
                };

                const res = await fetch(`/api/purchase-orders/${order.id}/update-full`, {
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

                await FullView.invalidate("po", order.id);
                await FullView.open("po", order.id);
            });
        });

        // Save changes
        const saveBtn = root.querySelector("#fv-save-review-btn");
        if (saveBtn) {
            saveBtn.addEventListener("click", async () => {
                const payload = {
                    order: order,
                    items: collectUpdatedItems()
                };

                const res = await fetch(`/api/purchase-orders/${order.id}/update-full`, {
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

                await FullView.invalidate("po", order.id);
                await FullView.open("po", order.id);
            });
        }

        // Smart search
        const searchInput = document.getElementById("fv_review_item_search");
        if (searchInput) {
            let timer;
            searchInput.addEventListener("input", () => {
                clearTimeout(timer);
                timer = setTimeout(() => {
                    searchReviewItems(searchInput.value);
                    }, 250);
            });
        }
    }

/* ============================================================
       APPROVAL CHAIN — FETCH + ACTIONS (NEW SALES-STYLE VERSION)
    ============================================================ */

    async function loadApprovalChain(orderId) {
        const box = document.getElementById("fv-approval-chain");
        if (!box) return;

        const res  = await fetch(`/api/purchase-orders/${orderId}/approval-chain`);
        const data = await res.json();

        if (!data.ok) {
            box.innerHTML = `<div class="fv-empty fv-empty-dark">تعذر تحميل سلسلة الاعتماد</div>`;
            return;
        }

        const steps = data.chain || [];

        if (!steps.length) {
            box.innerHTML = `<div class="fv-empty fv-empty-dark">لا توجد سلسلة اعتماد</div>`;
            return;
        }

        box.innerHTML = steps.map(s => `
            <div class="fv-approval-step ${s.status}">
                
                <div class="fv-step-header">
                    <span class="fv-step-role">${s.role_required}</span>
                    <span class="fv-step-status">${s.status?.toUpperCase() || "-"}</span>
                </div>

                <div class="fv-step-body">
                    <div><span>المستخدم:</span> ${s.user_id ? ("#" + s.user_id) : "-"}</div>
                    <div><span>التاريخ:</span> ${s.approved_at || "-"}</div>
                    <div><span>ملاحظة:</span> ${s.note || "-"}</div>
                </div>

            </div>
        `).join("");
    }

    async function approveCurrentStep(orderId) {
        const res  = await fetch(`/api/purchase-orders/${orderId}/approve-step`, {
            method: "POST"
        });
        const data = await res.json();

        if (!data.ok) {
            (window.UIE && window.UIE.notify ? window.UIE.notify.info(data.error || "تعذر اعتماد المرحلة") : console.info(data.error || "تعذر اعتماد المرحلة"));
            return;
        }

        (window.UIE && window.UIE.notify ? window.UIE.notify.info("تم اعتماد المرحلة") : console.info("تم اعتماد المرحلة"));
        await FullView.invalidate("po", orderId);
        await FullView.open("po", orderId);
    }

    async function rejectCurrentStep(orderId) {
        const reason = await (window.UIE && window.UIE.prompt ? window.UIE.prompt({ message: "سبب الرفض:" }) : window.prompt("سبب الرفض:"));
        if (!reason) return;

        const res  = await fetch(`/api/purchase-orders/${orderId}/reject-step`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ reason })
        });
        const data = await res.json();

        if (!data.ok) {
            (window.UIE && window.UIE.notify ? window.UIE.notify.info(data.error || "تعذر رفض المرحلة") : console.info(data.error || "تعذر رفض المرحلة"));
            return;
        }

        (window.UIE && window.UIE.notify ? window.UIE.notify.info("تم رفض المرحلة") : console.info("تم رفض المرحلة"));
        await FullView.invalidate("po", orderId);
        await FullView.open("po", orderId);
    }

    async function overrideApprovalChain(orderId) {
        if (!(window.UIE && window.UIE.confirm ? await window.UIE.confirm({ message: "هل تريد تجاوز سلسلة الاعتماد بالكامل؟", danger: true }) : window.confirm("هل تريد تجاوز سلسلة الاعتماد بالكامل؟"))) return;

        const res  = await fetch(`/api/purchase-orders/${orderId}/override-approval`, {
            method: "POST"
        });
        const data = await res.json();

        if (!data.ok) {
            (window.UIE && window.UIE.notify ? window.UIE.notify.info(data.error || "تعذر تجاوز السلسلة") : console.info(data.error || "تعذر تجاوز السلسلة"));
            return;
        }

        (window.UIE && window.UIE.notify ? window.UIE.notify.info("تم تجاوز سلسلة الاعتماد") : console.info("تم تجاوز سلسلة الاعتماد"));
        await FullView.invalidate("po", orderId);
        await FullView.open("po", orderId);
    }

    /* ============================================================
       SMART SEARCH
    ============================================================ */
    async function searchReviewItems(q) {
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
                addOrMergeItem({
                    id: Number(row.dataset.id),
                    name: row.dataset.name,
                    price: Number(row.dataset.price)
                });
                box.innerHTML = "";
            });
        });
    }

    /* ============================================================
       ADD OR MERGE ITEM
    ============================================================ */
    function addOrMergeItem({ id, name, price }) {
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

            updateTotals();
            uieToast("info", `تم زيادة كمية الصنف: ${name}`);
            return;
        }

        addItemToReview({ id, name, price });
        updateTotals();
        uieToast("success", `تم إضافة الصنف: ${name}`);
    }

    /* ============================================================
       UPDATE TOTALS
    ============================================================ */
    function updateTotals() {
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
       COLLECT UPDATED ITEMS
    ============================================================ */
    function collectUpdatedItems() {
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
                item_id: row.dataset.itemId || getItemIdFromRow(rowId),
                quantity: qty,
                unit_price: price
            });
        });

        return items;
    }

    /* ============================================================
       GET ITEMS AFTER DELETE
    ============================================================ */
    function getUpdatedItemsAfterDelete(deleteId) {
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
                item_id: row.dataset.itemId || getItemIdFromRow(rowId),
                quantity: qty,
                unit_price: price
            });
        });

        return items;
    }

    /* ============================================================
       GET ITEM ID FROM ORIGINAL DATA
    ============================================================ */
    function getItemIdFromRow(rowId) {
        const d   = (FullView.state.data.items || []);
        const row = d.find(x => String(x.id) === String(rowId));
        return row ? row.item_id : null;
    }

    /* ============================================================
       ADD NEW ITEM ROW
    ============================================================ */
    function addItemToReview({ id, name, price }) {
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

        updateTotals();

        const qtyInput   = row.querySelector(".fv-edit-qty");
        const priceInput = row.querySelector(".fv-edit-price");

        [qtyInput, priceInput].forEach(input => {
            input.addEventListener("input", () => {
                const qty = parseFloat(qtyInput.value || 0);
                const pr  = parseFloat(priceInput.value || 0);
                row.querySelector(".fv-line-total").textContent = (qty * pr).toFixed(2);
                updateTotals();
            });
        });

        const delBtn = row.querySelector(".fv-delete-item");
        delBtn.addEventListener("click", async () => {
            const order = (FullView.state.data || {}).order || {};
            if (!(window.UIE && window.UIE.confirm ? await window.UIE.confirm({ message: "هل تريد حذف هذا الصنف؟", danger: true }) : window.confirm("هل تريد حذف هذا الصنف؟"))) return;

            const payload = {
                order: order,
                items: getUpdatedItemsAfterDelete(newRowId)
            };

            const res  = await fetch(`/api/purchase-orders/${order.id}/update-full`, {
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

            await FullView.invalidate("po", order.id);
            await FullView.open("po", order.id);
        });
    }

})();