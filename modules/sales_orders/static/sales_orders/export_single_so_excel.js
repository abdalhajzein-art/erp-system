/* ============================================================
   EXPORT SINGLE SALES ORDER — USING REPORT ENGINE
============================================================ */

async function fetchSingleSO(id) {
    const res = await fetch(`/sales-orders/api/details/${id}`);
    const data = await res.json();

    if (!data.ok) throw new Error("فشل جلب بيانات أمر البيع");
    return data;
}

window.fetchSingleSO = fetchSingleSO;

/* ============================================================
   EXCEL EXPORT
============================================================ */
async function exportSingleSalesOrderExcel(id) {
    await ReportEngine.ready();
    try {
        const { order, items } = await fetchSingleSO(id);

        const { workbook, sheet } = ReportEngine.createSheet("Sales Order");

        let row = ReportEngine.buildTitle(sheet, `أمر بيع رقم ${order.id}`);

        const summary = [
            ["الحالة", order.status],
            ["تاريخ الطلب", order.order_date || "-"],
            ["الإجمالي", order.total_amount],
            ["العميل", order.customer?.name || "-"],
            ["المستودع", order.warehouse?.name || "-"],
        ];

        row = ReportEngine.buildSummary(sheet, row, summary);

        row = ReportEngine.buildTableHeader(sheet, row, [
            "الصنف",
            "الكمية",
            "السعر",
            "الإجمالي"
        ]);

        const rows = items.map(i => [
            i.name,
            i.quantity,
            i.unit_price,
            i.total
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
        link.download = `SalesOrder_${order.id}.xlsx`;
        link.click();

    } catch (err) {
        (window.UIE && window.UIE.notify ? window.UIE.notify.info("فشل تصدير Excel: " + err.message) : console.info("فشل تصدير Excel: " + err.message));
    }
}

window.exportSingleSalesOrderExcel = exportSingleSalesOrderExcel;


/* ============================================================
   PDF EXPORT
============================================================ */
function exportSingleSalesOrderPDF(id) {
    if (!id) {
        (window.UIE && window.UIE.notify ? window.UIE.notify.info("لا يوجد رقم أمر بيع") : console.info("لا يوجد رقم أمر بيع"));
        return;
    }

    // فتح API PDF الصحيح
    window.open(`/sales-orders/api/pdf/${id}`, "_blank");
}

window.exportSingleSalesOrderPDF = exportSingleSalesOrderPDF;