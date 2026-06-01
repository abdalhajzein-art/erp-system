/* ============================================================
   FULLVIEW — ITEM MODULE (FINAL SYNC WITH BACKEND)
   Read‑Only داخل قسم المشتريات
============================================================ */

/* ============================
   ITEM — OVERVIEW
============================ */
function renderOverview_item() {

    FullView._bindDOM();
    const content = FullView.content;
    if (!content) return;

    const d  = FullView.state.data || {};
    const it = d.overview || {};
    const st = d.stats || {};
    const adv = d.advanced || {};

    const kv = (label, value) => `
        <div class="fv-kv">
            <div class="fv-kv-label">${label}</div>
            <div class="fv-kv-value">${value ?? "-"}</div>
        </div>
    `;

    content.innerHTML = `
        <div class="fv-section">
            <h3>بيانات الصنف</h3>
            <div class="fv-grid">
                ${kv("الاسم", it.name)}
                ${kv("الكود", it.code)}
                ${kv("النوع", it.type)}
                ${kv("السلوك", it.behavior)}
                ${kv("السعر الأساسي", it.base_price)}
                ${kv("سعر الكلفة", it.cost_price)}
            </div>
        </div>

        <div class="fv-section">
            <h3>أسعار وكلف</h3>
            <div class="fv-grid">
                ${kv("متوسط سعر الشراء", it.avg_price)}
                ${kv("أعلى سعر شراء", it.max_price)}
                ${kv("أقل سعر شراء", it.min_price)}
            </div>
        </div>

        <div class="fv-section">
            <h3>إحصائيات عامة</h3>
            <div class="fv-grid">
                ${kv("عدد مرات الشراء", it.purchase_count)}
                ${kv("إجمالي الكمية", it.total_quantity)}
                ${kv("إجمالي القيمة", it.total_amount)}
                ${kv("عدد الموردين", it.suppliers_count)}
                ${kv("عدد المستودعات", it.warehouses_count)}
            </div>
        </div>

        <div class="fv-section">
            <h3>تحليلات متقدمة</h3>
            <div class="fv-grid">
                ${kv("متوسط قيمة أوامر الشراء", adv.avg_po_value)}
                ${kv("عدد أوامر الشراء", adv.total_orders)}
            </div>
        </div>
    `;
}

/* ============================
   ITEM — RELATIONS
============================ */
function renderRelations_item() {

    FullView._bindDOM();
    const content = FullView.content;
    if (!content) return;

    const d = FullView.state.data || {};

    const lastOrders = d.relations?.last_orders || [];
    const suppliers  = d.relations?.suppliers || [];
    const warehouses = d.relations?.warehouses || [];
    const prices     = d.prices || [];

    const list = (title, arr, mapFn) => `
        <div class="fv-subsection">
            <h4>${title}</h4>
            <ul class="fv-list">
                ${
                    arr && arr.length
                        ? arr.map(mapFn).map(v => `<li>${v}</li>`).join("")
                        : "<li>لا يوجد بيانات</li>"
                }
            </ul>
        </div>
    `;

    content.innerHTML = `
        <div class="fv-section">
            <h3>العلاقات</h3>

            ${list("آخر أوامر الشراء", lastOrders, o =>
                `${o.po_number} — ${o.order_date} — ${o.unit_price}`
            )}

            ${list("الموردين", suppliers, s =>
                `${s.supplier_name} — ${s.orders_count} أوامر — آخر سعر: ${s.last_unit_price}`
            )}

            ${list("المستودعات", warehouses, w =>
                `${w.warehouse_name} — ${w.total_quantity} كمية — ${w.total_amount} قيمة`
            )}

            ${list("تاريخ الأسعار", prices, p =>
                `${p.order_date} — ${p.unit_price} — الكمية: ${p.quantity}`
            )}
        </div>
    `;
}

/* ============================
   ITEM — ANALYTICS
============================ */
function renderAnalytics_item() {

    FullView._bindDOM();
    const content = FullView.content;
    if (!content) return;

    const an = FullView.state.data.analytics || {};

    if (!an || Object.keys(an).length === 0) {
        content.innerHTML = `
            <div class="fv-section">
                <h3>تحليلات الصنف</h3>
                <div class="fv-empty">لا توجد بيانات تحليلية متاحة لهذا الصنف</div>
            </div>
        `;
        return;
    }

    const chart = (title, arr, mapFn) => `
        <div class="fv-subsection">
            <h4>${title}</h4>
            ${
                arr && arr.length
                    ? `
                        <table class="fv-table fv-analytics-table">
                            <thead>
                                <tr>
                                    <th>الفترة</th>
                                    <th>القيمة</th>
                                </tr>
                            </thead>
                            <tbody>
                                ${arr.map(mapFn).join("")}
                            </tbody>
                        </table>
                    `
                    : `<div class="fv-empty">لا يوجد بيانات</div>`
            }
        </div>
    `;

    content.innerHTML = `
        <div class="fv-section">
            <h3>تحليلات الصنف</h3>

            ${chart("اتجاه الأسعار", an.price_trend, p =>
                `<tr><td>${p.period}</td><td>${p.avg_price}</td></tr>`
            )}

            ${chart("اتجاه زمن التوريد", an.lead_time_trend, p =>
                `<tr><td>${p.period}</td><td>${p.lead_time}</td></tr>`
            )}

            ${chart("اتجاه التأخير", an.delay_trend, p =>
                `<tr><td>${p.period}</td><td>${p.delay}</td></tr>`
            )}

            ${chart("اتجاه الفروقات", an.variance_trend, p =>
                `<tr><td>${p.period}</td><td>${p.variance}</td></tr>`
            )}

            ${chart("تكرار الشراء", an.purchase_frequency_trend, p =>
                `<tr><td>${p.period}</td><td>${p.frequency}</td></tr>`
            )}

            <div class="fv-subsection">
                <h4>مؤشر أداء الصنف</h4>
                <div class="fv-kv">
                    <div class="fv-kv-label">القيمة</div>
                    <div class="fv-kv-value">${an.item_performance_index ?? "-"}</div>
                </div>
            </div>
        </div>
    `;
}

/* ============================
   ITEM — FILES (غير موجود بالباك)
============================ */
function renderFiles_item() {

    FullView._bindDOM();
    const content = FullView.content;
    if (!content) return;

    content.innerHTML = `
        <div class="fv-section">
            <h3>ملفات الصنف</h3>
            <div class="fv-empty">لا توجد ملفات مرفقة لهذا الصنف</div>
        </div>
    `;
}

/* ============================
   ITEM — TIMELINE (غير موجود بالباك)
============================ */
function renderTimeline_item() {

    FullView._bindDOM();
    const content = FullView.content;
    if (!content) return;

    content.innerHTML = `
        <div class="fv-section">
            <h3>السجل الزمني للصنف</h3>
            <div class="fv-empty">لا يوجد سجل زمني لهذا الصنف</div>
        </div>
    `;
}

/* ============================
   END OF ITEM MODULE FILE
============================ */