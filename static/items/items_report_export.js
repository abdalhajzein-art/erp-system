async function fetchItemsReport(filters) {
    const params = new URLSearchParams(filters).toString();
    const res = await fetch(`/items/report-data?${params}`);
    const data = await res.json();

    if (!data.ok) throw new Error("فشل جلب بيانات التقرير");
    return data.report;
}

async function exportItemsExcel(filters) {
    try {
        const report = await fetchItemsReport(filters);

        const { workbook, sheet } = ReportEngine.createSheet("Items Report");

        let row = ReportEngine.buildTitle(sheet, "تقرير المنتجات");

        row = ReportEngine.buildTableHeader(sheet, row, [
            "الاسم",
            "الكود",
            "النوع",
            "السلوك",
            "الوحدة",
            "سعر البيع",
            "سعر التكلفة",
            "الحالة"
        ]);

        const rows = report.map(r => [
            r.name,
            r.code,
            r.type,
            r.behavior,
            r.base_unit,
            r.base_price,
            r.cost_price,
            r.status
        ]);

        row = ReportEngine.buildTableRows(sheet, row, rows);

        ReportEngine.autoFit(sheet);
        ReportEngine.buildFooter(sheet, row);

        const buffer = await workbook.xlsx.writeBuffer();
        const blob = new Blob([buffer], {
            type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        });

        const link = document.createElement("a");
        link.href = URL.createObjectURL(blob);
        link.download = `ItemsReport_${new Date().toISOString().slice(0,10)}.xlsx`;
        link.click();

    } catch (err) {
        alert("فشل تصدير التقرير: " + err.message);
    }
}