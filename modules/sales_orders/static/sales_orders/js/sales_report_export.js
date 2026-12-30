/* ============================================================
   SALES REPORT EXPORT — REPORT ENGINE (MASTERPIECE++)
============================================================ */

/* ============================
   Fetch Report Data
============================ */
async function fetchSalesReport(filters = {}) {

    const params = new URLSearchParams(filters).toString();
    const url = `/sales-orders/report-data?${params}`;

    const res = await fetch(url);
    const data = await res.json().catch(() => ({}));

    if (!data.ok) {
        throw new Error(data.error || "فشل جلب بيانات التقرير");
    }

    return data;
}

window.fetchSalesReport = fetchSalesReport;

/* ============================
   Export Excel
============================ */
async function exportSalesExcel(filters = {}) {
    await ReportEngine.ready();

    try {
        const { report, total } = await fetchSalesReport(filters);

        /* ============================
           1) Create Workbook + Sheet
        ============================ */
        const { workbook, sheet } = ReportEngine.createSheet("Sales Report");

        /* ============================
           2) Title
        ============================ */
        let row = ReportEngine.buildTitle(sheet, "تقرير المبيعات");

        /* ============================
           3) Summary
        ============================ */
        const summary = [
            ["عدد الطلبات:", report.length],
            ["إجمالي المبيعات:", total],
            ["تاريخ التقرير:", new Date().toLocaleString("ar-EG")],
        ];

        row = ReportEngine.buildSummary(sheet, row, summary);

        /* ============================
           4) Table Header
        ============================ */
        row = ReportEngine.buildTableHeader(sheet, row, [
            "رقم الطلب",
            "العميل",
            "المستودع",
            "الحالة",
            "الإجمالي",
            "التاريخ"
        ]);

        /* ============================
           5) Table Rows
        ============================ */
        const rows = report.map(r => [
            r.id,
            r.customer_name,
            r.warehouse_name,
            r.status_label || r.status,
            r.total_amount,
            r.order_date
        ]);

        row = ReportEngine.buildTableRows(sheet, row, rows);

        /* ============================
           6) AutoFit
        ============================ */
        ReportEngine.autoFit(sheet);

        /* ============================
           7) Footer
        ============================ */
        ReportEngine.buildFooter(sheet, row);

        /* ============================
           8) Save File
        ============================ */
        const buffer = await workbook.xlsx.writeBuffer();
        const blob = new Blob([buffer], {
            type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        });

        const link = document.createElement("a");
        link.href = URL.createObjectURL(blob);

        const date = new Date().toISOString().slice(0, 10);
        link.download = `SalesReport_${date}.xlsx`;

        link.click();

    } catch (err) {
        (window.UIE && window.UIE.notify ? window.UIE.notify.info("فشل تصدير Excel: " + err.message) : console.info("فشل تصدير Excel: " + err.message));
    }
}

window.exportSalesExcel = exportSalesExcel;