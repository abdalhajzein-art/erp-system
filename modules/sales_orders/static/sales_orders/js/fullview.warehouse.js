/* ============================================================
   FULLVIEW — WAREHOUSE MODULE (FINAL FIXED VERSION)
============================================================ */

/* ============================
   WAREHOUSE — OVERVIEW
============================ */
function renderOverview_warehouse() {

    FullView._bindDOM();
    const content = FullView.content;
    if (!content) return;

    const w = FullView.state.data;
    if (!w) {
        content.innerHTML = `<div class="fv-error">لا توجد بيانات للعرض</div>`;
        return;
    }

    const st = w.stats || {};

    const kv = (label, value) => `
        <div class="fv-kv">
            <div class="fv-kv-label">${label}</div>
            <div class="fv-kv-value">${value == null ? "-" : value}</div>
        </div>
    `;

    content.innerHTML = `
        <div class="fv-section">
            <h3>بيانات المستودع</h3>
            <div class="fv-grid">
                ${kv("الاسم", w.name)}
                ${kv("الموقع", w.location)}
                ${kv("الحالة", w.status || "فعال")}
            </div>
        </div>

        <div class="fv-section">
            <h3>إحصائيات المستودع</h3>
            <div class="fv-grid">
                ${kv("عدد الأصناف", st.items_count)}
                ${kv("إجمالي الكميات", st.total_items_qty)}
                ${kv("إجمالي المبيعات", st.total_amount)}
                ${kv("عدد أوامر البيع", st.total_orders)}
                ${kv("عدد العملاء", st.customers_count)}
            </div>
        </div>
    `;
}


/* ============================
   WAREHOUSE — RELATIONS
============================ */
function renderRelations_warehouse() {

    FullView._bindDOM();
    const content = FullView.content;
    if (!content) return;

    const w = FullView.state.data;
    const rel = w.relations || {};

    const topItems     = rel.top_items || [];
    const topCustomers = rel.top_customers || [];
    const lastOrders   = rel.last_orders || [];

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

            ${list("الأصناف الأعلى حركة", topItems, it =>
                `${it.name} — ${it.total_qty} كمية — ${it.so_count} أوامر`
            )}

            ${list("العملاء", topCustomers, c =>
                `${c.customer_name} — ${c.so_count} أوامر — ${c.total_amount}`
            )}

            ${list("آخر أوامر البيع", lastOrders, o =>
                `#${o.so_id} — ${o.order_date} — ${o.total_amount}`
            )}
        </div>
    `;
}