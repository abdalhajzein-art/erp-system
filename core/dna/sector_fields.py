# -*- coding: utf-8 -*-
"""
core/dna/sector_fields.py — ذكاء القطاع للنماذج: توجيه حقول الـ KG إلى شاشات
الكيانات (عميل / مورد / صنف) ورسمها بـ DynamicRenderer (PR #4، المرحلة 3).

المبدأ: لا يُغرق نموذج أي كيان بحقول لا تخصّه. لكل قطاع حقل واحد هو موضوعه
(المنتج في التجزئة، المريض في العيادة، الطالب في المدرسة…)، والحقول تُوجَّه
بحسب طبيعتها إلى الشاشة المعنية فقط، والنتيجة الفارغة مشروعة.

ترتيب الحسم لمصدر الحقول:
  1) قسم صريح في الـ KG باسم ``<entity>_fields`` (``supplier_fields`` موجودة في 20
     قطاعاً؛ ``item_fields`` و``customer_fields`` تُحترم إن أُضيفت لاحقاً) — الأصدق.
  2) وإلى جانبه مجموعات حقول القطاع بعد استبعاد الحقول التشغيلية بـ AIFieldRouter
     (الدفع/النقل/التخليص/المستودع… تخص أوامر البيع والشراء):
       - العميل: مجموعات الشخص/الموضوع (client, customer, patient, guest, student,
         citizen, member, owner, contact)
       - الصنف:  مجموعات ما يُباع/يُنتَج/يُعمل عليه (product, items, drug, menu,
         crops, equipment…)
       - المورد: ما تبقّى من الحقول التعريفية خارج مجموعتَي الصنف والعميل و«general»
  3) تُستبعد الأسماء التي تكرّر أعمدة الكيان الأساسية (name/phone/email/…).

الرسم: ``build_entity_form`` يرجع الحقول والمجموعات وHTML جاهزاً (فئات UIE).
التخزين النظيف: ``sanitize_dynamic_fields`` يبقي المفاتيح المعروفة فقط، يقصّ
الفراغات، يحذف القيم الفارغة، ويحدّ طول القيمة — لا يُخزَّن أي مفتاح غريب.
"""
from typing import Any, Dict, Iterable, List, Optional

from core.dna.context import SectorContext, get_sector_context
from core.dynamic.renderer import DynamicRenderer
from core.profiles.ui_profile import AIFieldRouter, _normalize_field_type

ENTITIES = ("customer", "supplier", "item")

# مجموعات حقول الشخص/الموضوع → شاشة العميل
CUSTOMER_GROUPS = frozenset({
    "client", "customer", "patient", "guest", "student", "citizen", "member",
    "owner", "contact",
})

# مجموعات ما يُباع/يُنتَج/يُعمل عليه → شاشة الصنف
ITEM_GROUPS = frozenset({
    "product", "products", "item", "items", "drug", "dish", "dishes", "menu",
    "course", "program", "plan", "crops", "livestock", "poultry", "fish",
    "inputs", "parts", "materials", "equipment", "machines", "cartridges",
})

# مجموعات لا تخص أي كياناً (بيانات التأسيس والملاحظات) تُستبعد من التوجيه
NON_ENTITY_GROUPS = frozenset({"general", "meta"})

# أسماء تكرّر أعمدة الكيان الأساسية فلا تُعاد كحقول ديناميكية
CORE_NAMES = {
    "customer": frozenset({"name", "customer_name", "client_name", "phone", "mobile",
                           "email", "address", "notes", "status"}),
    "supplier": frozenset({"name", "supplier_name", "company", "phone", "mobile",
                           "email", "address", "contact_person", "contact_phone"}),
    "item": frozenset({"name", "product_name", "item_name", "code", "price",
                       "base_price", "cost_price", "product_price", "status"}),
}

# أنماط <موضوع الكيان>_<عمود أساسي> (student_phone، course_price، carrier_name…)
# تكرّر بيانات تُدخل أصلاً في الحقول الأساسية للنموذج.
_DUPLICATE_PATTERNS = {
    "customer": r"^(student|patient|guest|client|customer|citizen|member|person)_(name|phone|mobile|email|address)$",
    "supplier": r"^(supplier|vendor|carrier|provider|company)_(name|phone|mobile|email|address)$",
    "item": r"^(product|item|course|drug|dish|service)_(name|price|code)$",
}

