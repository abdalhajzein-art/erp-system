/* ============================================================
   FULLVIEW — PURCHASE ORDERS MODULE (PO)
   النسخة النهائية — متوافقة مع Workflow + Approval Chain + RBAC
============================================================ */

/* ============================
   RBAC HELPERS
============================ */
function fvGetRole() {
    return (FullView.state.role || "").toLowerCase();
}

function fvGetPermissions() {
    return FullView.state.permissions || [];
}

function fvCan(permission) {
    return fvGetPermissions().includes(permission);
}

function fvIs(roleName) {
    return fvGetRole() === roleName.toLowerCase();
}

/* ============================
   PO — OVERVIEW (FIXED VERSION)
============================ */
function renderOverview() {
    FullView._bindDOM();
    const content = FullView.content;
    if (!content) return;

    const o = FullView.state.data;
    if (!o) {
        content.innerHTML = `<div class="fv-error">لا توجد بيانات للعرض</div>`;
        return;
    }

    const order  = o.order || {};
    const items  = o.items || [];
    const extra  = o.extra || {};

    /* ============================
       حساب الإجمالي وعدد الأصناف
    ============================= */

    // 1) عدد الأصناف
    const itemsCount =
        extra.items_count ??
        items.length ??
        0;

    // 2) حساب الإجمالي
    const calcTotal = (items) => {
        return items.reduce((sum, i) => {
            const qty   = Number(i.quantity || 0);
            const price = Number(i.unit_price || 0);
            return sum + (qty * price);
        }, 0).toFixed(2);
    };

    const grandTotal =
        extra.grand_total ??
        order.total_price ??
        calcTotal(items);

    /* ============================
       تقدم الاستلام
    ============================= */
    const received = Number(order.receiving?.total_received || 0);
    const ordered  = Number(order.receiving?.total_ordered || 0);
    const progress = ordered > 0 ? (received / ordered) * 100 : 0;

    /* ============================
       Key-Value Helper
    ============================= */
    const kv = (label, value) => `
        <div class="fv-kv">
            <div class="fv-kv-label">${label}</div>
            <div class="fv-kv-value">${value == null ? "-" : value}</div>
        </div>
    `;

    /* ============================
       Render HTML
    ============================= */
    content.innerHTML = `
        <div class="fv-section">
            <h3>بيانات أمر الشراء</h3>
            <div class="fv-grid">
                ${kv("رقم الطلب", order.po_number)}
                ${kv("التاريخ", order.order_date)}
                ${kv("المورد", order.supplier?.name)}
                ${kv("المستودع", order.warehouse?.name)}
                ${kv("الحالة", order.status)}
                ${kv("الإجمالي", grandTotal)}
                ${kv("عدد الأصناف", itemsCount)}
            </div>
        </div>

        <div class="fv-section">
            <h3>تقدم الاستلام</h3>
            <div class="fv-progress-wrapper">
                <div class="fv-progress-bar">
                    <div class="fv-progress-fill" style="width:${progress.toFixed(1)}%;"></div>
                </div>
                <div class="fv-progress-label">
                    ${received} / ${ordered} — ${progress.toFixed(1)}%
                </div>
            </div>
        </div>

        <div class="fv-section">
            <h3>الأصناف</h3>
            ${FullView.renderTable(
                ["الصنف", "الكمية", "السعر", "الإجمالي"],
                items.map(i => [
                    i.name,
                    i.quantity,
                    i.unit_price,
                    i.total_price
                ])
            )}
        </div>
    `;
}

