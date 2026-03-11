/* ============================================================
   SALES REPORT EXPORT — USING REPORT ENGINE (MASTERPIECE EDITION)
============================================================ */

async function fetchSalesReport(filters) {
    const params = new URLSearchParams(filters).toString();
    const res = await fetch(`/sales-orders/report-data?${params}`);
    const data = await res.json();

    if (!data.ok) throw new Error("فشل جلب بيانات التقرير");
    return data;
}

window.fetchSalesReport = fetchSalesReport;

async function exportSalesExcel(filters) {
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
            r.status,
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
        link.download = `SalesReport_${new Date().toISOString().slice(0,10)}.xlsx`;
        link.click();

    } catch (err) {
        alert("فشل تصدير Excel: " + err.message);
    }
}

window.exportSalesExcel = exportSalesExcel;