#: المجموعة الافتراضية لحقول قسم صريح بلا مجموعة (لتظهر بعنوان واضح)
DEDICATED_GROUP_LABELS = {"customer": "بيانات العميل الإضافية", "supplier": "بيانات المورد الإضافية", "item": "بيانات الصنف الإضافية"}

#: بادئة أسماء الحقول الديناميكية داخل النماذج
NAME_PREFIX = "dyn__"

MAX_VALUE_LENGTH = 1000
MAX_FIELDS = 40


# ============================================================
#   تطبيع حقل من الـ KG
# ============================================================
def _normalize_field(raw: Dict[str, Any], kg: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    if not isinstance(raw, dict) or not raw.get("name"):
        return None
    options = raw.get("options") if isinstance(raw.get("options"), list) else []
    ref = raw.get("options_ref")
    if ref and isinstance(kg.get(ref), list):
        options = kg[ref]
    field_type = _normalize_field_type(raw)
    if field_type in ("file",):
        return None  # المرفقات لها وحدة خاصة — لا تُرسم كحقل نصي
    return {
        "name": str(raw["name"]),
        "label": raw.get("label") or str(raw["name"]),
        "label_ar": raw.get("label_ar") or raw.get("label") or str(raw["name"]),
        "type": field_type,
        "group": str(raw.get("group") or "general").lower(),
        "options": options,
        "placeholder": raw.get("placeholder") or "",
        "hint": raw.get("hint") or "",
        "required": bool(raw.get("required")),
    }


def _normalize_all(raw_list: Iterable[Any], kg: Dict[str, Any]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for raw in raw_list or []:
        field = _normalize_field(raw, kg)
        if field is not None:
            out.append(field)
    return out


# ============================================================
#   التوجيه: أي الحقول تخص هذا الكيان في هذا القطاع؟
# ============================================================
def fields_for_entity(ctx: SectorContext, entity: str) -> List[Dict[str, Any]]:
    """حقول القطاع (SectorContext) التي تخص كياناً معيناً، بلا تكرار للأعمدة الأساسية."""
    if entity not in ENTITIES:
        raise ValueError(f"unknown entity: {entity}")
    kg = ctx.kg or {}
    core = CORE_NAMES[entity]

    dedicated = kg.get(f"{entity}_fields")
    if isinstance(dedicated, list) and dedicated:
        # القسم الصريح: حقوله بلا مجموعة غالباً فتُنسب إلى مجموعة الكيان بعنوان واضح
        fields = []
        for field in _normalize_all(dedicated, kg):
            if field["group"] == "general" and not any(
                raw.get("group") for raw in dedicated if isinstance(raw, dict) and raw.get("name") == field["name"]
            ):
                field["group"] = entity
            fields.append(field)
    elif entity == "supplier":
        # المورد: لا توجد مجموعات حقول تحمل طبيعته في أي قطاع — بلا قسم صريح لا
        # نُغرق نموذجه بحقول موضوع القطاع (الزيارة، المنتج، الرحلة…).
        fields = []
    else:
        routed = AIFieldRouter.route({f["name"]: f for f in _normalize_all(kg.get("fields"), kg)})
        profile = list(routed["profile"].values())
        if entity == "customer":
            fields = [f for f in profile if f["group"] in CUSTOMER_GROUPS]
        else:
            fields = [f for f in profile if f["group"] in ITEM_GROUPS]

    import re
    duplicate = re.compile(_DUPLICATE_PATTERNS[entity])
    seen: Dict[str, Dict[str, Any]] = {}
    for field in fields:
        if field["name"] in core or duplicate.match(field["name"]) or field["name"] in seen:
            continue
        seen[field["name"]] = field
    return list(seen.values())[:MAX_FIELDS]


# ============================================================
#   بناء النموذج: حقول + مجموعات + HTML
# ============================================================
def _group_labels(kg: Dict[str, Any], fields: List[Dict[str, Any]]) -> Dict[str, str]:
    labels = (kg.get("ui") or {}).get("groups") or {}
    out: Dict[str, str] = {}
    for field in fields:
        key = field["group"]
        if key not in out:
            out[key] = str(labels.get(key) or DEDICATED_GROUP_LABELS.get(key) or key)
    return out


def build_entity_form(ctx: SectorContext, entity: str, name_prefix: str = NAME_PREFIX) -> Dict[str, Any]:
    """يرجع {"fields": [...], "groups": [{group, label, fields}], "html": str}.

    html فارغ حين لا توجد حقول تخص الكيان — فلا يُعرض أي قسم في النموذج.
    """
    fields = fields_for_entity(ctx, entity)
    kg = ctx.kg or {}
    labels = _group_labels(kg, fields)
    groups = [
        {"group": key, "label": labels[key], "fields": [f for f in fields if f["group"] == key]}
        for key in labels
    ]
    renderer = DynamicRenderer()
    renderer.name_prefix = name_prefix
    renderer.kg = kg
    html = renderer.render_ui({"group_labels": labels, "order": list(labels)}, fields)
    return {"fields": fields, "groups": groups, "html": html}


def entity_form_payload(entity: str, ctx: Optional[SectorContext] = None) -> Dict[str, Any]:
    """حمولة جاهزة لواجهة API: النموذج + هوية القطاع. لا تستعلم عن قاعدة البيانات."""
    if ctx is None:
        ctx = get_sector_context()
    form = build_entity_form(ctx, entity)
    return {
        "ok": True,
        "entity": entity,
        "sector": ctx.code,
        "sector_name": ctx.name_ar,
        "count": len(form["fields"]),
        "fields": form["fields"],
        "groups": form["groups"],
        "html": form["html"],
    }


# ============================================================
#   التخزين النظيف
# ============================================================
def _clean_value(value: Any) -> Any:
    """قيمة واحدة بعد التنظيف، أو None إن كانت فارغة/مرفوضة."""
    if value is None or isinstance(value, (dict, list)):
        return None  # قيم مركّبة لا تُخزَّن في حقل واحد
    if isinstance(value, bool):
        return True if value else None
    if isinstance(value, (int, float)):
        return value
    text = str(value).strip()
    if not text:
        return None
    return text[:MAX_VALUE_LENGTH]


def sanitize_dynamic_fields(raw: Any, allowed_names: Iterable[str] = None) -> Dict[str, Any]:
    """ينظّف حمولة حقول ديناميكية: المفاتيح المسموحة فقط، بقيم غير فارغة ومقصوصة.

    allowed_names=None يعني «غير محدد» (خارج طلب مستأجر) فتُقبل كل المفاتيح.
    """
    if isinstance(raw, str):
        import json
        try:
            raw = json.loads(raw)
        except Exception:
            return {}
    if not isinstance(raw, dict):
        return {}
    allowed = {str(n) for n in allowed_names} if allowed_names is not None else None
    clean: Dict[str, Any] = {}
    for key, value in raw.items():
        key = str(key)
        if allowed is not None and key not in allowed:
            continue
        cleaned = _clean_value(value)
        if cleaned is not None:
            clean[key] = cleaned
    return clean


def merge_dynamic_fields(existing: Any, incoming: Any, allowed_names: Iterable[str] = None) -> Dict[str, Any]:
    """يدمج حمولة جديدة فوق القيم المخزّنة: الحقول المرسلة تُستبدل (والفارغ يُحذف)،
    والقيم القديمة لحقول لم تُرسَل تبقى (حقول كانت تُعرض قبل تغيّر توجيه القطاع)."""
    if isinstance(existing, str):
        import json
        try:
            existing = json.loads(existing)
        except Exception:
            existing = {}
    merged: Dict[str, Any] = dict(existing) if isinstance(existing, dict) else {}
    if isinstance(incoming, str):
        import json
        try:
            incoming = json.loads(incoming)
        except Exception:
            incoming = {}
    if not isinstance(incoming, dict):
        return merged
    allowed = {str(n) for n in allowed_names} if allowed_names is not None else None
    for key, value in incoming.items():
        key = str(key)
        if allowed is not None and key not in allowed:
            continue
        cleaned = _clean_value(value)
        if cleaned is None:
            merged.pop(key, None)
        else:
            merged[key] = cleaned
    return merged


def allowed_names_for(entity: str, ctx: Optional[SectorContext] = None) -> Optional[set]:
    """أسماء حقول الكيان المسموحة في قطاع الشركة الحالية.

    None يعني «غير محدد»: لا قطاع معلوم أو لا سياق طلب (سكربتات/خلفية/اختبارات)
    فلا تُقصى المفاتيح حرصاً على عدم فقد قيم صحيحة.
    """
    if ctx is None:
        try:
            ctx = get_sector_context()
        except Exception:
            return None
    if ctx is None or not ctx.is_resolved:
        return None
    return {f["name"] for f in fields_for_entity(ctx, entity)}
