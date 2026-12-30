/* ============================================================
   CUSTOMER REPORT EXPORT — PDF ENGINE
   هذا الملف مسؤول فقط عن:
   - بناء Excel عبر الملف الأساسي
   - إرسال Excel للسيرفر
   - فتح صفحة HTML للطباعة
============================================================ */

async function exportCustomerPDF(customerId) {
    try {
        // 1) بناء Excel عبر الملف الأساسي
        const workbook = await buildCustomerExcel(customerId);
        const buffer = await workbook.xlsx.writeBuffer();

        const excelBlob = new Blob([buffer], {
            type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        });

        // 2) إرسال Excel للسيرفر
        const form = new FormData();
        form.append("file", excelBlob, "report.xlsx");

        const res = await fetch(`/customers/api/${customerId}/report/pdf-excel`, {
            method: "POST",
            body: form
        });

        const html = await res.text();

        // 3) فتح نافذة جديدة وكتابة HTML
        const w = window.open("", "_blank");
        w.document.write(html);
        w.document.close();

    } catch (err) {
        console.error(err);
        (window.UIE && window.UIE.notify ? window.UIE.notify.info("فشل تصدير PDF") : console.info("فشل تصدير PDF"));
    }
}

window.exportCustomerPDF = exportCustomerPDF;