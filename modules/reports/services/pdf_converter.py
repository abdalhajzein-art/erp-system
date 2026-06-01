from .excel_to_html import excel_to_html_bytes
from .html_to_pdf import html_to_pdf_bytes

def convert_excel_to_pdf(excel_bytes):
    html = excel_to_html_bytes(excel_bytes)
    pdf = html_to_pdf_bytes(html)
    return pdf