/* ============================
   PO — RELATIONS (FINAL + SHIPMENTS)
============================ */
function renderRelations() {
    FullView._bindDOM();
    const content = FullView.content;
    if (!content) return;

    const o = FullView.state.data;
    const order = o.order || {};

    const list = (title, arr, mapFn) => `
        <div class="fv-subsection">
            <h4>${title}</h4>
            <ul class="fv-list">
                ${arr.map(mapFn).map(v => `<li>${v}</li>`).join("")}
            </ul>
        </div>
    `;

    let html = `<div class="fv-section"><h3>العلاقات</h3>`;

    /* ============================
       المورد
    ============================= */
    html += list("المورد", [order.supplier], s =>
        `${s?.name || "-"}`
    );

    /* ============================
       المستودع
    ============================= */
    html += list("المستودع", [order.warehouse], w =>
        `${w?.name || "-"} — ${w?.location || ""}`
    );

    /* ============================
       الأصناف
    ============================= */
    html += list("الأصناف", o.items || [], it =>
        `${it.name} — كمية: ${it.quantity} — سعر: ${it.unit_price}`
    );

    /* ============================
       الشحنات المرتبطة (جديد)
    ============================= */
    const shipments = o.shipments || [];

    if (shipments.length > 0) {
        html += `
            <div class="fv-subsection">
                <h4>الشحنات المرتبطة</h4>

                <table class="fv-table">
                    <thead>
                        <tr>
                            <th>رقم SO</th>
                            <th>رقم الشحنة</th>
                            <th>الصنف</th>
                            <th>الكمية</th>
                            <th>التاريخ</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${shipments.map(sh => `
                            <tr>
                                <td>${sh.sales_order_id || "-"}</td>
                                <td>${sh.shipment_id || "-"}</td>
                                <td>${sh.item_name || "-"}</td>
                                <td>${sh.quantity}</td>
                                <td>${sh.created_at}</td>
                            </tr>
                        `).join("")}
                    </tbody>
                </table>
            </div>
        `;
    } else {
        html += `
            <div class="fv-subsection">
                <h4>الشحنات المرتبطة</h4>
                <div class="fv-empty">لا توجد شحنات مرتبطة بهذا الطلب</div>
            </div>
        `;
    }

    html += `</div>`;
    content.innerHTML = html;
}

/* ============================
   ACTIVITY
============================ */
function renderActivity() {
    FullView._bindDOM();
    const content = FullView.content;
    if (!content) return;

    const timeline = FullView.state.data.timeline || [];

    if (!timeline.length) {
        content.innerHTML = `<div class="fv-empty">لا يوجد نشاط مسجل</div>`;
        return;
    }

    content.innerHTML = `
        <div class="fv-section">
            <h3>سجل النشاط</h3>
            <ul class="fv-timeline">
                ${timeline.map(t => `
                    <li class="fv-tl-item">
                        <div class="fv-tl-header">
                            <span class="fv-tl-action">${t.action}</span>
                            <span class="fv-tl-date">${t.created_at}</span>
                        </div>
                        ${t.note ? `<div class="fv-tl-note">${t.note}</div>` : ""}
                    </li>
                `).join("")}
            </ul>
        </div>
    `;
}

/* ============================
   FILES
============================ */
function renderFiles() {
    FullView._bindDOM();
    const content = FullView.content;
    if (!content) return;

    const files = FullView.state.data.files || [];

    if (!files.length) {
        content.innerHTML = `<div class="fv-empty">لا توجد ملفات مرفقة</div>`;
        return;
    }

    content.innerHTML = `
        <div class="fv-section">
            <h3>الملفات المرفقة</h3>
            <ul class="fv-files">
                ${files.map(f => `
                    <li class="fv-file-item">
                        <div class="fv-file-main">
                            <a href="${f.url || "#"}" target="_blank" class="fv-file-name">
                                ${f.name || "ملف بدون اسم"}
                            </a>
                            <span class="fv-file-size">${f.size || ""}</span>
                        </div>
                        <div class="fv-file-meta">
                            ${f.uploaded_at ? `تاريخ الرفع: ${f.uploaded_at}` : ""}
                            ${f.uploader ? ` — بواسطة: ${f.uploader}` : ""}
                        </div>
                    </li>
                `).join("")}
            </ul>
        </div>
    `;
}

