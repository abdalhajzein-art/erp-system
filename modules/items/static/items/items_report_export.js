/* ============================================================
   ITEMS REPORT EXPORT — ENTERPRISE EDITION
   (API LAYER + CLEAN EXPORT ENGINE)
============================================================ */

/* ============================================================
   FETCH REPORT DATA (ENTERPRISE)
============================================================ */
async function fetchItemsReport(filters) {
    const res = await ItemsAPI.report(filters);

    if (!res || !res.ok) {
        throw new Error("فشل جلب بيانات التقرير");
    }

    return res.report || [];
}

/* ============================================================
   EXPORT EXCEL (ENTERPRISE)
============================================================ */
async function exportItemsExcel(filters) {
    await ReportEngine.ready();
    try {
        const report = await fetchItemsReport(filters);

        if (!report.length) {
            UIE.toast.warning("لا توجد بيانات لتصديرها");
            return;
        }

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

        UIE.toast.success("تم تصدير التقرير بنجاح");

    } catch (err) {
        UIE.toast.error("فشل تصدير التقرير: " + err.message);
    }
}