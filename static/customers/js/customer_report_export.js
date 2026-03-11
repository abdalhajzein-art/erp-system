/* ============================================================
   CUSTOMER REPORT EXPORT — MASTER VERSION
   يحتوي على:
   - PDF العمليات
   - PDF الشامل
   - Excel
============================================================ */

/* ============================================================
   FETCH REPORT DATA
============================================================ */
async function fetchCustomerReport(customerId) {
    const res = await fetch(`/customers/${customerId}/report-data`);
    const data = await res.json();
    if (!data.ok) throw new Error("فشل جلب بيانات التقرير");
    return data.report;
}

window.fetchCustomerReport = fetchCustomerReport;

/* ============================================================
   EXPORT PDF — العمليات فقط
============================================================ */
function exportCustomerPDF(customerId) {
    const url = `/customers/${customerId}/report/pdf`;
    window.open(url, "_blank");
}

window.exportCustomerPDF = exportCustomerPDF;

/* ============================================================
   EXPORT PDF — الشامل (Profile Report)
============================================================ */
function exportCustomerFullPDF(customerId) {
    const url = `/customers/${customerId}/report/full-pdf`;
    window.open(url, "_blank");
}

window.exportCustomerFullPDF = exportCustomerFullPDF;

/* ============================================================
   EXPORT EXCEL — باستخدام ReportEngine
============================================================ */
async function exportCustomerExcel(customerId) {
    try {
        const r = await fetchCustomerReport(customerId);

        const { workbook, sheet } = ReportEngine.createSheet("Customer Report");

        let row = ReportEngine.buildTitle(
            sheet,
            `تقرير العميل — ${r.customer_name || "-"}`
        );

        const summary = [
            ["اسم العميل:", r.customer_name || "-"],
            ["إجمالي المبيعات:", r.total_sales ?? 0],
            ["عدد الطلبات:", r.orders_count ?? 0],
            ["متوسط قيمة الطلب:", r.avg_order ?? 0],
            ["آخر طلب:", r.last_order || "-"],
            ["تاريخ التقرير:", new Date().toLocaleString("ar-EG")]
        ];

        row = ReportEngine.buildSummary(sheet, row, summary);

        row = ReportEngine.buildTableHeader(sheet, row, [
            "رقم الطلب",
            "التاريخ",
            "الإجمالي",
            "الحالة"
        ]);

        const rows = (r.orders || []).map(o => [
            o.id,
            o.date,
            o.total,
            o.status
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
        link.download = `AurumReport_${r.customer_name || "Customer"}.xlsx`;
        link.click();

    } catch (err) {
        alert("فشل تصدير Excel: " + err.message);
    }
}

window.exportCustomerExcel = exportCustomerExcel;