/* ============================
   RECEIVING
============================ */
function renderReceiving() {
    FullView._bindDOM();
    const content = FullView.content;
    if (!content) return;

    const o      = FullView.state.data;
    const order  = o.order || {};
    const items  = o.items || [];
    const lines  = o.receiving_lines || [];
    const status = (order.status || "").toLowerCase();
    const started = FullView.state.receivingMode === true;

    if (!items.length) {
        content.innerHTML = `<div class="fv-empty">لا توجد أصناف في هذا الطلب</div>`;
        return;
    }

    const remaining = items.reduce((s, it) => s + (it.remaining_qty || 0), 0);

    if (remaining === 0 && status !== "draft" && status !== "submitted") {
        content.innerHTML = `
            <div class="fv-section">
                <h3>تنفيذ الاستلام</h3>
                <div class="fv-info-msg">تم استلام هذا الطلب بالكامل — لا يمكن تعديل الكميات.</div>

                <table class="recv-table">
                    <thead>
                        <tr>
                            <th>الصنف</th>
                            <th>المطلوب</th>
                            <th>المستلم</th>
                            <th>المتبقي</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${items.map(it => `
                            <tr>
                                <td>${it.name}</td>
                                <td>${it.quantity}</td>
                                <td>${it.received_qty || 0}</td>
                                <td>${it.remaining_qty || 0}</td>
                            </tr>
                        `).join("")}
                    </tbody>
                </table>

                ${renderReceivingHistory(lines)}
            </div>
        `;
        return;
    }

    if (status === "received") {
        content.innerHTML = `
            <div class="fv-section">
                <h3>تنفيذ الاستلام</h3>
                <div class="fv-info-msg">تم استلام هذا الطلب بالكامل — لا يمكن تعديل الكميات.</div>

                <table class="recv-table">
                    <thead>
                        <tr>
                            <th>الصنف</th>
                            <th>المطلوب</th>
                            <th>المستلم</th>
                            <th>المتبقي</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${items.map(it => `
                            <tr>
                                <td>${it.name}</td>
                                <td>${it.quantity}</td>
                                <td>${it.received_qty || 0}</td>
                                <td>${it.remaining_qty || 0}</td>
                            </tr>
                        `).join("")}
                    </tbody>
                </table>

                ${renderReceivingHistory(lines)}
            </div>
        `;
        return;
    }

    if (status === "approved" && lines.length === 0 && !started) {
        content.innerHTML = `
            <div class="fv-section">
                <h3>تنفيذ الاستلام</h3>

                <div class="fv-info-msg">
                    الطلب معتمد — اضغط زر "استلام" من الأعلى لبدء عملية الاستلام.
                </div>

                <div class="fv-placeholder">
                    <div class="fv-empty">لم تبدأ عملية الاستلام بعد</div>
                </div>

                ${renderReceivingHistory(lines)}
            </div>
        `;
        return;
    }

    if (status === "partial" || (status === "approved" && (started || lines.length > 0))) {
        content.innerHTML = `
            <div class="fv-section">
                <h3>تنفيذ الاستلام</h3>

                <table class="recv-table">
                    <thead>
                        <tr>
                            <th>الصنف</th>
                            <th>المطلوب</th>
                            <th>المستلم</th>
                            <th>المتبقي</th>
                            <th>استلام الآن</th>
                            <th>السعر الفعلي</th>
                        </tr>
                    </thead>

                    <tbody id="po-recv-body">
                        ${items.map(it => `
                            <tr data-item-id="${it.item_id}">
                                <td>${it.name}</td>
                                <td>${it.quantity}</td>
                                <td>${it.received_qty || 0}</td>
                                <td>${it.remaining_qty}</td>

                                <td>
                                    <input type="number"
                                           class="recv-qty po-recv-qty"
                                           min="0"
                                           max="${it.remaining_qty}"
                                           value="0"
                                           step="0.01">
                                </td>

                                <td>
                                    <input type="number"
                                           class="po-recv-price"
                                           min="0"
                                           value="${it.unit_price || 0}"
                                           step="0.01">
                                </td>
                            </tr>
                        `).join("")}
                    </tbody>
                </table>

                <div class="recv-actions">
                    <button class="fv-btn green" id="po-recv-confirm">تنفيذ الاستلام</button>
                </div>

                ${renderReceivingHistory(lines)}
            </div>
        `;

        setTimeout(attachReceivingEvents, 0);
        return;
    }
}

