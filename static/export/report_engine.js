/* ============================================================
   REPORT ENGINE — UNIVERSAL TEMPLATE BUILDER
   Used by all modules (Customers, Sales, Inventory, Suppliers…)
============================================================ */

window.ReportEngine = {

    /* ============================
       1) Create Workbook + Sheet
    ============================ */
    createSheet(title = "Report") {
        const workbook = new ExcelJS.Workbook();
        const sheet = workbook.addWorksheet(title, {
            views: [{ rightToLeft: true }]
        });
        return { workbook, sheet };
    },

    /* ============================
       2) Colors & Theme
    ============================ */
    theme: {
        royalBlue: "1A3D7C",
        royalBlueDark: "102A5C",
        gold: "D4AF37",
        iceGray: "F4F6F9",
        softWhite: "FFFFFF",
        rowStripe: "FAFBFD",
        mediumGray: "C8CCD4"
    },

    /* ============================
       3) Title Builder
    ============================ */
    buildTitle(sheet, text) {
        sheet.mergeCells("C2", "H2");
        const cell = sheet.getCell("C2");

        cell.value = text;
        cell.font = { bold: true, size: 26, color: { argb: "FFFFFFFF" } };
        cell.alignment = { horizontal: "center", vertical: "middle" };

        cell.fill = {
            type: "gradient",
            gradient: "angle",
            degree: 90,
            stops: [
                { position: 0, color: { argb: this.theme.royalBlue } },
                { position: 1, color: { argb: this.theme.royalBlueDark } }
            ]
        };

        sheet.getRow(2).height = 40;
        return 4; // next row index
    },

    /* ============================
       4) Summary Builder
    ============================ */
    buildSummary(sheet, startRow, summaryArray) {
        summaryArray.forEach(([label, value]) => {
            const c1 = sheet.getCell(`C${startRow}`);
            const c2 = sheet.getCell(`D${startRow}`);

            c1.value = label;
            c2.value = value;

            [c1, c2].forEach(c => {
                c.fill = { type: "pattern", pattern: "solid", fgColor: { argb: this.theme.iceGray } };
                c.border = {
                    top: { style: "thin", color: { argb: this.theme.gold } },
                    bottom: { style: "thin", color: { argb: this.theme.gold } },
                    left: { style: "thin", color: { argb: this.theme.gold } },
                    right: { style: "thin", color: { argb: this.theme.gold } }
                };
                c.alignment = { horizontal: "center", vertical: "middle" };
                c.font = { size: 14 };
            });

            sheet.getRow(startRow).height = 26;
            startRow++;
        });

        return startRow + 2; // space before table
    },

    /* ============================
       5) Table Header Builder
    ============================ */
    buildTableHeader(sheet, row, headers) {
        sheet.getRow(row).values = ["", "", ...headers];
        sheet.getRow(row).height = 32;

        sheet.getRow(row).eachCell((cell, col) => {
            if (col >= 3) {
                cell.font = { bold: true, size: 15, color: { argb: "FFFFFFFF" } };
                cell.alignment = { horizontal: "center", vertical: "middle" };

                cell.fill = {
                    type: "gradient",
                    gradient: "angle",
                    degree: 90,
                    stops: [
                        { position: 0, color: { argb: this.theme.royalBlue } },
                        { position: 1, color: { argb: this.theme.royalBlueDark } }
                    ]
                };

                cell.border = {
                    top: { style: "medium", color: { argb: this.theme.gold } },
                    bottom: { style: "medium", color: { argb: this.theme.gold } },
                    left: { style: "thin", color: { argb: this.theme.gold } },
                    right: { style: "thin", color: { argb: this.theme.gold } }
                };
            }
        });

        return row + 1;
    },

    /* ============================
       6) Table Rows Builder
    ============================ */
    buildTableRows(sheet, startRow, rows) {
        rows.forEach((rowData, index) => {
            const isEven = index % 2 === 0;

            sheet.getRow(startRow).values = ["", "", ...rowData];
            sheet.getRow(startRow).height = 28;

            sheet.getRow(startRow).eachCell((cell, col) => {
                if (col >= 3) {
                    cell.font = { size: 13 };
                    cell.alignment = { horizontal: "center", vertical: "middle" };

                    cell.fill = {
                        type: "pattern",
                        pattern: "solid",
                        fgColor: { argb: isEven ? this.theme.rowStripe : this.theme.softWhite }
                    };

                    cell.border = {
                        top: { style: "thin", color: { argb: "DDDDDD" } },
                        bottom: { style: "thin", color: { argb: "DDDDDD" } },
                        left: { style: "thin", color: { argb: "DDDDDD" } },
                        right: { style: "thin", color: { argb: "DDDDDD" } }
                    };
                }
            });

            startRow++;
        });

        return startRow;
    },

    /* ============================
       7) AutoFit Columns
    ============================ */
    autoFit(sheet) {
        sheet.columns.forEach(col => {
            let max = 12;
            col.eachCell({ includeEmpty: true }, cell => {
                const len = cell.value ? cell.value.toString().length : 0;
                if (len > max) max = len;
            });
            col.width = max + 4;
        });
    },

    /* ============================
       8) Footer
    ============================ */
    buildFooter(sheet, row) {
        const cell = sheet.getCell(`C${row + 2}`);
        cell.value = "تم إنشاء هذا التقرير بواسطة نظام إدارة العملاء.";
        cell.alignment = { horizontal: "center" };
        cell.font = { color: { argb: this.theme.mediumGray }, italic: true, size: 12 };
    }
};