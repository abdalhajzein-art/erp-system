/* ============================================================
   REPORT ENGINE — GLOBAL TWO-COLUMN VERSION (WITH MODE SUPPORT)
   Clean • Professional • Enterprise-Level
============================================================ */

window.ReportEngine = {

    // NEW: report mode → "customer" or "supplier"
    mode: "customer",

    /* ============================
       0) Lazy-load ExcelJS (947KB) — only when an export actually runs
    ============================ */
    ready() {
        if (typeof ExcelJS !== "undefined") return Promise.resolve();
        const src = (window.UIE_LIBS && window.UIE_LIBS.exceljs) || "/static/libs/exceljs.min.js";
        if (!window.UIE || typeof window.UIE.loadScript !== "function") {
            return new Promise((resolve, reject) => {
                const s = document.createElement("script");
                s.src = src; s.onload = resolve; s.onerror = () => reject(new Error("تعذّر تحميل مكتبة التصدير"));
                document.head.appendChild(s);
            });
        }
        return window.UIE.loadScript(src);
    },

    /* ============================
       1) Create Workbook + Sheet
    ============================ */
    createSheet(title = "Report") {
        if (typeof ExcelJS === "undefined") {
            throw new Error("ExcelJS غير محمّل — استدعِ await ReportEngine.ready() قبل createSheet()");
        }
        const workbook = new ExcelJS.Workbook();
        const sheet = workbook.addWorksheet(title, {
            views: [{ rightToLeft: true }]
        });
        return { workbook, sheet };
    },

    /* ============================
       2) Corporate Theme
    ============================ */
    theme: {
        primary: "1F3A60",
        primaryDark: "162A45",
        accent: "BFA76F",
        lightGray: "F5F6F8",
        white: "FFFFFF",
        rowStripe: "F9FAFB",
        textGray: "4A4A4A"
    },

    /* ============================
       3) Title Builder
    ============================ */
    buildTitle(sheet, text) {
        sheet.mergeCells("C2", "H2");
        const cell = sheet.getCell("C2");

        cell.value = text;
        cell.font = { bold: true, size: 24, color: { argb: "FFFFFFFF" } };
        cell.alignment = { horizontal: "center", vertical: "middle" };

        cell.fill = {
            type: "pattern",
            pattern: "solid",
            fgColor: { argb: this.theme.primary }
        };

        sheet.getRow(2).height = 38;
        return 4;
    },

    /* ============================
       4) Section Header
    ============================ */
    buildSectionHeader(sheet, row, title) {
        const cell = sheet.getCell(`C${row}`);

        cell.value = title;
        cell.font = { bold: true, size: 16, color: { argb: this.theme.primaryDark } };
        cell.alignment = { horizontal: "right", vertical: "middle" };

        cell.border = {
            bottom: { style: "thin", color: { argb: this.theme.accent } }
        };

        sheet.getRow(row).height = 28;
        return row + 2;
    },

    /* ============================
       5) Summary Builder — TWO COLUMNS
    ============================ */
    buildSummary(sheet, startRow, summaryArray) {
        const pairs = [];
        for (let i = 0; i < summaryArray.length; i += 2) {
            pairs.push(summaryArray.slice(i, i + 2));
        }

        pairs.forEach(pair => {
            const [left, right] = pair;

            const c1 = sheet.getCell(`C${startRow}`);
            const c2 = sheet.getCell(`D${startRow}`);

            c1.value = left ? left[0] : "";
            c2.value = left ? left[1] : "";

            const c3 = sheet.getCell(`F${startRow}`);
            const c4 = sheet.getCell(`G${startRow}`);

            c3.value = right ? right[0] : "";
            c4.value = right ? right[1] : "";

            [c1, c2, c3, c4].forEach(c => {
                c.fill = { type: "pattern", pattern: "solid", fgColor: { argb: this.theme.lightGray } };
                c.border = {
                    top: { style: "thin", color: { argb: "DDDDDD" } },
                    bottom: { style: "thin", color: { argb: "DDDDDD" } },
                    left: { style: "thin", color: { argb: "DDDDDD" } },
                    right: { style: "thin", color: { argb: "DDDDDD" } }
                };
                c.alignment = { horizontal: "center", vertical: "middle" };
                c.font = { size: 13, color: { argb: this.theme.textGray } };
            });

            sheet.getRow(startRow).height = 24;
            startRow++;
        });

        return startRow + 2;
    },

    /* ============================
       6) Multi-Line Summary Row (SUPPLIERS ONLY)
    ============================ */
    buildMultiLineSummaryRow(sheet, row, leftPair, rightPair) {

        // LEFT SIDE (C, D)
        const c1 = sheet.getCell(`C${row}`);
        const c2 = sheet.getCell(`D${row}`);

        if (leftPair) {
            c1.value = leftPair[0];
            c2.value = leftPair[1];
        } else {
            c1.value = "";
            c2.value = "";
        }

        c1.font = { bold: true, size: 13, color: { argb: this.theme.textGray } };
        c1.alignment = { horizontal: "right", vertical: "middle" };
        c1.fill = { type: "pattern", pattern: "solid", fgColor: { argb: this.theme.lightGray } };

        c2.font = { size: 13, color: { argb: this.theme.textGray } };
        c2.alignment = { wrapText: true, horizontal: "left", vertical: "top" };
        c2.fill = { type: "pattern", pattern: "solid", fgColor: { argb: this.theme.white } };

        // RIGHT SIDE (F, G)
        const c3 = sheet.getCell(`F${row}`);
        const c4 = sheet.getCell(`G${row}`);

        if (rightPair) {
            c3.value = rightPair[0];
            c4.value = rightPair[1];
        } else {
            c3.value = "";
            c4.value = "";
        }

        c3.font = { bold: true, size: 13, color: { argb: this.theme.textGray } };
        c3.alignment = { horizontal: "right", vertical: "middle" };
        c3.fill = { type: "pattern", pattern: "solid", fgColor: { argb: this.theme.lightGray } };

        c4.font = { size: 13, color: { argb: this.theme.textGray } };
        c4.alignment = { wrapText: true, horizontal: "left", vertical: "top" };
        c4.fill = { type: "pattern", pattern: "solid", fgColor: { argb: this.theme.white } };

        // Borders
        [c1, c2, c3, c4].forEach(c => {
            c.border = {
                top: { style: "thin", color: { argb: "DDDDDD" } },
                bottom: { style: "thin", color: { argb: "DDDDDD" } },
                left: { style: "thin", color: { argb: "DDDDDD" } },
                right: { style: "thin", color: { argb: "DDDDDD" } }
            };
        });

        // Auto height
        sheet.getRow(row).height = undefined;

        // FIX: apply fixed widths ONLY for suppliers
        if (this.mode === "supplier") {
            sheet.getColumn(3).width = 22; // C
            sheet.getColumn(4).width = 42; // D
            sheet.getColumn(6).width = 22; // F
            sheet.getColumn(7).width = 42; // G
        }

        return row + 1;
    },

    /* ============================
       7) Table Header
    ============================ */
    buildTableHeader(sheet, row, headers) {
        sheet.getRow(row).values = ["", "", ...headers];
        sheet.getRow(row).height = 30;

        sheet.getRow(row).eachCell((cell, col) => {
            if (col >= 3) {
                cell.font = { bold: true, size: 14, color: { argb: "FFFFFFFF" } };
                cell.alignment = { horizontal: "center", vertical: "middle" };

                cell.fill = {
                    type: "pattern",
                    pattern: "solid",
                    fgColor: { argb: this.theme.primary }
                };

                cell.border = {
                    top: { style: "thin", color: { argb: this.theme.accent } },
                    bottom: { style: "thin", color: { argb: this.theme.accent } },
                    left: { style: "thin", color: { argb: "CCCCCC" } },
                    right: { style: "thin", color: { argb: "CCCCCC" } }
                };
            }
        });

        return row + 1;
    },

    /* ============================
       8) Table Rows
    ============================ */
    buildTableRows(sheet, startRow, rows) {
        rows.forEach((rowData, index) => {
            const isEven = index % 2 === 0;

            sheet.getRow(startRow).values = ["", "", ...rowData];
            sheet.getRow(startRow).height = 26;

            sheet.getRow(startRow).eachCell((cell, col) => {
                if (col >= 3) {
                    cell.font = { size: 12, color: { argb: this.theme.textGray } };
                    cell.alignment = { horizontal: "center", vertical: "middle" };

                    cell.fill = {
                        type: "pattern",
                        pattern: "solid",
                        fgColor: { argb: isEven ? this.theme.rowStripe : this.theme.white }
                    };

                    cell.border = {
                        top: { style: "thin", color: { argb: "EEEEEE" } },
                        bottom: { style: "thin", color: { argb: "EEEEEE" } },
                        left: { style: "thin", color: { argb: "EEEEEE" } },
                        right: { style: "thin", color: { argb: "EEEEEE" } }
                    };
                }
            });

            startRow++;
        });

        return startRow;
    },

/* ============================
           9) AutoFit Columns
    ============================ */
    autoFit(sheet) {
        sheet.columns.forEach((col, index) => {

            // FIX: ignore fixed columns ONLY for suppliers
            // forEach index: C=2, D=3, F=5, G=6
            if (this.mode === "supplier" && [2, 3, 5, 6].includes(index)) return;

            let max = 12;

            col.eachCell({ includeEmpty: true }, cell => {
                const len = cell.value ? cell.value.toString().length : 0;
                if (len > max) max = len;
            });

            col.width = max + 4;
        });
    },

    /* ============================
           10) Footer
    ============================ */
    buildFooter(sheet, row) {
        const cell = sheet.getCell(`C${row + 2}`);
        cell.value = "تم إنشاء هذا التقرير بواسطة نظام إدارة العملاء.";
        cell.alignment = { horizontal: "center" };
        cell.font = { color: { argb: this.theme.textGray }, italic: true, size: 11 };
    }
};