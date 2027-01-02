# -*- coding: utf-8 -*-
"""المرحلة 6 — مُصدِّر Excel موحّد (openpyxl) لتقارير النظام ومستنداته.

يبني مصنفًا عربيًا RTL بعنوان وصفوف تعريفية (رقم المستند، التاريخ، الحالة…)
وصف رؤوس غامق وصفوف بيانات وصفوف إجماليات، مع ضبط عرض الأعمدة تلقائيًا.
يستخدمه تصدير تقارير المشتريات/المبيعات/المصروفات وتصدير أمر البيع أو
أمر الشراء المفرد (بدل مسارات PDF الميتة ومسارات JS غير الموجودة).
"""
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill, Border, Side
from openpyxl.utils import get_column_letter


def _cell_width(value):
    text = "" if value is None else str(value)
    return max((len(line) for line in text.splitlines()), default=0)


def build_document_workbook(title, meta_rows=None, headers=None, rows=None, totals=None,
                            sheet_title=None, note=None):
    """يُرجع Workbook جاهزًا للحفظ.

    meta_rows: قائمة قوائم صغيرة [تسمية, قيمة] تُكتب أسفل العنوان.
    headers/rows: جدول البيانات الرئيسي.
    totals: قائمة [تسمية, قيمة] تُكتب أسفل الجدول بخلفية مميزة.
    """
    wb = Workbook()
    ws = wb.active
    ws.title = (sheet_title or title or "Report")[:31]
    ws.sheet_view.rightToLeft = True

    header_fill = PatternFill("solid", fgColor="EEF2F7")
    total_fill = PatternFill("solid", fgColor="F5F3FF")
    thin = Side(style="thin", color="D9DEE7")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    row_index = 1
    if title:
        ws.cell(row=row_index, column=1, value=title).font = Font(bold=True, size=14)
        row_index += 1

    widths = {}

    def _track(column, value):
        widths[column] = max(widths.get(column, 0), _cell_width(value))

    for label, value in (meta_rows or []):
        ws.cell(row=row_index, column=1, value=label).font = Font(bold=True)
        ws.cell(row=row_index, column=2, value=value)
        _track(1, label)
        _track(2, value)
        row_index += 1

    if meta_rows:
        row_index += 1

    headers = headers or []
    rows = rows or []
    header_row_index = None
    if headers:
        header_row_index = row_index
        for column, header in enumerate(headers, start=1):
            cell = ws.cell(row=row_index, column=column, value=header)
            cell.font = Font(bold=True)
            cell.fill = header_fill
            cell.border = border
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            _track(column, header)
        row_index += 1

        for values in rows:
            for column, value in enumerate(values, start=1):
                cell = ws.cell(row=row_index, column=column, value=value)
                cell.border = border
                if isinstance(value, (int, float)):
                    cell.number_format = "#,##0.00"
                    cell.alignment = Alignment(horizontal="left")
                else:
                    cell.alignment = Alignment(horizontal="right", vertical="center", wrap_text=True)
                _track(column, value)
            row_index += 1

    for label, value in (totals or []):
        ws.cell(row=row_index, column=1, value=label).font = Font(bold=True)
        value_cell = ws.cell(row=row_index, column=2, value=value)
        value_cell.font = Font(bold=True)
        if isinstance(value, (int, float)):
            value_cell.number_format = "#,##0.00"
        for column in (1, 2):
            ws.cell(row=row_index, column=column).fill = total_fill
        _track(1, label)
        _track(2, value)
        row_index += 1

    if note:
        row_index += 1
        ws.cell(row=row_index, column=1, value=note).font = Font(italic=True, color="6B7280")
        _track(1, note)

    # عرض الأعمدة: أوسع قيمة مع حدّ أدنى وحدّ أقصى معقول
    for column, width in widths.items():
        ws.column_dimensions[get_column_letter(column)].width = min(max(width + 2, 10), 48)

    if header_row_index is not None:
        ws.freeze_panes = ws.cell(row=header_row_index + 1, column=1)

    return wb


def workbook_bytes(wb):
    """يُرجع بايتات المصنف (xlsx) جاهزة للإرسال عبر send_file."""
    from io import BytesIO

    output = BytesIO()
    wb.save(output)
    output.seek(0)
    return output
