async function fetchSuppliersReport(filters) {
    const params = new URLSearchParams(filters).toString();
    const res = await fetch(`/suppliers/report-data?${params}`);
    const data = await res.json();

    if (!data.ok) throw new Error("فشل جلب بيانات التقرير");
    return data.report;
}

async function exportSuppliersExcel(filters) {
    await ReportEngine.ready();
    try {
        const report = await fetchSuppliersReport(filters);

        const { workbook, sheet } = ReportEngine.createSheet("Suppliers Report");

        let row = ReportEngine.buildTitle(sheet, "تقرير الموردين");

        row = ReportEngine.buildTableHeader(sheet, row, [
            "#",
            "اسم المورد",
            "الشركة",
            "الهاتف",
            "الإيميل",
            "العنوان",
            "الرقم الضريبي"
        ]);

        const rows = report.map(s => [
            s.id,
            s.name,
            s.company_name,
            s.phone,
            s.email,
            s.address,
            s.registration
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
        link.download = `SuppliersReport_${new Date().toISOString().slice(0,10)}.xlsx`;
        link.click();

    } catch (err) {
        (window.UIE && window.UIE.notify ? window.UIE.notify.info("فشل تصدير التقرير: " + err.message) : console.info("فشل تصدير التقرير: " + err.message));
    }
}