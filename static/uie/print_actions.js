/* ============================================================
   DNA ERP — أزرار الطباعة والتصدير في صفحات التقارير (المرحلة 6)
   ------------------------------------------------------------
   زر داخل نموذج الفلاتر يحمل:
     data-print-url="/print/accounting/trial-balance"   → يفتح نسخة الطباعة بفلاتر النموذج
     data-export-url="/accounting/trial-balance/export/excel" → ينزّل الملف بفلاتر النموذج
   ============================================================ */
(function () {
    "use strict";

    function formParams(element) {
        var form = element.closest("form");
        if (!form) return new URLSearchParams();
        var params = new URLSearchParams();
        Array.prototype.forEach.call(form.querySelectorAll("input, select"), function (field) {
            if (!field.name || field.disabled) return;
            params.append(field.name, field.value || "");
        });
        return params;
    }

    function withParams(url, params) {
        var query = params.toString();
        if (!query) return url;
        return url + (url.indexOf("?") === -1 ? "?" : "&") + query;
    }

    document.addEventListener("click", function (event) {
        var target = event.target.closest("[data-print-url], [data-export-url]");
        if (!target) return;
        event.preventDefault();

        var params = formParams(target);
        var printUrl = target.getAttribute("data-print-url");
        var exportUrl = target.getAttribute("data-export-url");

        if (printUrl) {
            window.open(withParams(printUrl, params), "_blank", "noopener");
        } else if (exportUrl) {
            window.location.href = withParams(exportUrl, params);
        }
    });
})();
