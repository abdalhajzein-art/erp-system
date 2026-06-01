/* ============================================================
   FULLVIEW — SUPPLIER MODULE (ULTRA DARK EDITION)
   متوافق بالكامل مع:
   /api/purchase-orders/supplier/<id>
============================================================ */

(function () {

    /* ============================================================
       UTIL — Key/Value Renderer
    ============================================================ */
    function kv(label, value) {
        return `
            <div class="fv-kv">
                <div class="fv-kv-label">${label}</div>
                <div class="fv-kv-value">${value == null || value === "" ? "-" : value}</div>
            </div>
        `;
    }

    /* ============================================================
       1) OVERVIEW — نظرة عامة
    ============================================================ */
    function renderOverview_supplier() {

        FullView._bindDOM();
        const content = FullView.content;
        if (!content) return;

        const root = FullView.state.data || {};
        const ov   = root.overview || {};
        const st   = root.stats || {};
        const adv  = root.advanced || {};

        content.innerHTML = `
            <div class="fv-section fv-section-dark">
                <h3>بيانات المورد</h3>
                <div class="fv-grid">
                    ${kv("الاسم", ov.name)}
                    ${kv("الشركة", ov.company)}
                    ${kv("الهاتف", ov.phone)}
                    ${kv("البريد الإلكتروني", ov.email)}
                    ${kv("العنوان", ov.address)}
                    ${kv("الرقم الضريبي", ov.tax_number)}
                    ${kv("عدد أوامر الشراء", ov.po_count)}
                    ${kv("إجمالي المشتريات", ov.total_purchases)}
                    ${kv("متوسط قيمة الطلب", ov.avg_order_value)}
                </div>
            </div>

            <div class="fv-section fv-section-dark">
                <h3>إحصائيات عامة</h3>
                <div class="fv-grid">
                    ${kv("إجمالي المشتريات", st.total_purchases)}
                    ${kv("عدد الطلبات", st.orders_count)}
                    ${kv("متوسط قيمة الطلب", st.avg_order_value)}
                    ${kv("آخر تاريخ طلب", st.last_order_date)}
                    ${kv("عدد الأصناف الفريدة", st.unique_items)}
                </div>
            </div>

            <div class="fv-section fv-section-dark">
                <h3>أفضل العناصر</h3>
                <div class="fv-grid">
                    ${kv("أفضل صنف", st.top_item?.name)}
                    ${kv("إجمالي الكمية", st.top_item?.total_qty)}
                    ${kv("إجمالي القيمة", st.top_item?.total_amount)}
                    ${kv("متوسط السعر", st.top_item?.avg_price)}
                </div>
            </div>

            <div class="fv-section fv-section-dark">
                <h3>أفضل مستودع</h3>
                <div class="fv-grid">
                    ${kv("المستودع", st.top_warehouse?.name)}
                    ${kv("عدد الطلبات", st.top_warehouse?.po_count)}
                    ${kv("إجمالي المشتريات", st.top_warehouse?.total_amount)}
                    ${kv("متوسط قيمة الطلب", st.top_warehouse?.avg_order_value)}
                </div>
            </div>

            <div class="fv-section fv-section-dark">
                <h3>تحليلات متقدمة</h3>
                <div class="fv-grid">
                    ${kv("متوسط آخر 3 طلبات", adv.avg_last_3_orders)}
                    ${kv("أعلى قيمة طلب", adv.max_order_value)}
                    ${kv("أقل قيمة طلب", adv.min_order_value)}
                    ${kv("عدد الطلبات آخر 30 يوم", adv.purchase_frequency?.last_30_days)}
                    ${kv("عدد الطلبات آخر 90 يوم", adv.purchase_frequency?.last_90_days)}
                    ${kv("عدد الطلبات آخر سنة", adv.purchase_frequency?.last_365_days)}
                </div>
            </div>
        `;
    }

    window.renderOverview_supplier = renderOverview_supplier;

    /* ============================================================
       2) RELATIONS — العلاقات
    ============================================================ */
    function renderRelations_supplier() {

        FullView._bindDOM();
        const content = FullView.content;
        if (!content) return;

        const rel = FullView.state.data.relations || {};

        const list = (title, arr, mapFn) => `
            <div class="fv-subsection fv-subsection-dark">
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

        let html = `<div class="fv-section fv-section-dark"><h3>العلاقات</h3>`;

        /* آخر أوامر الشراء */
        html += list("آخر أوامر الشراء", rel.last_orders, o =>
            `${o.po_number} — ${o.order_date} — ${o.grand_total} — ${o.status} — ${o.warehouse}`
        );

        /* أفضل الأصناف */
        html += list("أفضل الأصناف", rel.top_items, it =>
            `${it.name} — إجمالي: ${it.total_qty} — قيمة: ${it.total_amount} — متوسط: ${it.avg_price}`
        );

        /* المستودعات */
        html += list("المستودعات المرتبطة", rel.warehouses, w =>
            `${w.name} — إجمالي: ${w.total_amount} — عدد الطلبات: ${w.po_count} — متوسط: ${w.avg_order_value}`
        );

        html += `</div>`;
        content.innerHTML = html;
    }

    window.renderRelations_supplier = renderRelations_supplier;

    /* ============================================================
       3) ANALYTICS — التحليلات
    ============================================================ */
    function renderAnalytics_supplier() {

        FullView._bindDOM();
        const content = FullView.content;
        if (!content) return;

        const adv = FullView.state.data.advanced || {};

        const freq = adv.purchase_frequency || {};

        content.innerHTML = `
            <div class="fv-section fv-section-dark">
                <h3>تحليلات المورد</h3>

                <div class="fv-grid">
                    ${kv("متوسط آخر 3 طلبات", adv.avg_last_3_orders)}
                    ${kv("أعلى قيمة طلب", adv.max_order_value)}
                    ${kv("أقل قيمة طلب", adv.min_order_value)}
                    ${kv("عدد الطلبات آخر 30 يوم", freq.last_30_days)}
                    ${kv("عدد الطلبات آخر 90 يوم", freq.last_90_days)}
                    ${kv("عدد الطلبات آخر سنة", freq.last_365_days)}
                </div>
            </div>
        `;
    }

    window.renderAnalytics_supplier = renderAnalytics_supplier;

    /* ============================================================
       4) TIMELINE — السجل الزمني
    ============================================================ */
    function renderTimeline_supplier() {

        FullView._bindDOM();
        const content = FullView.content;
        if (!content) return;

        const timeline = FullView.state.data.timeline || [];

        if (!timeline.length) {
            content.innerHTML = `
                <div class="fv-section fv-section-dark">
                    <h3>السجل الزمني</h3>
                    <div class="fv-empty fv-empty-dark">لا يوجد نشاط مسجل</div>
                </div>
            `;
            return;
        }

        content.innerHTML = `
            <div class="fv-section fv-section-dark">
                <h3>السجل الزمني</h3>
                <ul class="fv-timeline">
                    ${timeline.map(t => `
                        <li class="fv-tl-item">
                            <div class="fv-tl-header">
                                <span class="fv-tl-action">${t.action}</span>
                                <span class="fv-tl-date">${t.created_at}</span>
                            </div>
                            <div class="fv-tl-meta">
                                ${t.user ? `<span class="fv-tl-user">بواسطة: ${t.user}</span>` : ""}
                            </div>
                            ${t.note ? `<div class="fv-tl-note">${t.note}</div>` : ""}
                        </li>
                    `).join("")}
                </ul>
            </div>
        `;
    }

    window.renderTimeline_supplier = renderTimeline_supplier;

})();