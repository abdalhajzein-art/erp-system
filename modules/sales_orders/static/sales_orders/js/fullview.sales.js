/* ============================
   RBAC HELPERS — SALES ORDERS
============================ */
function soGetRole() {
    return (FullView.state.role || "").toLowerCase();
}

function soGetPermissions() {
    return FullView.state.permissions || [];
}

function soCan(permission) {
    return soGetPermissions().includes(permission);
}

function soIs(roleName) {
    return soGetRole() === roleName.toLowerCase();
}

/* ============================================================
   SO — OVERVIEW (مطابق لفلسفة المشتريات)
============================================================ */
function renderOverview_so() {

    FullView._bindDOM();
    const content = FullView.content;
    if (!content) return;

    const root   = FullView.state.data;
    const order  = (root.details?.order) || root.order || {};
    const items  = (root.details?.items) || root.items || [];
    const totals = (root.details?.totals) || root.totals || {};
    const ship   = (root.details?.delivery) || root.delivery || {};

    const shipped  = Number(totals.shipped_sum || ship.total_shipped || 0);
    const ordered  = Number(totals.ordered_sum || ship.total_ordered || 0);
    const progress = ordered > 0 ? (shipped / ordered) * 100 : 0;

    const kv = (label, value) => `
        <div class="fv-kv">
            <div class="fv-kv-label">${label}</div>
            <div class="fv-kv-value">${value ?? "-"}</div>
        </div>
    `;

    content.innerHTML = `
        <div class="fv-section">
            <h3>بيانات أمر البيع</h3>
            <div class="fv-grid">
                ${kv("رقم الطلب", order.so_number || order.id)}
                ${kv("التاريخ", order.order_date)}
                ${kv("العميل", order.customer?.name)}
                ${kv("المستودع", order.warehouse?.name)}
                ${kv("الحالة", order.status)}
                ${kv("الإجمالي", totals.total_amount)}
                ${kv("عدد الأصناف", totals.items_count)}
            </div>
        </div>

        <div class="fv-section">
            <h3>تقدم الشحن</h3>
            <div class="fv-progress-wrapper">
                <div class="fv-progress-bar">
                    <div class="fv-progress-fill" style="width:${progress.toFixed(1)}%;"></div>
                </div>
                <div class="fv-progress-label">
                    ${shipped} / ${ordered} — ${progress.toFixed(1)}%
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

/* ============================================================
   SO — RELATIONS
============================================================ */
function renderRelations_so() {

    FullView._bindDOM();
    const content = FullView.content;
    if (!content) return;

    const o = FullView.state.data;

    const list = (title, arr, mapFn) => `
        <div class="fv-subsection">
            <h4>${title}</h4>
            <ul class="fv-list">
                ${arr.map(mapFn).map(v => `<li>${v}</li>`).join("")}
            </ul>
        </div>
    `;

    let html = `<div class="fv-section"><h3>العلاقات</h3>`;

    html += list("الأصناف", o.items || [], it =>
        `${it.name} — كمية: ${it.quantity} — سعر: ${it.unit_price}`
    );

    html += list("العميل", [o.customer], c =>
        `${c?.name || "-"}`
    );

    html += list("المستودع", [o.warehouse], w =>
        `${w?.name || "-"} — ${w?.location || ""}`
    );

    html += `</div>`;
    content.innerHTML = html;
}

/* ============================================================
   SO — ACTIVITY
============================================================ */
function renderActivity_so() {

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

/* ============================================================
   SO — FILES
============================================================ */
function renderFiles_so() {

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

/* ============================================================
   SHIPPING — SALES ORDERS (SO)
   مطابق 1:1 لفلسفة RECEIVING في المشتريات
============================================================ */
function renderShipping() {

    FullView._bindDOM();
    const content = FullView.content;
    if (!content) return;

    const root     = FullView.state.data;
    const order    = (root.details?.order) || root.order || {};
    const items    = (root.details?.items) || root.items || [];
    const delivery = (root.details?.delivery) || root.delivery || {};
    const lines    = delivery.shipments || [];

    const status   = (order.status || "").toLowerCase();
    const started  = FullView.state.shippingMode === true;

    if (!items.length) {
        content.innerHTML = `<div class="fv-empty">لا توجد أصناف في هذا الطلب</div>`;
        return;
    }

    /* ============================
       حساب المتبقي
    ============================= */
    const remaining = items.reduce((s, it) => s + (it.remaining_qty || 0), 0);

    /* ============================
       حالة: شحن كامل
    ============================= */
    if (remaining === 0 && status !== "draft" && status !== "approved") {
        content.innerHTML = `
            <div class="fv-section">
                <h3>تنفيذ الشحن</h3>
                <div class="fv-info-msg">تم شحن هذا الطلب بالكامل — لا يمكن تعديل الكميات.</div>

                <div class="shipping-table-wrapper">
                    <table class="recv-table">
                        <thead>
                            <tr>
                                <th>الصنف</th>
                                <th>المطلوب</th>
                                <th>المشحون</th>
                                <th>المتبقي</th>
                            </tr>
                        </thead>
                        <tbody>
                            ${items.map(it => `
                                <tr>
                                    <td>${it.name}</td>
                                    <td>${it.quantity}</td>
                                    <td>${it.shipped_qty || 0}</td>
                                    <td>${it.remaining_qty || 0}</td>
                                </tr>
                            `).join("")}
                        </tbody>
                    </table>
                </div>

                ${renderShippingHistory_so(lines)}
            </div>
        `;
        return;
    }

    /* ============================
       حالة: SHIPPED (مقفلة)
    ============================= */
    if (status === "shipped") {
        content.innerHTML = `
            <div class="fv-section">
                <h3>تنفيذ الشحن</h3>
                <div class="fv-info-msg">تم شحن هذا الطلب بالكامل — لا يمكن تعديل الكميات.</div>

                <div class="shipping-table-wrapper">
                    <table class="recv-table">
                        <thead>
                            <tr>
                                <th>الصنف</th>
                                <th>المطلوب</th>
                                <th>المشحون</th>
                                <th>المتبقي</th>
                            </tr>
                        </thead>
                        <tbody>
                            ${items.map(it => `
                                <tr>
                                    <td>${it.name}</td>
                                    <td>${it.quantity}</td>
                                    <td>${it.shipped_qty || 0}</td>
                                    <td>${it.remaining_qty || 0}</td>
                                </tr>
                            `).join("")}
                        </tbody>
                    </table>
                </div>

                ${renderShippingHistory_so(lines)}
            </div>
        `;
        return;
    }

    /* ============================
       APPROVED — قبل أي شحن
    ============================= */
    if (status === "approved" && lines.length === 0 && !started) {
        content.innerHTML = `
            <div class="fv-section">
                <h3>تنفيذ الشحن</h3>

                <div class="fv-info-msg">
                    الطلب معتمد — اضغط زر "شحن" من الأعلى لبدء عملية الشحن.
                </div>

                <div class="fv-placeholder">
                    <div class="fv-empty">لم تبدأ عملية الشحن بعد</div>
                </div>

                ${renderShippingHistory_so(lines)}
            </div>
        `;
        return;
    }

    /* ============================
       PARTIAL أو APPROVED بعد بدء الشحن
    ============================= */
    if (["partial", "partially_shipped"].includes(status) || 
          (status === "approved" && (started || lines.length > 0))) {

        content.innerHTML = `
            <div class="fv-section">
                <h3>تنفيذ الشحن</h3>

                <div class="shipping-table-wrapper">
                    <table class="recv-table">
                        <thead>
                            <tr>
                                <th>الصنف</th>
                                <th>المطلوب</th>
                                <th>المشحون</th>
                                <th>المتبقي</th>
                                <th>شحن الآن</th>
                            </tr>
                        </thead>

                        <tbody id="so-ship-body">
                            ${items.map(it => `
                                <tr data-item-id="${it.item_id}" data-so-item-id="${it.id}">
                                    <td>${it.name}</td>
                                    <td>${it.quantity}</td>
                                    <td>${it.shipped_qty || 0}</td>
                                    <td>${it.remaining_qty}</td>

                                    <td>
                                        <input type="number"
                                               class="recv-qty so-ship-qty"
                                               min="0"
                                               max="${it.remaining_qty}"
                                               value="0"
                                               step="0.01">
                                    </td>
                                </tr>
                            `).join("")}
                        </tbody>
                    </table>
                </div>

                <div class="recv-actions">
                    <button class="fv-btn green" id="so-ship-confirm">تنفيذ الشحن</button>
                </div>

                ${renderShippingHistory_so(lines)}
            </div>
        `;

        setTimeout(attachShippingEvents_so, 0);
        return;
    }
}

/* ============================================================
   SHIPPING HISTORY — SALES ORDERS (SO)
============================================================ */
function renderShippingHistory_so(lines) {

    if (!lines || !lines.length) {
        return `
            <div class="fv-section" style="margin-top:18px;">
                <div class="fv-section-title">سجل الشحنات</div>
                <div class="fv-section-body">
                    <div class="fv-empty">لا توجد شحنات مسجلة</div>
                </div>
            </div>
        `;
    }

    return `
        <div class="fv-section" style="margin-top:18px;">
            <div class="fv-section-title">سجل الشحنات</div>
            <div class="fv-section-body">
                <table class="fv-table fv-receiving-table">
                    <thead>
                        <tr>
                            <th>التاريخ</th>
                            <th>الصنف</th>
                            <th>الكمية</th>
                            <th>المستخدم</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${lines.flatMap(sh =>
                            sh.lines.map(ln => `
                                <tr>
                                    <td>${sh.created_at}</td>
                                    <td>${ln.item_name}</td>
                                    <td>${ln.qty}</td>
                                    <td>${sh.user || "-"}</td>
                                </tr>
                            `)
                        ).join("")}
                    </tbody>
                </table>
            </div>
        </div>
    `;
}

/* ============================================================
   EVENTS — SHIPPING (SO)
   مطابق 1:1 لفلسفة RECEIVING EVENTS في المشتريات
============================================================ */
function attachShippingEvents_so() {

    FullView._bindDOM();
    const content = FullView.content;
    if (!content) return;

    /* ============================
       ضبط قيم الإدخال
       - منع القيم السالبة
       - منع تجاوز المتبقي
    ============================= */
    content.querySelectorAll(".so-ship-qty").forEach(input => {
        input.addEventListener("input", () => {
            const max = Number(input.max);
            let val   = Number(input.value);

            if (val > max) input.value = max;
            if (val < 0)   input.value = 0;
        });
    });

    /* ============================
       زر تنفيذ الشحن
    ============================= */
    const btn = document.getElementById("so-ship-confirm");
    if (btn) {
        btn.addEventListener("click", confirmShipping_so);
    }
}

/* ============================================================
   CONFIRM SHIPPING — SALES ORDERS (SO)
   مطابق 1:1 لفلسفة CONFIRM RECEIVING في المشتريات
============================================================ */
async function confirmShipping_so() {

    FullView._bindDOM();
    const content = FullView.content;
    if (!content) return;

    const root    = FullView.state.data;
    const order   = (root.details?.order) || root.order || {};
    const orderId = order.id;

    if (!orderId) {
        (window.UIE && window.UIE.notify ? window.UIE.notify.info("بيانات أمر البيع غير متوفرة") : console.info("بيانات أمر البيع غير متوفرة"));
        return;
    }

    let lines = [];

/* ============================
       جمع السطور من جدول الشحن
    ============================= */
    content.querySelectorAll("#so-ship-body tr").forEach(row => {

        const itemId = Number(row.dataset.itemId);
        const soItemId = Number(row.dataset.soItemId);   // 👈 الجديد

        const input  = row.querySelector(".so-ship-qty");
        if (!input) return;

        const qty = Number(input.value || 0);
        if (qty <= 0) return;

        const max = Number(input.max || 0);
        const safeQty = Math.min(qty, max);

        if (safeQty > 0) {
            lines.push({
                item_id: itemId,
                quantity: safeQty,
                sales_order_item_id: soItemId   // 👈 الجديد
            });
        }
    });

    if (lines.length === 0) {
        (window.UIE && window.UIE.notify ? window.UIE.notify.info("لم يتم إدخال أي كميات للشحن") : console.info("لم يتم إدخال أي كميات للشحن"));
        return;
    }

    /* ============================
       تنفيذ الشحن عبر API
    ============================= */
    try {
        const res = await fetch(`/api/sales-orders/${orderId}/ship`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ lines })
        });

        const data = await res.json().catch(() => ({}));

        if (!res.ok || !data.ok) {
            (window.UIE && window.UIE.notify ? window.UIE.notify.info(data.error || "تعذر تنفيذ الشحن") : console.info(data.error || "تعذر تنفيذ الشحن"));
            return;
        }

        (window.UIE && window.UIE.notify ? window.UIE.notify.info("تم تنفيذ الشحن بنجاح") : console.info("تم تنفيذ الشحن بنجاح"));

        /* ============================
           إطفاء وضع الشحن
        ============================= */
        FullView.state.shippingMode = false;

        /* ============================
           إعادة تحميل البيانات
        ============================= */
        await FullView.invalidate("so", orderId);
        await FullView.open("so", orderId);

    } catch (e) {
        console.error(e);
        (window.UIE && window.UIE.notify ? window.UIE.notify.info("حدث خطأ أثناء تنفيذ الشحن") : console.info("حدث خطأ أثناء تنفيذ الشحن"));
    }
}

/* ============================================================
   REVIEW TAB LOADER — SALES ORDERS (SO)
   مطابق 1:1 لفلسفة المشتريات
============================================================ */
function renderReview_so() {

    FullView._bindDOM();

    if (window.SOReviewRender) {
        window.SOReviewRender();
    } else if (window.renderReview) {
        // fallback — لو في نظام قديم
        window.renderReview();
    } else {
        FullView.content.innerHTML = `
            <div class="fv-error">ملف المراجعة غير محمّل</div>
        `;
    }
}

/* ============================================================
   RETURN TAB LOADER — SALES ORDERS (SO)
   مطابق 1:1 لفلسفة المشتريات
============================================================ */
function renderReturn_so() {

    FullView._bindDOM();

    if (window.SOReturnRender) {
        // النسخة الجديدة
        window.SOReturnRender();
    } else if (window.renderReturn) {
        // fallback — لو في نظام قديم
        window.renderReturn();
    } else {
        FullView.content.innerHTML = `
            <div class="fv-error">ملف المرتجع غير محمّل</div>
        `;
    }
}
/* ============================================================
   ACTION BUTTONS — SALES ORDERS (SO)
   النسخة النهائية — RBAC + WORKFLOW
============================================================ */
FullView.renderActions = function () {

    FullView._bindDOM();
    const actionsContainer = document.getElementById("fv-actions");
    if (!actionsContainer) return;

    if (FullView.state.type !== "so") {
        actionsContainer.innerHTML = "";
        return;
    }

    const root     = FullView.state.data || {};
    const order    = (root.details?.order) || root.order || {};

    // 👇 أهم سطرين — يجلب الـ workflow من أي مكان
    const workflow = (root.details?.workflow) || root.workflow || {};
    const wfPerms  = workflow.permissions || {};
    // 👆 أهم سطرين — يجلب الـ workflow من أي مكان

    const id       = order.id;
    const status   = (order.status || "").toLowerCase();

    let actionButtons = [];
    let reportButtons = [];

    /* ============================
       DRAFT
    ============================= */
    if (status === "draft") {
        if (wfPerms.can_submit) {
            actionButtons.push(
                `<button class="fv-btn green" onclick="FullView.submitSO(${id})">إرسال للاعتماد</button>`
            );
        }
    }

    /* ============================
       SUBMITTED
       (الاعتماد من تبويب المراجعة فقط)
    ============================= */
    else if (status === "submitted") {
        // intentionally empty
    }

    /* ============================
       APPROVED — قبل أي شحن
    ============================= */
    else if (status === "approved" && order.remaining_to_ship > 0) {

        if (wfPerms.can_ship) {
            actionButtons.push(
                `<button class="fv-btn blue" onclick="FullView.startShipping(${id})">شحن</button>`
            );
        }

        if (wfPerms.can_close) {
            actionButtons.push(
                `<button class="fv-btn orange" onclick="FullView.closeSO(${id})">إغلاق</button>`
            );
        }
    }

    /* ============================
       PARTIAL — شحن جزئي
    ============================= */
    else if (status === "partial") {

        if (wfPerms.can_ship) {
            actionButtons.push(
                `<button class="fv-btn blue" onclick="FullView.startShipping(${id})">استكمال الشحن</button>`
            );
        }

        if (wfPerms.can_return) {
            actionButtons.push(
                `<button class="fv-btn orange" onclick="FullView.startReturn(${id})">مرتجع</button>`
            );
        }

        if (wfPerms.can_close) {
            actionButtons.push(
                `<button class="fv-btn orange" onclick="FullView.closeSO(${id})">إغلاق</button>`
            );
        }
    }

    /* ============================
       SHIPPED — شحن كامل
    ============================= */
    else if (status === "shipped") {

        if (wfPerms.can_return) {
            actionButtons.push(
                `<button class="fv-btn orange" onclick="FullView.startReturn(${id})">مرتجع</button>`
            );
        }

        if (wfPerms.can_close) {
            actionButtons.push(
                `<button class="fv-btn orange" onclick="FullView.closeSO(${id})">إغلاق</button>`
            );
        }
    }

    /* ============================
       CLOSED
    ============================= */
    else if (status === "closed") {

        if (wfPerms.can_reopen) {
            actionButtons.push(
                `<button class="fv-btn blue" onclick="FullView.reopenSO(${id})">إعادة فتح</button>`
            );
        }
    }

    /* ============================
       REPORT BUTTONS
    ============================= */
    reportButtons.push(
        `<button class="fv-btn dark" onclick="FullView.exportSOPDF(${id})">PDF</button>`
    );
    reportButtons.push(
        `<button class="fv-btn dark" onclick="FullView.exportSOExcel(${id})">Excel</button>`
    );

    actionsContainer.innerHTML = `
        <div class="fv-actions">
            ${actionButtons.join("")}
            ${actionButtons.length ? `<span class="fv-sep"></span>` : ""}
            ${reportButtons.join("")}
        </div>
    `;
};


/* ============================================================
   WORKFLOW ACTIONS — SALES ORDERS (SO)
   مطابق 1:1 لفلسفة المشتريات
============================================================ */

/* ----------------------------
   APPROVE
---------------------------- */
FullView.approveSO = async function (id) {
    try {
        const res = await fetch(`/api/sales-orders/${id}/approve`, {
            method: "POST"
        });

        const text = await res.text();
        let data = {};

        try {
            data = JSON.parse(text);
        } catch {
            if (text.includes("كمية أكبر من المتاح")) {
                data = {
                    ok: false,
                    error: "لا يمكن اعتماد الطلب لأن الكمية المطلوبة غير متوفرة في المخزون."
                };
            } else {
                data = {
                    ok: false,
                    error: "تعذّر تنفيذ العملية بسبب خطأ داخلي."
                };
            }
        }

        if (!res.ok || !data.ok) {
            return (window.UIE && window.UIE.notify ? window.UIE.notify.info(data.error || "تعذر اعتماد أمر البيع") : console.info(data.error || "تعذر اعتماد أمر البيع"));
        }

        (window.UIE && window.UIE.notify ? window.UIE.notify.info("تم اعتماد أمر البيع") : console.info("تم اعتماد أمر البيع"));

        await FullView.invalidate("so", id);
        await FullView.open("so", id);

    } catch (e) {
        console.error(e);
        (window.UIE && window.UIE.notify ? window.UIE.notify.info("حدث خطأ أثناء الاعتماد") : console.info("حدث خطأ أثناء الاعتماد"));
    }
};

/* ----------------------------
   CANCEL
---------------------------- */
FullView.cancelSO = async function (id) {
    try {
        const res = await fetch(`/api/sales-orders/${id}/cancel`, {
            method: "POST"
        });

        const data = await res.json().catch(() => ({}));

        if (!res.ok || !data.ok) {
            return (window.UIE && window.UIE.notify ? window.UIE.notify.info(data.error || "تعذر إلغاء أمر البيع") : console.info(data.error || "تعذر إلغاء أمر البيع"));
        }

        (window.UIE && window.UIE.notify ? window.UIE.notify.info("تم إلغاء أمر البيع") : console.info("تم إلغاء أمر البيع"));

        await FullView.invalidate("so", id);
        await FullView.open("so", id);

    } catch (e) {
        console.error(e);
        (window.UIE && window.UIE.notify ? window.UIE.notify.info("حدث خطأ أثناء الإلغاء") : console.info("حدث خطأ أثناء الإلغاء"));
    }
};

/* ----------------------------
   START SHIPPING
   (يفتح تبويب الشحن + يشغّل الـ mode)
---------------------------- */
FullView.startShipping = async function (id) {
    FullView.state.shippingMode = true;
    FullView.state.activeTab = "shipping";

    await FullView.invalidate("so", id);
    await FullView.open("so", id);
};

/* ----------------------------
   START RETURN
   (يفتح تبويب المرتجع)
---------------------------- */
FullView.startReturn = async function (id) {
    FullView.state.activeTab = "return";

    await FullView.invalidate("so", id);
    await FullView.open("so", id);
};

/* ----------------------------
   CLOSE SO
---------------------------- */
FullView.closeSO = async function (id) {
    try {
        const res = await fetch(`/api/sales-orders/${id}/close`, {
            method: "POST"
        });

        const data = await res.json().catch(() => ({}));

        if (!res.ok || !data.ok) {
            return (window.UIE && window.UIE.notify ? window.UIE.notify.info(data.error || "تعذر إغلاق أمر البيع") : console.info(data.error || "تعذر إغلاق أمر البيع"));
        }

        (window.UIE && window.UIE.notify ? window.UIE.notify.info("تم إغلاق أمر البيع") : console.info("تم إغلاق أمر البيع"));

        await FullView.invalidate("so", id);
        await FullView.open("so", id);

    } catch (e) {
        console.error(e);
        (window.UIE && window.UIE.notify ? window.UIE.notify.info("حدث خطأ أثناء الإغلاق") : console.info("حدث خطأ أثناء الإغلاق"));
    }
};

/* ----------------------------
   REOPEN SO
---------------------------- */
FullView.reopenSO = async function (id) {
    try {
        const res = await fetch(`/api/sales-orders/${id}/reopen`, {
            method: "POST"
        });

        const data = await res.json().catch(() => ({}));

        if (!res.ok || !data.ok) {
            return (window.UIE && window.UIE.notify ? window.UIE.notify.info(data.error || "تعذر إعادة فتح أمر البيع") : console.info(data.error || "تعذر إعادة فتح أمر البيع"));
        }

        (window.UIE && window.UIE.notify ? window.UIE.notify.info("تمت إعادة فتح أمر البيع") : console.info("تمت إعادة فتح أمر البيع"));

        await FullView.invalidate("so", id);
        await FullView.open("so", id);

    } catch (e) {
        console.error(e);
        (window.UIE && window.UIE.notify ? window.UIE.notify.info("حدث خطأ أثناء إعادة الفتح") : console.info("حدث خطأ أثناء إعادة الفتح"));
    }
};

/* ============================================================
   EXPORTS — SALES ORDERS (SO)
============================================================ */
FullView.exportSOPDF = function (id) {
    window.open(`/sales-orders/${id}/export/pdf`, "_blank");
};

FullView.exportSOExcel = function (id) {
    window.open(`/sales-orders/static/sales_orders/export_single_so_excel.js?id=${id}`, "_blank");
};

/* ============================================================
   REGISTER FULLVIEW MODULE — SALES ORDERS (SO)
   مطابق 1:1 لفلسفة المشتريات
============================================================ */
FullView.register("so", {
    overview:   renderOverview_so,
    review:     renderReview_so,
    shipping:   renderShipping,
    return:     renderReturn_so,
    activity:   renderActivity_so,
    files:      renderFiles_so,
});