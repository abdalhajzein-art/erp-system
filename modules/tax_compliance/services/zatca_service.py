# -*- coding: utf-8 -*-
"""
ZATCA e-invoice helpers.

Phase 1 (simplified tax invoice) is implemented completely: the TLV payload
follows the ZATCA tag specification and is rendered as a REAL scannable QR
code (inline SVG) — not as the raw base64 text.

Phase 2 building blocks (invoice UUID) are provided; cryptographic signing and
Fatoora API submission (CSID) are intentionally NOT implemented here and must
not be claimed until integrated and validated against the sandbox.

Runtime dependency: `qrcode` only (pure Python). PIL is not required — the SVG
is built directly from the module matrix, so thermal printers get crisp edges.
"""

import base64
import uuid

# ============================================================
#   ZATCA Phase-1 TLV tags
# ============================================================
TAG_SELLER_NAME = 1
TAG_VAT_NUMBER = 2
TAG_TIMESTAMP = 3
TAG_TOTAL_WITH_VAT = 4
TAG_VAT_AMOUNT = 5


def tlv(tag: int, value: str) -> bytes:
    """Tag-Length-Value بايت واحد للطول (حد أقصى 255 بايت قيمة)."""
    val_bytes = (value or "").encode("utf-8")
    if len(val_bytes) > 255:
        raise ValueError("قيمة TLV تتجاوز 255 بايتاً")
    return bytes([tag, len(val_bytes)]) + val_bytes


def build_phase1_tlv(seller_name: str, tax_number: str, timestamp_iso: str,
                     total: float, vat_amount: float) -> str:
    """يبني حمولة QR الخاصة بالفاتورة المبسطة (Phase 1) ويعيدها Base64."""
    payload = (
        tlv(TAG_SELLER_NAME, seller_name or "DNA ERP")
        + tlv(TAG_VAT_NUMBER, tax_number or "000000000000000")
        + tlv(TAG_TIMESTAMP, timestamp_iso)
        + tlv(TAG_TOTAL_WITH_VAT, f"{float(total or 0):.2f}")
        + tlv(TAG_VAT_AMOUNT, f"{float(vat_amount or 0):.2f}")
    )
    return base64.b64encode(payload).decode("ascii")


def parse_tlv(b64: str) -> dict:
    """يفك ترميز Base64 TLV إلى {tag: value} — للتحقق والاختبارات."""
    raw = base64.b64decode(b64)
    out, i = {}, 0
    while i < len(raw):
        tag, length = raw[i], raw[i + 1]
        out[tag] = raw[i + 2:i + 2 + length].decode("utf-8")
        i += 2 + length
    return out


def qr_matrix(data: str):
    """مصفوفة وحدات QR (بما فيها الحدود) — تُستخدم للرسم أو للاختبار."""
    import qrcode

    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=1,
        border=2,
    )
    qr.add_data(data)
    qr.make(fit=True)
    return qr.get_matrix()


def tlv_to_svg(b64: str, box_size: int = 4):
    """يرسم سلسلة TLV كرمز QR حقيقي قابل للمسح بصيغة SVG مضمّن.

    يعيد None إذا مكتبة `qrcode` غير مثبتة — حتى لا يتعطل طباعة الإيصال؛
    القالب يعرض حينها الحمولة نصاً كحل بديل.
    """
    try:
        matrix = qr_matrix(b64)
    except ImportError:
        return None
    n = len(matrix)
    parts = []
    for y, row in enumerate(matrix):
        for x, dark in enumerate(row):
            if dark:
                parts.append(f"M{x} {y}h1v1h-1z")
    px = n * box_size
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {n} {n}" width="{px}" height="{px}" '
        f'shape-rendering="crispEdges" role="img" aria-label="ZATCA QR">'
        f'<rect width="{n}" height="{n}" fill="#fff"/>'
        f'<path d="{"".join(parts)}" fill="#000"/></svg>'
    )


def new_invoice_uuid() -> str:
    """معرّف UUID فريد للفاتورة — مطلوب في المرحلة الثانية ويسجل منذ الآن."""
    return str(uuid.uuid4())
