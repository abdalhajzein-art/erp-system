/* ============================================================
   INVENTORY REPORT EXPORT — PREMIUM EDITION
============================================================ */

async function fetchInventoryReport(filters) {
    const params = new URLSearchParams(filters).toString();
    const res = await fetch(`/inventory/report-data?${params}`);
    const data = await res.json();

    if (!data.ok) throw new Error("فشل جلب بيانات التقرير");
    return data;
}

window.fetchInventoryReport = fetchInventoryReport;

async function exportInventoryExcel(filters) {
    await ReportEngine.ready();
    try {
        const { report, total_value } = await fetchInventoryReport(filters);

        /* 1) Workbook */
        const { workbook, sheet } = ReportEngine.createSheet("Inventory Report");

        /* 2) Title */
        let row = ReportEngine.buildTitle(sheet, "تقرير المخزون");

        /* 3) Summary */
        const summary = [
            ["عدد الأصناف:", report.length],
            ["إجمالي قيمة المخزون:", total_value],
            ["تاريخ التقرير:", new Date().toLocaleString("ar-EG")],
        ];

        row = ReportEngine.buildSummary(sheet, row, summary);

        /* 4) Header */
        row = ReportEngine.buildTableHeader(sheet, row, [
            "الصنف",
            "المستودع",
            "الكمية",
            "قيمة المخزون",
            "آخر حركة",
            "نوع الحركة"
        ]);

        /* 5) Rows */
        const rows = report.map(r => [
            r.item_name,
            r.warehouse_name,
            r.quantity,
            r.stock_value,
            r.last_movement_date,
            r.last_movement_type || "—"
        ]);

        row = ReportEngine.buildTableRows(sheet, row, rows);

        /* 6) AutoFit */
        ReportEngine.autoFit(sheet);

        /* 7) Footer */
        ReportEngine.buildFooter(sheet, row);

        /* 8) Save */
        const buffer = await workbook.xlsx.writeBuffer();
        const blob = new Blob([buffer], {
            type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        });

        const link = document.createElement("a");
        link.href = URL.createObjectURL(blob);
        link.download = `InventoryReport_${new Date().toISOString().slice(0,10)}.xlsx`;
        link.click();

    } catch (err) {
        (window.UIE && window.UIE.notify ? window.UIE.notify.info("فشل تصدير Excel: " + err.message) : console.info("فشل تصدير Excel: " + err.message));
    }
}

window.exportInventoryExcel = exportInventoryExcel;