/* ============================
   RECEIVING HISTORY — FINAL (WITH COLORS + FORMATTING)
============================ */
function renderReceivingHistory(lines) {

    // Formatter with commas
    function fmt(num) {
        return Number(num).toLocaleString('en-US');
    }

    if (!lines || !lines.length) {
        return `
            <div class="fv-section" style="margin-top:18px;">
                <div class="fv-section-title">سجل الاستلام</div>
                <div class="fv-section-body">
                    <div class="fv-empty">لا توجد عمليات استلام مسجلة</div>
                </div>
            </div>
        `;
    }

    return `
        <div class="fv-section" style="margin-top:18px;">
            <div class="fv-section-title">سجل الاستلام</div>
            <div class="fv-section-body">
                <table class="fv-table fv-receiving-table">
                    <thead>
                        <tr>
                            <th>التاريخ</th>
                            <th>الصنف</th>
                            <th>الكمية</th>
                            <th>السعر الأصلي</th>
                            <th>السعر الفعلي</th>
                            <th>الفرق</th>
                            <th>النسبة</th>
                            <th>المستخدم</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${lines.map(l => {

                            const v = Number(l.variance_amount || 0);

                            const rowClass =
                                v > 0 ? "fv-variance-positive" :
                                v < 0 ? "fv-variance-negative" :
                                "";

                            return `
                                <tr class="${rowClass}">
                                    <td>${l.created_at}</td>
                                    <td>${l.item_name}</td>
                                    <td>${fmt(l.received_qty)}</td>

                                    <td>${fmt((l.po_unit_price ?? 0).toFixed(2))}</td>
                                    <td>${fmt(Number(l.unit_price).toFixed(2))}</td>

                                    <td>${fmt((l.variance_amount ?? 0).toFixed(2))}</td>
                                    <td>${fmt((l.variance_percent ?? 0).toFixed(1))}%</td>

                                    <td>${l.user || "-"}</td>
                                </tr>
                            `;
                        }).join("")}
                    </tbody>
                </table>
            </div>
        </div>
    `;
}

/* ============================
   EVENTS — FINAL
============================ */
function attachReceivingEvents() {

    FullView._bindDOM();
    const content = FullView.content;
    if (!content) return;

    // ضبط الكمية
    content.querySelectorAll(".po-recv-qty").forEach(input => {
        input.addEventListener("input", () => {
            const max = Number(input.max);
            let val   = Number(input.value);

            if (val > max) input.value = max;
            if (val < 0)   input.value = 0;
        });
    });

    // زر تنفيذ الاستلام
    const btn = document.getElementById("po-recv-confirm");
    if (btn) {
        btn.addEventListener("click", confirmReceiving);
    }
}

