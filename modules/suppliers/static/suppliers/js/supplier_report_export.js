/* ============================================================
   FETCH SUPPLIER REPORT
============================================================ */
async function fetchSupplierReport(supplierId) {
    const res = await fetch(`/suppliers/api/${supplierId}/report-data`);
    const json = await res.json();
    return json.report;
}

/* ============================================================
   BUILD EXCEL WORKBOOK — FIXED VERSION (USES API LABELS)
============================================================ */
async function buildSupplierExcel(supplierId) {
    await ReportEngine.ready();

    // 🔥 ضروري جداً — بدون هذا السطر الموردين رح يضلوا يشتغلوا كعملاء
    ReportEngine.mode = "supplier";

    const r = await fetchSupplierReport(supplierId);

    const { workbook, sheet } = ReportEngine.createSheet("Supplier Report");
    let row = 1;

    /* -----------------------------
       TITLE
    ----------------------------- */
    row = ReportEngine.buildTitle(
        sheet,
        `تقرير المورد — ${r.basic.name || "-"}`
    );

    /* -----------------------------
       BASIC INFO
    ----------------------------- */
    const b = r.basic || {};

    const basicSummary = [
        ["الاسم:", b.name || "-"],
        ["الهاتف:", b.phone || "-"],
        ["البريد الإلكتروني:", b.email || "-"],
        ["العنوان:", b.address || "-"],
        ["الحالة:", b.status || "-"],
        ["النوع:", b.type || "-"],
        ["تاريخ الإنشاء:", b.created_at || "-"],
        ["آخر تعديل:", b.updated_at || "-"],
    ];

    row = ReportEngine.buildSectionHeader(sheet, row, "البيانات الأساسية");
    row = ReportEngine.buildSummary(sheet, row, basicSummary);

    /* -----------------------------
       KPIs
    ----------------------------- */
    const k = r.kpis || {};

    const kpiSummary = [
        ["إجمالي المشتريات:", k.total_purchases ?? 0],
        ["عدد الفواتير:", k.purchase_count ?? 0],
        ["متوسط قيمة الفاتورة:", k.avg_order_value ?? 0],
        ["آخر عملية:", k.last_purchase || "-"],
    ];

    row = ReportEngine.buildSectionHeader(sheet, row, "المؤشرات الرئيسية");
    row = ReportEngine.buildSummary(sheet, row, kpiSummary);

    /* -----------------------------
       DYNAMIC FIELDS (WITH TRUE LABELS)
    ----------------------------- */
    const dyn = r.dynamic || [];

    if (dyn.length) {
        row = ReportEngine.buildSectionHeader(sheet, row, "البيانات الإضافية");

        const entries = dyn.map(field => {
            const keyLabel = field.label || field.key;
            const value = field.value;

            let finalValue = value;

            // إذا القيمة عبارة عن جدول (list of objects)
            if (Array.isArray(value) && value.length && typeof value[0] === "object") {
                const rowStrings = value.map(rowObj => {
                    return Object.entries(rowObj).map(([k, v]) => {
                        // استخدم الترجمة القادمة من Python
                        return `• ${k}: ${v}`;
                    }).join("\r\n");
                });

                finalValue = rowStrings.join("\r\n\r\n");
            }
            else if (Array.isArray(value)) {
                finalValue = value.join(", ");
            }
            else {
                finalValue = value || "-";
            }

            return [keyLabel, finalValue];
        });

        for (let i = 0; i < entries.length; i += 2) {
            const left = entries[i];
            const right = entries[i + 1] || null;

            row = ReportEngine.buildMultiLineSummaryRow(sheet, row, left, right);
        }
    }

    /* -----------------------------
       ORDERS TABLE
    ----------------------------- */
    row = ReportEngine.buildSectionHeader(sheet, row, "آخر الفواتير");

    row = ReportEngine.buildTableHeader(sheet, row, [
        "رقم",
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

    /* -----------------------------
       TIMELINE
    ----------------------------- */
    row = ReportEngine.buildSectionHeader(sheet, row, "السجل الزمني");

    row = ReportEngine.buildTableHeader(sheet, row, [
        "التاريخ",
        "العنوان",
        "النص"
    ]);

    const timelineRows = (r.timeline || []).map(t => [
        t.created_at,
        t.title,
        t.text
    ]);

    row = ReportEngine.buildTableRows(sheet, row, timelineRows);

    /* -----------------------------
       FILES
    ----------------------------- */
    row = ReportEngine.buildSectionHeader(sheet, row, "الملفات");

    row = ReportEngine.buildTableHeader(sheet, row, [
        "الاسم",
        "الحجم",
        "تاريخ الرفع"
    ]);

    const fileRows = (r.files || []).map(f => [
        f.name,
        f.size,
        f.created_at
    ]);

    row = ReportEngine.buildTableRows(sheet, row, fileRows);

/* -----------------------------
       FOOTER
    ----------------------------- */
    if (ReportEngine.mode === "supplier") {
        sheet.getColumn(3).width = 22; // C
        sheet.getColumn(4).width = 42; // D
        sheet.getColumn(6).width = 22; // F
        sheet.getColumn(7).width = 42; // G
    }

    ReportEngine.autoFit(sheet);
    ReportEngine.buildFooter(sheet, row);

    return workbook;
}

/* ============================================================
   EXPORT EXCEL
============================================================ */
async function exportSupplierExcel(supplierId) {
    try {
        const workbook = await buildSupplierExcel(supplierId);
        const buffer = await workbook.xlsx.writeBuffer();

        const blob = new Blob([buffer], {
            type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        });

        const link = document.createElement("a");
        link.href = URL.createObjectURL(blob);
        link.download = `SupplierReport_${supplierId}.xlsx`;
        link.click();

    } catch (e) {
        (window.UIE && window.UIE.notify ? window.UIE.notify.info("فشل تصدير Excel: " + e.message) : console.info("فشل تصدير Excel: " + e.message));
    }
}