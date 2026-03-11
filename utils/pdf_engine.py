from fpdf import FPDF
from datetime import datetime
import arabic_reshaper
from bidi.algorithm import get_display


# Arabic reshaping helper
def ar(text):
    try:
        return get_display(arabic_reshaper.reshape(str(text)))
    except:
        return str(text)


class ReportPDF(FPDF):

    def __init__(self, title, subtitle):
        super().__init__()

        self.title = title
        self.subtitle = subtitle

        # Arabic fonts
        self.add_font("Noto", "", "/storage/emulated/0/Documents/erp/fonts/NotoNaskhArabic-Regular.ttf", uni=True)
        self.add_font("NotoBold", "", "/storage/emulated/0/Documents/erp/fonts/NotoNaskhArabic-Bold.ttf", uni=True)

        # English font
        self.add_font("Roboto", "", "/storage/emulated/0/Documents/erp/fonts/Roboto-Regular.ttf", uni=True)

        self.set_margins(12, 12, 12)
        self.set_auto_page_break(auto=True, margin=15)


    # Auto font selection
    def auto_font(self, text, size=10, bold=False):
        text = str(text)
        if any('a' <= c <= 'z' or 'A' <= c <= 'Z' for c in text):
            self.set_font("Roboto", size=size)
        else:
            self.set_font("NotoBold" if bold else "Noto", size=size)


    # ---------------------------------------------------------
    # HEADER
    # ---------------------------------------------------------
    def header(self):
        self.set_fill_color(10, 35, 66)
        self.rect(0, 0, 210, 24, "F")

        self.auto_font(self.title, size=20, bold=True)
        self.set_text_color(255, 255, 255)
        self.set_y(5)
        self.cell(0, 8, ar(self.title), ln=1, align="C")

        self.auto_font(self.subtitle, size=14)
        self.cell(0, 6, ar(self.subtitle), ln=1, align="C")

        self.ln(14)


    # ---------------------------------------------------------
    # FOOTER
    # ---------------------------------------------------------
    def footer(self):
        self.set_y(-15)
        self.auto_font("footer", size=9)
        self.set_text_color(80, 80, 80)

        now = datetime.now()
        formatted = f"{now.strftime('%d.%m.%Y')} . {now.strftime('%H:%M')}"

        self.cell(0, 5, ar(f"تاريخ الطباعة: {formatted}"), align="R")
        self.ln(4)
        self.cell(0, 5, ar(f"صفحة {self.page_no()}"), align="R")


    # ---------------------------------------------------------
    # SECTION TITLE (NEW)
    # ---------------------------------------------------------
    def add_section_title(self, text):
        self.ln(4)
        self.set_draw_color(10, 35, 66)
        self.set_fill_color(230, 235, 245)

        self.auto_font(text, size=13, bold=True)
        self.cell(186, 10, ar(text), ln=1, align="R", fill=True)
        self.ln(2)


    # ---------------------------------------------------------
    # SUBTITLE (NEW)
    # ---------------------------------------------------------
    def add_subtitle(self, text):
        self.ln(2)
        self.auto_font(text, size=11, bold=True)
        self.set_text_color(30, 30, 30)
        self.cell(186, 7, ar(text), ln=1, align="R")
        self.ln(1)


    # ---------------------------------------------------------
    # PARAGRAPH (NEW)
    # ---------------------------------------------------------
    def add_paragraph(self, text):
        self.auto_font(text, size=10)
        self.set_text_color(40, 40, 40)
        self.multi_cell(186, 6, ar(text), align="R")
        self.ln(2)


    # ---------------------------------------------------------
    # BOX (NEW)
    # ---------------------------------------------------------
    def add_box(self, title, content):
        self.set_draw_color(10, 35, 66)
        self.set_fill_color(245, 247, 250)

        self.auto_font(title, size=11, bold=True)
        self.cell(186, 8, ar(title), border=1, ln=1, align="R", fill=True)

        self.auto_font(content, size=10)
        self.multi_cell(186, 7, ar(content), border=1, align="R")
        self.ln(3)


    # ---------------------------------------------------------
    # SIGNATURE AREA (NEW)
    # ---------------------------------------------------------
    def add_signature(self, label="التوقيع"):
        self.ln(10)
        self.auto_font(label, size=11, bold=True)
        self.cell(186, 7, ar(label), ln=1, align="R")
        self.ln(15)
        self.line(40, self.get_y(), 170, self.get_y())
        self.ln(5)


    # ---------------------------------------------------------
    # WATERMARK (NEW)
    # ---------------------------------------------------------
    def add_watermark(self, text="AURUM ERP"):
        self.set_text_color(200, 200, 200)
        self.set_font("Roboto", size=40)
        self.rotate(30, x=60, y=120)
        self.text(60, 120, text)
        self.rotate(0)
        self.set_text_color(0, 0, 0)


    # ---------------------------------------------------------
    # SUMMARY BOX (IMPROVED)
    # ---------------------------------------------------------
    def add_summary(self, summary_rows, report_date):
        self.set_draw_color(10, 35, 66)
        self.set_fill_color(245, 247, 250)

        for label, value in summary_rows:
            row_text = f"{label}: {value}"
            self.auto_font(row_text, size=10.5)
            self.cell(186, 9, ar(row_text), border=1, ln=1, align="R", fill=True)

        # Report date
        datestr = report_date.strftime("%d.%m.%Y")
        timestr = report_date.strftime("%H:%M")
        formatted = f"تاريخ التقرير: {datestr} . {timestr}"

        self.auto_font(formatted, size=10.5)
        self.cell(186, 9, ar(formatted), border=1, ln=1, align="R", fill=True)

        self.ln(6)


    # ---------------------------------------------------------
    # AUTO COLUMN WIDTHS (IMPROVED)
    # ---------------------------------------------------------
    def auto_column_widths(self, headers, rows, max_width=190, min_width=28):
        widths = []

        for col_index in range(len(headers)):
            column_texts = [str(headers[col_index])] + [str(r[col_index]) for r in rows]
            max_text_width = max(self.get_string_width(ar(text)) for text in column_texts)
            col_width = max(max_text_width + 8, min_width)
            widths.append(col_width)

        total = sum(widths)

        if total > max_width:
            scale = max_width / total
            widths = [w * scale for w in widths]
            return widths

        remaining = max_width - total
        extra = remaining / len(widths)
        widths = [w + extra for w in widths]

        return widths


    # ---------------------------------------------------------
    # TABLE (IMPROVED)
    # ---------------------------------------------------------
    def add_table(self, headers, widths, rows):
        # Header row
        self.set_fill_color(10, 35, 66)
        self.set_text_color(255, 255, 255)

        for i, h in enumerate(headers):
            self.auto_font(h, size=10.5, bold=True)
            self.cell(widths[i], 8.5, ar(h), 1, 0, "C", True)
        self.ln()

        # Table rows
        self.set_text_color(0, 0, 0)
        fill = False

        for row in rows:
            self.set_fill_color(247, 249, 250) if fill else self.set_fill_color(255, 255, 255)

            for i, v in enumerate(row):
                self.auto_font(v, size=9.5)
                self.cell(widths[i], 8.5, ar(v), 1, 0, "C", fill)

            self.ln()
            fill = not fill