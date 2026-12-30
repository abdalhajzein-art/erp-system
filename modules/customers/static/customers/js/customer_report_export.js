/* ============================================================
   BUILD EXCEL WORKBOOK — CUSTOMER REPORT (FINAL CLEAN VERSION)
============================================================ */
async function buildCustomerExcel(customerId) {
    await ReportEngine.ready();
    const r = await fetchCustomerReport(customerId);

    const { workbook, sheet } = ReportEngine.createSheet("Customer Report");
    let row = 1;

    /* ------------------------------------------------------------
       1) العنوان الرئيسي
    ------------------------------------------------------------ */
    row = ReportEngine.buildTitle(
        sheet,
        `تقرير العميل — ${r.basic.name || "-"}`
    );

    /* ------------------------------------------------------------
       2) Basic Info
    ------------------------------------------------------------ */
    const basic = r.basic || {};

    const basicSummary = [
        ["الاسم:", basic.name || "-"],
        ["الهاتف:", basic.phone || "-"],
        ["البريد الإلكتروني:", basic.email || "-"],
        ["العنوان:", basic.address || "-"],
        ["الحالة:", basic.status || "-"],
        ["النوع:", basic.type || "-"],
        ["الوسوم:", (basic.tags || []).join(", ") || "-"],
        ["تاريخ الإنشاء:", basic.created_at || "-"],
        ["آخر تعديل:", basic.updated_at || "-"],
    ];

    row = ReportEngine.buildSectionHeader(sheet, row, "البيانات الأساسية");
    row = ReportEngine.buildSummary(sheet, row, basicSummary);

    /* ------------------------------------------------------------
       3) KPIs
    ------------------------------------------------------------ */
    const k = r.kpis || {};

    const kpiSummary = [
        ["إجمالي المبيعات:", k.total_sales ?? 0],
        ["عدد الطلبات:", k.orders_count ?? 0],
        ["متوسط قيمة الطلب:", k.avg_order ?? 0],
        ["آخر طلب:", k.last_order || "-"],
    ];

    row = ReportEngine.buildSectionHeader(sheet, row, "المؤشرات الرئيسية");
    row = ReportEngine.buildSummary(sheet, row, kpiSummary);

    /* ------------------------------------------------------------
       4) Dynamic Fields (UI Profile)
       🔥 FIX: استخدام buildSummary فقط (بدون MultiLine)
    ------------------------------------------------------------ */
    const dynamicGroups = r.dynamic || [];

    dynamicGroups.forEach(group => {
        row = ReportEngine.buildSectionHeader(sheet, row, group.group_label);

        const fieldsSummary = group.fields.map(f => [
            f.label,
            f.value || "-"
        ]);

        row = ReportEngine.buildSummary(sheet, row, fieldsSummary);
    });

    /* ------------------------------------------------------------
       5) Orders Table
    ------------------------------------------------------------ */
    row = ReportEngine.buildSectionHeader(sheet, row, "الطلبات");

    row = ReportEngine.buildTableHeader(sheet, row, [
        "رقم الطلب",
        "التاريخ",
        "الإجمالي",
        "الحالة"
    ]);

    const orderRows = (r.orders || []).map(o => [
        o.id,
        o.date,
        o.total,
        o.status
    ]);

    row = ReportEngine.buildTableRows(sheet, row, orderRows);

    /* ------------------------------------------------------------
       6) Timeline
    ------------------------------------------------------------ */
    row = ReportEngine.buildSectionHeader(sheet, row, "سجل التواصل");

    const timelineRows = (r.timeline || []).map(t => [
        t.created_at,
        t.title,
        t.text
    ]);

    row = ReportEngine.buildTableHeader(sheet, row, [
        "التاريخ",
        "العنوان",
        "النص"
    ]);

    row = ReportEngine.buildTableRows(sheet, row, timelineRows);

    /* ------------------------------------------------------------
       7) Files
    ------------------------------------------------------------ */
    row = ReportEngine.buildSectionHeader(sheet, row, "الملفات");

    const fileRows = (r.files || []).map(f => [
        f.name,
        f.size,
        f.created_at
    ]);

    row = ReportEngine.buildTableHeader(sheet, row, [
        "الاسم",
        "الحجم",
        "تاريخ الرفع"
    ]);

    row = ReportEngine.buildTableRows(sheet, row, fileRows);

    /* ------------------------------------------------------------
       8) Auto Fit + Footer
    ------------------------------------------------------------ */
    ReportEngine.autoFit(sheet);
    ReportEngine.buildFooter(sheet, row);

    return workbook;
}

/* ============================================================
   FETCH CUSTOMER REPORT — REQUIRED
============================================================ */
async function fetchCustomerReport(customerId) {
    const res = await fetch(`/customers/${customerId}/report-data`);
    const json = await res.json();

    // لأن الرد فيه report داخل report
    return json.report.report;
}

/* ============================================================
   EXPORT EXCEL — FINAL
============================================================ */
async function exportCustomerExcel(customerId) {
    try {
        const workbook = await buildCustomerExcel(customerId);
        const buffer = await workbook.xlsx.writeBuffer();

        const blob = new Blob([buffer], {
            type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        });

        const link = document.createElement("a");
        link.href = URL.createObjectURL(blob);
        link.download = `CustomerReport_${customerId}.xlsx`;
        link.click();

    } catch (e) {
        (window.UIE && window.UIE.notify ? window.UIE.notify.info("فشل تصدير Excel: " + e.message) : console.info("فشل تصدير Excel: " + e.message));
    }
}