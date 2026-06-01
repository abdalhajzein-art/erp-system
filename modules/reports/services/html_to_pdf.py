from xhtml2pdf import pisa
import io

def html_to_pdf_bytes(html_content):
    pdf_stream = io.BytesIO()
    pisa.CreatePDF(io.StringIO(html_content), dest=pdf_stream)
    return pdf_stream.getvalue()