/* ============================
   CONFIRM RECEIVING — FINAL
============================ */
async function confirmReceiving() {

    FullView._bindDOM();
    const content = FullView.content;
    if (!content) return;

    const o       = FullView.state.data;
    const order   = o.order || {};
    const orderId = order.id;

    if (!orderId) {
        (window.UIE && window.UIE.notify ? window.UIE.notify.info("بيانات أمر الشراء غير متوفرة") : console.info("بيانات أمر الشراء غير متوفرة"));
        return;
    }

    let lines = [];

    content.querySelectorAll("#po-recv-body tr").forEach(row => {

        const itemId = Number(row.dataset.itemId);

        const qtyInput = row.querySelector(".po-recv-qty");
        const qty = Number(qtyInput?.value || 0);

        const priceInput = row.querySelector(".po-recv-price");
        const price = Number(priceInput?.value || 0);

        if (qty <= 0) return;

        const max = Number(qtyInput.max || 0);
        const safeQty = Math.min(qty, max);

        if (safeQty > 0) {
            lines.push({
                item_id: itemId,
                quantity: safeQty,
                unit_price: price
            });
        }
    });

    if (lines.length === 0) {
        (window.UIE && window.UIE.notify ? window.UIE.notify.info("لم يتم إدخال أي كميات للاستلام") : console.info("لم يتم إدخال أي كميات للاستلام"));
        return;
    }

    try {
        const res = await fetch(`/api/purchase-orders/${orderId}/receive`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ lines })
        });

        const data = await res.json().catch(() => ({}));

        if (!res.ok || !data.ok) {
            (window.UIE && window.UIE.notify ? window.UIE.notify.info(data.error || "تعذر تنفيذ الاستلام") : console.info(data.error || "تعذر تنفيذ الاستلام"));
            return;
        }

        (window.UIE && window.UIE.notify ? window.UIE.notify.info("تم تنفيذ الاستلام بنجاح") : console.info("تم تنفيذ الاستلام بنجاح"));

        FullView.state.receivingMode = false;

        await FullView.invalidate("po", orderId);
        await FullView.open("po", orderId);

    } catch (e) {
        console.error(e);
        (window.UIE && window.UIE.notify ? window.UIE.notify.info("حدث خطأ أثناء تنفيذ الاستلام") : console.info("حدث خطأ أثناء تنفيذ الاستلام"));
    }
}

/* ============================
   REVIEW TAB LOADER
============================ */
function renderReviewTab() {
    if (window.POReviewRender) {
        window.POReviewRender();
    } else {
        FullView.content.innerHTML = `<div class="fv-error">ملف المراجعة غير محمّل</div>`;
    }
}

/* ============================================================
   RETURN TAB LOADER
============================================================ */
function renderReturnTab() {
    if (window.POReturnRender) {
        window.POReturnRender();
    } else {
        FullView.content.innerHTML = `<div class="fv-error">ملف المرتجع غير محمّل</div>`;
    }
}

/* ============================================================
   START RETURN
============================================================ */
FullView.startReturn = function(id) {
    FullView.state.activeTab = "return";
    FullView.open("po", id);
};

/* ============================================================
   SUBMIT — تنفيذ الإرسال (بدون مودال)
============================================================ */
FullView.submitPO = async function(id) {

    try {
        const res = await fetch(`/api/purchase-orders/${id}/submit`, {
            method: "POST",
            headers: { "Content-Type": "application/json" }
        });

        const data = await res.json().catch(() => ({}));

        if (!res.ok || !data.ok) {
            (window.UIE && window.UIE.notify ? window.UIE.notify.info(data.error || "تعذر إرسال الطلب للاعتماد") : console.info(data.error || "تعذر إرسال الطلب للاعتماد"));
            return;
        }

        (window.UIE && window.UIE.notify ? window.UIE.notify.info("تم إرسال الطلب للاعتماد") : console.info("تم إرسال الطلب للاعتماد"));

        await FullView.invalidate("po", id);
        await FullView.open("po", id);

    } catch (e) {
        console.error(e);
        (window.UIE && window.UIE.notify ? window.UIE.notify.info("حدث خطأ أثناء إرسال الطلب") : console.info("حدث خطأ أثناء إرسال الطلب"));
    }
};

