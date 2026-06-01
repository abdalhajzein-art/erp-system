/* ============================================================
   FULLVIEW — ITEM (SALES VERSION)
============================================================ */

FullView.register("item", {
    overview: renderOverview_item,
    relations: renderRelations_item,
    prices: renderPrices_item,
    advanced: renderAdvanced_item,
});

/* ============================
   ITEM — OVERVIEW
============================ */
function renderOverview_item() {

    FullView._bindDOM();
    const content = FullView.content;
    if (!content) return;

    const it = FullView.state.data;
    if (!it) {
        content.innerHTML = `<div class="fv-error">لا توجد بيانات للعرض</div>`;
        return;
    }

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
                ${kv("السعر الأساسي", it.base_price)}
                ${kv("سعر الكلفة", it.cost_price)}
                ${kv("النوع", it.type)}
                ${kv("السلوك", it.behavior)}
                ${kv("الحالة", it.status)}
            </div>
        </div>

        <div class="fv-section">
            <h3>إحصائيات المبيعات</h3>
            <div class="fv-grid">
                ${kv("عدد أوامر البيع", it.stats?.sales_count)}
                ${kv("إجمالي الكمية المباعة", it.stats?.total_quantity)}
                ${kv("إجمالي قيمة المبيعات", it.stats?.total_amount)}
                ${kv("متوسط سعر البيع", it.stats?.avg_price)}
                ${kv("أعلى سعر بيع", it.stats?.max_price)}
                ${kv("أقل سعر بيع", it.stats?.min_price)}
                ${kv("عدد العملاء", it.stats?.customers_count)}
                ${kv("عدد المستودعات", it.stats?.warehouses_count)}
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

    const rel = FullView.state.data.relations || {};

    const lastOrders  = rel.last_orders || [];
    const customers   = rel.customers || [];
    const warehouses  = rel.warehouses || [];

    const list = (title, arr, mapFn) => `
        <div class="fv-subsection">
            <h4>${title}</h4>
            <ul class="fv-list">
                ${
                    arr.length
                        ? arr.map(mapFn).map(v => `<li>${v}</li>`).join("")
                        : "<li>لا يوجد بيانات</li>"
                }
            </ul>
        </div>
    `;

    content.innerHTML = `
        <div class="fv-section">
            <h3>العلاقات</h3>

            ${list("آخر أوامر البيع", lastOrders, o =>
                `#${o.so_id} — ${o.order_date} — ${o.unit_price} — ${o.customer_name}`
            )}

            ${list("العملاء", customers, c =>
                `${c.customer_name} — ${c.orders_count} أوامر — آخر سعر: ${c.last_unit_price}`
            )}

            ${list("المستودعات", warehouses, w =>
                `${w.warehouse_name} — ${w.total_quantity} كمية — ${w.total_amount} قيمة`
            )}
        </div>
    `;
}

/* ============================
   ITEM — PRICES HISTORY
============================ */
function renderPrices_item() {

    FullView._bindDOM();
    const content = FullView.content;
    if (!content) return;

    const prices = FullView.state.data.prices || [];

    content.innerHTML = `
        <div class="fv-section">
            <h3>تاريخ الأسعار</h3>
            <ul class="fv-list">
                ${
                    prices.length
                        ? prices.map(p =>
                            `<li>#${p.so_id} — ${p.order_date} — ${p.unit_price} — ${p.total_price}</li>`
                          ).join("")
                        : "<li>لا يوجد بيانات</li>"
                }
            </ul>
        </div>
    `;
}

/* ============================
   ITEM — ADVANCED
============================ */
function renderAdvanced_item() {

    FullView._bindDOM();
    const content = FullView.content;
    if (!content) return;

    const adv = FullView.state.data.advanced || {};

    const kv = (label, value) => `
        <div class="fv-kv">
            <div class="fv-kv-label">${label}</div>
            <div class="fv-kv-value">${value ?? "-"}</div>
        </div>
    `;

    content.innerHTML = `
        <div class="fv-section">
            <h3>تحليلات متقدمة</h3>
            <div class="fv-grid">
                ${kv("متوسط قيمة أمر البيع", adv.avg_so_value)}
                ${kv("عدد أوامر البيع", adv.total_orders)}
            </div>
        </div>
    `;
}
function renderPrices() {
    renderPrices_item();
}