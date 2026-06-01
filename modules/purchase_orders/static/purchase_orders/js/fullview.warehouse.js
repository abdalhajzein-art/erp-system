/* ============================================================
   FULLVIEW — WAREHOUSE MODULE (ULTRA DARK EDITION)
   متوافق بالكامل مع:
   /api/purchase-orders/warehouse-full/<id>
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
    function renderOverview_warehouse() {

        FullView._bindDOM();
        const content = FullView.content;
        if (!content) return;

        const root = FullView.state.data || {};
        const ov   = root.overview || {};
        const st   = root.stats || {};
        const adv  = root.advanced || {};

        content.innerHTML = `
            <div class="fv-section fv-section-dark">
                <h3>بيانات المستودع</h3>
                <div class="fv-grid">
                    ${kv("الاسم", ov.name)}
                    ${kv("الموقع", ov.location)}
                    ${kv("عدد أوامر الشراء", ov.po_count)}
                    ${kv("إجمالي المشتريات", ov.total_purchases)}
                    ${kv("متوسط قيمة الطلب", ov.avg_order_value)}
                    ${kv("آخر طلب", ov.last_po_date)}
                </div>
            </div>

            <div class="fv-section fv-section-dark">
                <h3>إحصائيات عامة</h3>
                <div class="fv-grid">
                    ${kv("عدد الأصناف", st.items_count)}
                    ${kv("عدد الموردين", st.suppliers_count)}
                    ${kv("إجمالي الكمية", st.total_qty)}
                    ${kv("إجمالي المشتريات", st.total_purchases)}
                    ${kv("متوسط قيمة الطلب", st.avg_order_value)}
                    ${kv("آخر طلب", st.last_po_date)}
                </div>
            </div>

            <div class="fv-section fv-section-dark">
                <h3>أفضل صنف</h3>
                <div class="fv-grid">
                    ${kv("الصنف", st.top_item?.name)}
                    ${kv("إجمالي الكمية", st.top_item?.total_qty)}
                    ${kv("إجمالي القيمة", st.top_item?.total_amount)}
                    ${kv("آخر تاريخ", st.top_item?.last_date)}
                </div>
            </div>

            <div class="fv-section fv-section-dark">
                <h3>أفضل مورد</h3>
                <div class="fv-grid">
                    ${kv("المورد", st.top_supplier?.name)}
                    ${kv("عدد الطلبات", st.top_supplier?.po_count)}
                    ${kv("إجمالي القيمة", st.top_supplier?.total_amount)}
                    ${kv("آخر تاريخ", st.top_supplier?.last_date)}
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

    window.renderOverview_warehouse = renderOverview_warehouse;

    /* ============================================================
       2) RELATIONS — العلاقات
    ============================================================ */
    function renderRelations_warehouse() {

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
            `${o.po_number} — ${o.order_date} — ${o.grand_total} — ${o.status} — المورد: ${o.supplier}`
        );

        /* أفضل الأصناف */
        html += list("أفضل الأصناف", rel.top_items, it =>
            `${it.name} — كمية: ${it.total_qty} — قيمة: ${it.total_amount}`
        );

        /* أفضل الموردين */
        html += list("أفضل الموردين", rel.top_suppliers, s =>
            `${s.name} — عدد الطلبات: ${s.po_count} — إجمالي: ${s.total_amount}`
        );

        html += `</div>`;
        content.innerHTML = html;
    }

    window.renderRelations_warehouse = renderRelations_warehouse;

    /* ============================================================
       3) ANALYTICS — التحليلات
    ============================================================ */
    function renderAnalytics_warehouse() {

        FullView._bindDOM();
        const content = FullView.content;
        if (!content) return;

        const adv = FullView.state.data.advanced || {};
        const freq = adv.purchase_frequency || {};

        content.innerHTML = `
            <div class="fv-section fv-section-dark">
                <h3>تحليلات المستودع</h3>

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

    window.renderAnalytics_warehouse = renderAnalytics_warehouse;

    /* ============================================================
       4) TIMELINE — السجل الزمني
       (غير موجود في الـ JSON الحالي، لكن ندعمه لو backend أضافه)
    ============================================================ */
    function renderTimeline_warehouse() {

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

    window.renderTimeline_warehouse = renderTimeline_warehouse;

})();