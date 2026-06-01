from xlsx2html import xlsx2html
import io

def excel_to_html_bytes(excel_bytes):
    input_stream = io.BytesIO(excel_bytes)
    output_stream = io.StringIO()

    xlsx2html(input_stream, output_stream)

    html = output_stream.getvalue()

    # إضافة RTL للصفحة
    html = html.replace("<html>", '<html dir="rtl" lang="ar">')
    html = html.replace("<body>", '<body style="direction: rtl; text-align: right;">')

    return html