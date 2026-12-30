/* ============================================================
   PURCHASES REPORT EXPORT — USING REPORT ENGINE (Unified)
============================================================ */

async function fetchPurchasesReport(filters) {
    const params = new URLSearchParams(filters).toString();
    const res = await fetch(`/purchase-orders/report-data?${params}`);
    const data = await res.json();

    if (!data.ok) throw new Error("فشل جلب بيانات التقرير");
    return data;
}

window.fetchPurchasesReport = fetchPurchasesReport;

async function exportPurchasesExcel(filters) {
    await ReportEngine.ready();
    try {
        const { report, total } = await fetchPurchasesReport(filters);

        /* 1) Create Workbook */
        const { workbook, sheet } = ReportEngine.createSheet("Purchases Report");

        /* 2) Title */
        let row = ReportEngine.buildTitle(sheet, "تقرير المشتريات");

        /* 3) Summary */
        const summary = [
            ["عدد الطلبات", report.length],
            ["إجمالي المشتريات", total],
            ["تاريخ التقرير", new Date().toLocaleString("ar-EG")],
        ];

        row = ReportEngine.buildSummary(sheet, row, summary);

        /* 4) Table Header */
        row = ReportEngine.buildTableHeader(sheet, row, [
            "رقم الطلب",
            "المورد",
            "المستودع",
            "الحالة",
            "الإجمالي",
            "التاريخ"
        ]);

        /* 5) Table Rows */
        const rows = report.map(r => [
            r.id,
            r.supplier_name,
            r.warehouse_name,
            r.status,
            r.total_amount,
            r.order_date
        ]);

        row = ReportEngine.buildTableRows(sheet, row, rows);

        /* 6) AutoFit */
        ReportEngine.autoFit(sheet);

        /* 7) Footer */
        ReportEngine.buildFooter(sheet, row);

        /* 8) Save File */
        const buffer = await workbook.xlsx.writeBuffer();
        const blob = new Blob([buffer], {
            type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        });

        const link = document.createElement("a");
        link.href = URL.createObjectURL(blob);
        link.download = `PurchasesReport_${new Date().toISOString().slice(0,10)}.xlsx`;
        link.click();

    } catch (err) {
        (window.UIE && window.UIE.notify ? window.UIE.notify.info("فشل تصدير Excel: " + err.message) : console.info("فشل تصدير Excel: " + err.message));
    }
}

window.exportPurchasesExcel = exportPurchasesExcel;