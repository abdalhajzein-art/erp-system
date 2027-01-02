/* ============================================================
   ITEMS REPORT MODAL — ENTERPRISE EDITION
   (API LAYER + EVENTBUS + CLEAN UI)
============================================================ */

window.ItemsReportModal = {

    /* ============================================================
       OPEN MODAL
    ============================================================ */
    open() {
        UIEModal.open({
            title: "تقرير المنتجات",
            size: "lg",
            closeOnBg: true,
            body: this.renderContent(),
            actions: this.renderActions()
        });

        this.initEvents();
    },

    /* ============================================================
       RENDER CONTENT
    ============================================================ */
    renderContent() {
        return `
            <div class="report-modal">

                <div class="form-group">
                    <label>النوع</label>
                    <select id="rep-type">
                        <option value="">الكل</option>
                        <option value="product">منتج</option>
                        <option value="service">خدمة</option>
                        <option value="raw">مادة خام</option>
                        <option value="asset">أصل</option>
                        <option value="subscription">اشتراك</option>
                        <option value="package">حزمة</option>
                    </select>
                </div>

                <div class="form-group">
                    <label>السلوك</label>
                    <select id="rep-behavior">
                        <option value="">الكل</option>
                        <option value="expirable">له صلاحية</option>
                        <option value="batch">دفعات</option>
                        <option value="serial">تسلسلي</option>
                        <option value="composite">مركّب</option>
                        <option value="virtual">افتراضي</option>
                    </select>
                </div>

                <div class="form-group">
                    <label>الحالة</label>
                    <select id="rep-status">
                        <option value="">الكل</option>
                        <option value="active">نشط</option>
                        <option value="archived">مؤرشف</option>
                        <option value="deleted">محذوف</option>
                    </select>
                </div>

                <div id="report-results" class="report-results"></div>

            </div>
        `;
    },

    /* ============================================================
       ACTION BUTTONS
    ============================================================ */
    renderActions() {
        return `
            <button class="uie-btn light" onclick="UIEModal.close()">إغلاق</button>
            <button class="uie-btn secondary" onclick="ItemsReportModal.exportPDF()">PDF</button>
            <button class="uie-btn secondary" onclick="ItemsReportModal.exportExcel()">Excel</button>
            <button class="uie-btn primary" onclick="ItemsReportModal.show()">عرض</button>
        `;
    },

    initEvents() {
        // جاهز لإضافة فلاتر ديناميكية مستقبلًا
    },

    /* ============================================================
       COLLECT FILTERS
    ============================================================ */
    getFilters() {
        return {
            type: document.getElementById("rep-type").value,
            behavior: document.getElementById("rep-behavior").value,
            status: document.getElementById("rep-status").value
        };
    },

    /* ============================================================
       SHOW REPORT — ENTERPRISE
    ============================================================ */
    async show() {
        const filters = this.getFilters();
        const box = document.getElementById("report-results");

        box.innerHTML = `<div class="loading">جارٍ التحميل...</div>`;

        const res = await ItemsAPI.report(filters);

        if (!res || !res.ok) {
            box.innerHTML = `<div class="error">فشل تحميل التقرير</div>`;
            UIE.toast.error("تعذر تحميل التقرير");
            return;
        }

        if (!res.report.length) {
            box.innerHTML = `<div class="empty">لا توجد نتائج</div>`;
            return;
        }

        box.innerHTML = `
            <table class="uie-table">
                <thead>
                    <tr>
                        <th>الاسم</th>
                        <th>الكود</th>
                        <th>النوع</th>
                        <th>السلوك</th>
                        <th>الوحدة</th>
                        <th>سعر البيع</th>
                        <th>سعر التكلفة</th>
                        <th>الحالة</th>
                    </tr>
                </thead>
                <tbody>
                    ${res.report.map(i => `
                        <tr>
                            <td>${i.name}</td>
                            <td>${i.code}</td>
                            <td>${i.type}</td>
                            <td>${i.behavior}</td>
                            <td>${i.base_unit}</td>
                            <td>${i.base_price}</td>
                            <td>${i.cost_price}</td>
                            <td>${i.status}</td>
                        </tr>
                    `).join("")}
                </tbody>
            </table>
        `;
    },

    /* ============================================================
       EXPORT PDF
    ============================================================ */
    exportPDF() {
        const filters = this.getFilters();
        window.open(`/print/items-report?` + new URLSearchParams(filters), "_blank");
    },

    /* ============================================================
       EXPORT EXCEL
    ============================================================ */
    exportExcel() {
        const filters = this.getFilters();
        exportItemsExcel(filters);
    }
};