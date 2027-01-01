# -*- coding: utf-8 -*-
"""محرك البحث السريع — نطاق المستأجر من الجلسة فقط، والأرقام محدودة، والمطابقة
غير حساسة لحالة الأحرف مع تطبيع عربي بسيط (أ/إ/آ→ا، ة→ه، إزالة التشكيل)."""
import re
import unicodedata

from sqlalchemy import nullslast

from extensions import db
from modules.customers.models.customers_model import Customer
from modules.items.models.items_model import Item
from modules.purchase_orders.models.purchase_order_model import PurchaseOrder
from modules.sales_orders.models.sales_orders_model import SalesOrder
from modules.suppliers.models.suppliers_model import Supplier

MAX_QUERY = 80
DEFAULT_LIMIT = 6
MAX_LIMIT = 10
FALLBACK_SCAN = 4000          # سقف المسح التطبيقي للتطبيع العربي

_GROUPS = ("customers", "items", "suppliers", "sales_orders", "purchase_orders")

_DIACRITICS = re.compile(r"[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed]")
# أ/إ/آ → ا، ى → ي، ة → ه، ي الفارسية → ي العربية، الألف الوسطانية → ا
_LETTERS = str.maketrans({
    "\u0623": "\u0627", "\u0625": "\u0627", "\u0622": "\u0627", "\u0671": "\u0627",
    "\u0649": "\u064a", "\u06cc": "\u064a", "\u0629": "\u0647",
})


def normalize(text):
    """تطبيع النص للمقارنة: توحيد الألف والياء والتاء المربوطة وإزالة التشكيل."""
    if not text:
        return ""
    text = unicodedata.normalize("NFKC", str(text))
    text = _DIACRITICS.sub("", text)
    text = text.translate(_LETTERS)
    return re.sub(r"\s+", " ", text).strip().lower()


def _like(term):
    """نمط LIKE مع تهريب المحارف الخاصة."""
    escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def _clean_query(raw):
    if raw is None:
        return ""
    term = re.sub(r"\s+", " ", str(raw)).strip()
    return term[:MAX_QUERY]


def _search_customers(tid, term, norm, limit):
    like = _like(term)
    rows = (Customer.query.filter(Customer.tenant_id == tid)
            .filter(db.or_(Customer.name.ilike(like, escape="\\"),
                           Customer.phone.ilike(like, escape="\\"),
                           Customer.email.ilike(like, escape="\\"),
                           Customer.company_name.ilike(like, escape="\\"),
                           Customer.contact_person.ilike(like, escape="\\")))
            .order_by(Customer.name.asc()).limit(limit).all())
    if not rows and norm:
        # مطابقة مطبَّعة (أحمد يجد «أحمد» و«احمد» و«آحمد»)
        rows = _normalized_fallback(
            Customer.query.filter(Customer.tenant_id == tid)
            .order_by(nullslast(Customer.updated_at.desc()), Customer.id.desc()),
            lambda c: " ".join(filter(None, [c.name, c.phone, c.company_name])), norm, limit)
    return [{
        "id": c.id,
        "title": c.name,
        "subtitle": c.company_name or c.phone or c.email or "",
        "url": f"/customers?open={c.id}",
        "icon": "user",
    } for c in rows]


def _search_items(tid, term, norm, limit):
    like = _like(term)
    rows = (Item.query.filter(Item.tenant_id == tid)
            .filter(db.or_(Item.name.ilike(like, escape="\\"),
                           Item.code.ilike(like, escape="\\")))
            .order_by(Item.name.asc()).limit(limit).all())
    if not rows and norm:
        rows = _normalized_fallback(
            Item.query.filter(Item.tenant_id == tid).order_by(Item.id.desc()),
            lambda i: f"{i.name} {i.code or ''}", norm, limit)
    return [{
        "id": i.id,
        "title": i.name,
        "subtitle": i.code or "",
        "url": f"/items?open={i.id}",
        "icon": "box",
    } for i in rows]


def _search_suppliers(tid, term, norm, limit):
    like = _like(term)
    rows = (Supplier.query.filter(Supplier.tenant_id == tid)
            .filter(db.or_(Supplier.name.ilike(like, escape="\\"),
                           Supplier.phone.ilike(like, escape="\\"),
                           Supplier.company_name.ilike(like, escape="\\"),
                           Supplier.contact_person.ilike(like, escape="\\")))
            .order_by(Supplier.name.asc()).limit(limit).all())
    if not rows and norm:
        rows = _normalized_fallback(
            Supplier.query.filter(Supplier.tenant_id == tid)
            .order_by(Supplier.id.desc()),
            lambda s: " ".join(filter(None, [s.name, s.phone, s.company_name])), norm, limit)
    return [{
        "id": s.id,
        "title": s.name,
        "subtitle": s.company_name or s.phone or "",
        "url": f"/suppliers?open={s.id}",
        "icon": "truck",
    } for s in rows]


def _search_sales_orders(tid, term, limit):
    numeric = term.lstrip("#").strip()
    if not numeric.isdigit():
        return []
    so_id = int(numeric)
    rows = (SalesOrder.query.filter(SalesOrder.tenant_id == tid, SalesOrder.id == so_id)
            .limit(1).all())
    return [{
        "id": so.id,
        "title": f"#{so.id}",
        "subtitle": f"أمر بيع — {so.status}",
        "url": f"/sales-orders/?open={so.id}",
        "icon": "file-text",
    } for so in rows]


def _search_purchase_orders(tid, term, limit):
    like = _like(term)
    rows = (PurchaseOrder.query.filter(PurchaseOrder.tenant_id == tid)
            .filter(db.or_(PurchaseOrder.po_number.ilike(like, escape="\\"),
                           PurchaseOrder.status.ilike(like, escape="\\")))
            .order_by(PurchaseOrder.id.desc()).limit(limit).all())
    return [{
        "id": po.id,
        "title": po.po_number,
        "subtitle": f"أمر شراء — {po.status}",
        "url": f"/purchase-orders/?open={po.id}",
        "icon": "clipboard-list",
    } for po in rows]


def _normalized_fallback(query, text_of, norm, limit):
    """مسح تطبيقي محدود يطبّع النصوص ويقارنها (عندما لا يجد LIKE شيئًا)."""
    out = []
    for row in query.limit(FALLBACK_SCAN).all():
        if norm in normalize(text_of(row)):
            out.append(row)
            if len(out) >= limit:
                break
    return out


def quick_search(tenant_id, raw_query, groups=None, limit=DEFAULT_LIMIT):
    """يرجع قاموس المجموعات المطلوبة فقط؛ كل مجموعة قائمة نتائج (قد تكون فارغة)."""
    term = _clean_query(raw_query)
    limit = max(1, min(int(limit or DEFAULT_LIMIT), MAX_LIMIT))
    wanted = tuple(g for g in (groups or _GROUPS) if g in _GROUPS)
    result = {g: [] for g in wanted}
    if len(term) < 2:
        return {"query": term, "groups": result}

    norm = normalize(term)
    tid = int(tenant_id)
    if "customers" in wanted:
        result["customers"] = _search_customers(tid, term, norm, limit)
    if "items" in wanted:
        result["items"] = _search_items(tid, term, norm, limit)
    if "suppliers" in wanted:
        result["suppliers"] = _search_suppliers(tid, term, norm, limit)
    if "sales_orders" in wanted:
        result["sales_orders"] = _search_sales_orders(tid, term, limit)
    if "purchase_orders" in wanted:
        result["purchase_orders"] = _search_purchase_orders(tid, term, limit)
    return {"query": term, "groups": result}