/* ============================
   ACTIONS — CLOSE
============================ */
FullView.closePOModal = async function(id) {
    const reason = await (window.UIE && window.UIE.prompt ? window.UIE.prompt({ message: "سبب الإغلاق:" }) : window.prompt("سبب الإغلاق:"));
    if (!reason) return;
    FullView.closePO(id, reason);
};

FullView.closePO = async function(id, reason) {
    const res = await fetch(`/api/purchase-orders/${id}/close`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ reason })
    });
    const data = await res.json();
    if (!data.ok) return (window.UIE && window.UIE.notify ? window.UIE.notify.info(data.error || "تعذر إغلاق الطلب") : console.info(data.error || "تعذر إغلاق الطلب"));

    FullView.state.receivingMode = false;

    (window.UIE && window.UIE.notify ? window.UIE.notify.info("تم إغلاق الطلب") : console.info("تم إغلاق الطلب"));
    await FullView.invalidate("po", id);
    await FullView.open("po", id);
};

/* ============================
   ACTIONS — REOPEN
============================ */
FullView.reopenPO = async function(id) {
    const res = await fetch(`/api/purchase-orders/${id}/reopen`, { method: "POST" });
    const data = await res.json();
    if (!data.ok) return (window.UIE && window.UIE.notify ? window.UIE.notify.info(data.error || "تعذر إعادة فتح الطلب") : console.info(data.error || "تعذر إعادة فتح الطلب"));

    FullView.state.receivingMode = false;

    (window.UIE && window.UIE.notify ? window.UIE.notify.info("تم إعادة فتح الطلب") : console.info("تم إعادة فتح الطلب"));
    await FullView.invalidate("po", id);
    await FullView.open("po", id);
};

/* ============================
   START RECEIVING
============================ */
FullView.startReceiving = function(id) {
    FullView.state.receivingMode = true;
    FullView.state.activeTab = "receiving";
    FullView.open("po", id);
};

/* ============================
   EXPORTS
============================ */
FullView.exportPOPDF = function (id) {
    window.open(`/purchase-orders/${id}/export/pdf`, "_blank");
};

FullView.exportPOExcel = function (id) {
    window.open(`/purchase-orders/${id}/export/excel`, "_blank");
};

