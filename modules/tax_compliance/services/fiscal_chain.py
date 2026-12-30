# -*- coding: utf-8 -*-
"""
سلسلة السلامة المالية (Fiscal Integrity Chain)
سلسلة بصمات مشفّرة فوق فواتير نقطة البيع تكشف العبث والحذف.

كل فاتورة مختومة تخزّن:
  invoice_uuid — معرّف فريد عالميًا يُطبع على الإيصال
  prev_hash    — بصمة الفاتورة المختومة السابقة لنفس الشركة
  doc_hash     — SHA-256(prev_hash + المستند المُطبَّع)

verify_chain() يعيد حساب السلسلة: تعديل الإجمالي، أو حذف سطر من المنتصف، أو إعادة
ترتيب فاتورة يكسرها ويُبلَّغ عنها بالمعرّف. هذا هو نفس الأساس المضاد للتلاعب المعتمد في
أنظمة الصناديق المقنّنة (مثل قانون مكافحة غش VAT الفرنسي) — وهو كشف لا منع: من يستطيع
إعادة كتابة الجدول كله يستطيع إعادة ختمه. التثبيت الخارجي (anchoring) يغلق هذه الفجوة
وهو خارج نطاق هذه الوحدة عمداً.
"""

import hashlib
import json
import uuid
from dataclasses import dataclass, field

GENESIS = "0" * 64


def canonical_doc(sale) -> str:
    """التمثيل المُطبَّع للفاتورة — أي تغيير في مبلغ أو بند يغيّره."""
    payload = {
        "tenant_id": sale.tenant_id,
        "receipt_no": sale.receipt_no,
        "payment_method": sale.payment_method,
        "subtotal": round(float(sale.subtotal or 0), 2),
        "discount": round(float(sale.discount or 0), 2),
        "total": round(float(sale.total or 0), 2),
        "paid": round(float(sale.paid or 0), 2),
        "items": sale.items_json or [],
        "created_at": sale.created_at.strftime("%Y-%m-%dT%H:%M:%S") if sale.created_at else None,
    }
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def compute_doc_hash(prev_hash: str, canonical: str) -> str:
    return hashlib.sha256((prev_hash + canonical).encode("utf-8")).hexdigest()


def seal_sale(sale, previous_hash: str) -> str:
    """يختم فاتورة بيع — يجب استدعاؤها بعد flush (توفر created_at) وقبل commit."""
    sale.invoice_uuid = sale.invoice_uuid or str(uuid.uuid4())
    sale.prev_hash = previous_hash
    sale.doc_hash = compute_doc_hash(previous_hash, canonical_doc(sale))
    return sale.doc_hash


def last_sealed_hash(tenant_id) -> str:
    from modules.pos.models.pos_model import PosSale

    last = (
        PosSale.query.filter(PosSale.tenant_id == tenant_id, PosSale.doc_hash.isnot(None))
        .order_by(PosSale.id.desc())
        .first()
    )
    return last.doc_hash if last else GENESIS


@dataclass
class ChainReport:
    checked: int = 0
    unsealed: int = 0
    broken: list = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.broken

    def to_dict(self) -> dict:
        return {
            "checked": self.checked,
            "unsealed": self.unsealed,
            "ok": self.ok,
            "broken": self.broken,
        }


def verify_chain(tenant_id) -> ChainReport:
    """يعيد حساب السلسلة كاملة ويبلّغ عن أول موضع مكسور بالتفصيل."""
    from modules.pos.models.pos_model import PosSale

    sales = PosSale.query.filter_by(tenant_id=tenant_id).order_by(PosSale.id.asc()).all()
    report = ChainReport()
    prev = GENESIS
    for s in sales:
        if not s.doc_hash:
            report.unsealed += 1
            continue
        report.checked += 1
        if s.prev_hash != prev:
            report.broken.append({
                "id": s.id, "receipt_no": s.receipt_no,
                "reason": "chain_break",
                "detail": "بصمة السابق لا تطابق — فاتورة حُذفت أو أُعيد ترتيبها قبل هذه.",
            })
        elif compute_doc_hash(s.prev_hash, canonical_doc(s)) != s.doc_hash:
            report.broken.append({
                "id": s.id, "receipt_no": s.receipt_no,
                "reason": "tampered",
                "detail": "المحتوى لا يطابق بصمته — مبلغ أو بند عُدّل بعد الإصدار.",
            })
        prev = s.doc_hash
    return report


def verify_sale(sale) -> bool:
    """يتحقق من فاتورة واحدة فقط (يُستخدم في صفحة الإيصال)."""
    if not sale.doc_hash:
        return False
    return compute_doc_hash(sale.prev_hash, canonical_doc(sale)) == sale.doc_hash
