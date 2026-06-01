/* ============================================================
   FULLVIEW — CUSTOMER MODULE (NEW FULL API VERSION)
============================================================ */

/* ============================
   CUSTOMER — OVERVIEW
============================ */
function renderOverview_customer() {

    FullView._bindDOM();
    const content = FullView.content;
    if (!content) return;

    const d = FullView.state.data;
    if (!d) {
        content.innerHTML = `<div class="fv-error">لا توجد بيانات للعرض</div>`;
        return;
    }

    const st = d.stats || {};

    const kv = (label, value) => `
        <div class="fv-kv">
            <div class="fv-kv-label">${label}</div>
            <div class="fv-kv-value">${value == null ? "-" : value}</div>
        </div>
    `;

    content.innerHTML = `
        <div class="fv-section">
            <h3>بيانات العميل</h3>
            <div class="fv-grid">
                ${kv("الاسم", d.name)}
                ${kv("الشركة", d.company)}
                ${kv("الهاتف", d.phone)}
                ${kv("العنوان", d.address)}
            </div>
        </div>

        <div class="fv-section">
            <h3>إحصائيات العميل</h3>
            <div class="fv-grid">
                ${kv("عدد أوامر البيع", st.total_orders)}
                ${kv("إجمالي المبيعات", st.total_amount)}
                ${kv("آخر عملية بيع", d.orders?.[0]?.order_date || "-")}
            </div>
        </div>
    `;
}

/* ============================
   CUSTOMER — RELATIONS
============================ */
function renderRelations_customer() {

    FullView._bindDOM();
    const content = FullView.content;
    if (!content) return;

    const d = FullView.state.data;
    const rel = d.relations || {};

    const lastOrders = rel.last_orders || [];
    const items      = rel.items || [];
    const orders     = d.orders || [];   // ← أهم سطر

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

            ${list("أوامر البيع", orders, o =>
                `#${o.so_number} — ${o.order_date} — ${o.total_amount}`
            )}

            ${list("آخر أوامر البيع", lastOrders, o =>
                `#${o.so_id || o.id} — ${o.order_date} — ${o.total_amount}`
            )}

            ${list("الأصناف التي اشتراها العميل", items, it =>
                `${it.item_name || it.name} — ${it.total_qty} كمية — آخر سعر بيع: ${it.last_price || it.total_amount}`
            )}
        </div>
    `;
}