/* ============================
   RENDER ACTION BUTTONS — FINAL (RBAC)
============================ */
FullView.renderActions = function() {

    FullView._bindDOM();
    const actionsContainer = document.getElementById("fv-actions");
    if (!actionsContainer) return;

    if (FullView.state.type !== "po") {
        actionsContainer.innerHTML = "";
        return;
    }

    const o      = FullView.state.data;
    const order  = o.order || {};
    const status = (order.status || "").toLowerCase();
    const id     = order.id;

    const received     = Number(order.receiving?.total_received || 0);
    const hasReceiving = received > 0;

    const role        = fvGetRole();
    const permissions = fvGetPermissions();

    const can = fvCan;
    const is  = fvIs;

    let actionButtons = [];
    let reportButtons = [];

    /* 🔥 حساب المتبقي لإخفاء زر استكمال الاستلام */
    const remaining = o.items?.reduce((s, it) => s + (it.remaining_qty || 0), 0);

    /* ============================
       DRAFT
    ============================= */
    if (status === "draft") {

        if (can("purchase_orders.submit") || is("employee") || is("procurement") || is("owner")) {
            actionButtons.push(
                `<button class="fv-btn blue" onclick="FullView.submitPO(${id})">إرسال للاعتماد</button>`
            );
        }
    }

    /* ============================
       SUBMITTED
    ============================= */
    else if (status === "submitted") {
        // لا أزرار في الهيدر — الاعتماد يتم من تبويب المراجعة
    }

    /* ============================
       APPROVED — قبل أي استلام
    ============================= */
    else if (status === "approved" && !hasReceiving) {

        if (can("purchase_orders.receive") || is("warehouse") || is("owner")) {
            actionButtons.push(
                `<button class="fv-btn blue" onclick="FullView.startReceiving(${id})">استلام</button>`
            );
        }

        if (can("purchase_orders.close") || is("owner")) {
            actionButtons.push(
                `<button class="fv-btn orange" onclick="FullView.closePOModal(${id})">إغلاق</button>`
            );
        }
    }

    /* ============================
       APPROVED — بعد أول استلام
       🔥 تعديل: إخفاء زر استكمال الاستلام إذا remaining = 0
    ============================= */
    else if (status === "approved" && hasReceiving && remaining > 0) {

        if (can("purchase_orders.receive") || is("warehouse") || is("owner")) {
            actionButtons.push(
                `<button class="fv-btn blue" onclick="FullView.startReceiving(${id})">استكمال الاستلام</button>`
            );
        }

        if (can("purchase_orders.return") || is("owner")) {
            actionButtons.push(
                `<button class="fv-btn orange" onclick="FullView.startReturn(${id})">مرتجع</button>`
            );
        }

        if (can("purchase_orders.close") || is("owner")) {
            actionButtons.push(
                `<button class="fv-btn orange" onclick="FullView.closePOModal(${id})">إغلاق</button>`
            );
        }
    }
/* ============================
       APPROVED — استلام كامل (remaining = 0)
       🔥 زر المرتجع يجب أن يظهر هنا
    ============================= */
    else if (status === "approved" && hasReceiving && remaining === 0) {

        if (can("purchase_orders.return") || is("owner")) {
            actionButtons.push(
                `<button class="fv-btn orange" onclick="FullView.startReturn(${id})">مرتجع</button>`
            );
        }

        if (can("purchase_orders.close") || is("owner")) {
            actionButtons.push(
                `<button class="fv-btn orange" onclick="FullView.closePOModal(${id})">إغلاق</button>`
            );
        }
    }
    /* ============================
       PARTIAL
    ============================= */
    else if (status === "partial") {

        if (can("purchase_orders.receive") || is("warehouse") || is("owner")) {
            actionButtons.push(
                `<button class="fv-btn blue" onclick="FullView.startReceiving(${id})">استكمال الاستلام</button>`
            );
        }

        if (can("purchase_orders.return") || is("owner")) {
            actionButtons.push(
                `<button class="fv-btn orange" onclick="FullView.startReturn(${id})">مرتجع</button>`
            );
        }

        if (can("purchase_orders.close") || is("owner")) {
            actionButtons.push(
                `<button class="fv-btn orange" onclick="FullView.closePOModal(${id})">إغلاق</button>`
            );
        }
    }

    /* ============================
       RECEIVED
    ============================= */
    else if (status === "received") {

        if (can("purchase_orders.return") || is("owner")) {
            actionButtons.push(
                `<button class="fv-btn orange" onclick="FullView.startReturn(${id})">مرتجع</button>`
            );
        }

        if (can("purchase_orders.close") || is("owner")) {
            actionButtons.push(
                `<button class="fv-btn orange" onclick="FullView.closePOModal(${id})">إغلاق</button>`
            );
        }
    }

    /* ============================
       CLOSED
    ============================= */
    else if (status === "closed") {

        if (can("purchase_orders.reopen") || is("owner")) {
            actionButtons.push(
                `<button class="fv-btn blue" onclick="FullView.reopenPO(${id})">إعادة فتح</button>`
            );
        }
    }

    /* ============================
       REPORT BUTTONS
    ============================= */
    reportButtons.push(
        `<button class="fv-btn dark" onclick="FullView.exportPOPDF(${id})">PDF</button>`
    );
    reportButtons.push(
        `<button class="fv-btn dark" onclick="FullView.exportPOExcel(${id})">Excel</button>`
    );

    actionsContainer.innerHTML = `
        <div class="fv-actions">
            ${actionButtons.join("")}
            ${actionButtons.length ? `<span class="fv-sep"></span>` : ""}
            ${reportButtons.join("")}
        </div>
    `;
};