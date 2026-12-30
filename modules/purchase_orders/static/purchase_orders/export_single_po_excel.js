/* ============================================================
   EXPORT SINGLE PURCHASE ORDER — USING REPORT ENGINE
============================================================ */

async function fetchSinglePO(id) {
    const res = await fetch(`/purchase-orders/api/details/${id}`);
    const data = await res.json();

    if (!data.ok) throw new Error("فشل جلب بيانات أمر الشراء");
    return data;
}

window.fetchSinglePO = fetchSinglePO;

/* ============================================================
   EXCEL EXPORT
============================================================ */
async function exportSinglePurchaseOrderExcel(id) {
    await ReportEngine.ready();
    try {
        const { order, items } = await fetchSinglePO(id);

        const { workbook, sheet } = ReportEngine.createSheet("Purchase Order");

        let row = ReportEngine.buildTitle(sheet, `أمر شراء رقم ${order.id}`);

        const summary = [
            ["الحالة", order.status],
            ["تاريخ الطلب", order.order_date || "-"],
            ["الإجمالي", order.total_amount],
            ["المورد", order.supplier?.name || "-"],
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
        link.download = `PurchaseOrder_${order.id}.xlsx`;
        link.click();

    } catch (err) {
        (window.UIE && window.UIE.notify ? window.UIE.notify.info("فشل تصدير Excel: " + err.message) : console.info("فشل تصدير Excel: " + err.message));
    }
}

window.exportSinglePurchaseOrderExcel = exportSinglePurchaseOrderExcel;


/* ============================================================
   PDF EXPORT  ⭐⭐ (الدالة الناقصة)
============================================================ */
function exportSinglePurchaseOrderPDF(id) {
    if (!id) {
        (window.UIE && window.UIE.notify ? window.UIE.notify.info("لا يوجد رقم أمر شراء") : console.info("لا يوجد رقم أمر شراء"));
        return;
    }

    // ببساطة نفتح API PDF
    window.open(`/purchase-orders/api/pdf/${id}`, "_blank");
}

window.exportSinglePurchaseOrderPDF = exportSinglePurchaseOrderPDF;