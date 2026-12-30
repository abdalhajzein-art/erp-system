// ============================================================
//   جلب بيانات تقرير المصاريف
// ============================================================

async function fetchExpensesReport(filters) {
    const params = new URLSearchParams(filters).toString();

    const res = await fetch(`/expenses/report-data?${params}`);
    const data = await res.json();

    if (!data.ok) {
        throw new Error("فشل في جلب بيانات التقرير");
    }

    return data;
}


// ============================================================
//   ⭐ تصدير تقرير المصاريف PDF
// ============================================================

function exportExpensesPDF(filters) {
    const params = new URLSearchParams(filters).toString();
    window.open(`/expenses/report/pdf?${params}`, "_blank");
}


// ============================================================
//   ⭐ تصدير تقرير المصاريف إلى Excel عبر ReportEngine
// ============================================================

async function exportExpensesExcel(filters) {
    await ReportEngine.ready();
    try {
        const data = await fetchExpensesReport(filters);
        const report = data.report;

        // إنشاء ملف Excel عبر ReportEngine
        const { workbook, sheet } = ReportEngine.createSheet("Expenses Report");

        let row = ReportEngine.buildTitle(sheet, "تقرير المصاريف");

        row = ReportEngine.buildTableHeader(sheet, row, [
            "ID",
            "التاريخ",
            "التصنيف",
            "المورد",
            "المبلغ",
            "ملاحظات"
        ]);

        const rows = report.map(e => [
            e.id,
            e.date,
            e.category,
            e.supplier,
            e.amount,
            e.notes
        ]);

        row = ReportEngine.buildTableRows(sheet, row, rows);

        // صف الإجمالي
        row += 2;
        sheet[`A${row}`] = "إجمالي المصاريف:";
        sheet[`B${row}`] = data.total;

        ReportEngine.autoFit(sheet);
        ReportEngine.buildFooter(sheet, row);

        // إنشاء ملف Excel وتنزيله
        const buffer = await workbook.xlsx.writeBuffer();
        const blob = new Blob([buffer], {
            type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        });

        const link = document.createElement("a");
        link.href = URL.createObjectURL(blob);
        link.download = `ExpensesReport_${new Date().toISOString().slice(0,10)}.xlsx`;
        link.click();

    } catch (err) {
        (window.UIE && window.UIE.notify ? window.UIE.notify.info("حدث خطأ أثناء تصدير التقرير: " + err.message) : console.info("حدث خطأ أثناء تصدير التقرير: " + err.message));
    }
}