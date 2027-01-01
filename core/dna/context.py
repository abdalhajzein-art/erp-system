# -*- coding: utf-8 -*-
"""
core/dna/context.py — SectorContext: المصدر الواحد لحقيقة قطاع المستأجر.

قبل هذا الموديول كان كل مستهلك يخمّن القطاع من مكان مختلف:
  - عمود Tenant.sector            — لم يكن يُكتب بأي مسار تأسيس
  - settings_json["dna"]          — حالة معالج التأسيس الخام
  - fallback مكتوب يدوياً         — مثل "logistics_suppliers" (ليس قطاعاً)
النتيجة كانت واجهات تُعيد DNA فارغاً لكل شركة حقيقية. SectorContext يحلّ الهوية
مرة واحدة بترتيب موثّق، ويعرضها مع الحقول المشتقّة من KG لكل الموديولات.

ترتيب الحل (أول مصدر غير فارغ يفوز):
  1. Tenant.dna_json                  — السجل المطبّع المكتوب عند التأسيس / بالترميم
  2. Tenant.settings_json["dna"]      — حالة معالج التأسيس الخام (تراجع للشركات القديمة)
  3. Tenant.sector / Tenant.sub_sector — الأعمدة القديمة
  4. "general"                        — قطاع غير معروف

الواجهة العامة:
  SectorContext                   — كائن قيمة غير قابل للتعديل
  get_sector_context(tenant=None) — الحلّ + كاش لكل طلب في flask.g
  build_dna_record(...)           — حمولة dna_json المطبّعة (تُستخدم عند التأسيس والترميم)
  backfill_dna_columns()          — ترميم idempotent عند الإقلاع للشركات القائمة

قاعدة استخدام: حقول profile_fields/operational_fields للقراءة فقط. من يريد تعديلها
ينسخها أولاً؛ فهي مشتقة من KG وقد تكون مشتركة.
"""
from copy import deepcopy
from dataclasses import dataclass
from datetime import datetime, timezone
from functools import lru_cache
import re
from typing import Any, Dict, Tuple

from flask import g, has_app_context

from core.dna.sector_profile import get_sector_profile, load_sector_index
from core.profiles.ui_profile import AIFieldRouter

DEFAULT_SECTOR = "general"

SOURCE_DNA_JSON = "dna_json"
SOURCE_SETTINGS = "settings_json"
SOURCE_COLUMN = "column"
SOURCE_DEFAULT = "default"

# ============================================================
#   بيانات الاعتماد لا تُخزَّن في حالة الـ DNA
#   معالج التأسيس كان يخزّن state كاملاً — بما فيه owner_password نصاً خاماً —
#   داخل settings_json["dna"]. هذا القسم يمنع ذلك عند التأسيس (scrub_credentials)
#   ويحذفه من الشركات القائمة عند الإقلاع (scrub_dna_state_credentials).
# ============================================================
CREDENTIAL_KEY_RE = re.compile(
    r"(?i)^(.*_)?(password|passwd|secret|token|api_?key|credentials?)(_\d+)?$"
)
FORBIDDEN_DNA_KEYS = frozenset({"owner_password", "password"})


def is_credential_key(key: Any) -> bool:
    """هل اسم المفتاح يبدو كبيان اعتماد؟ (password/passwd/secret/token/api_key/credentials)"""
    return bool(CREDENTIAL_KEY_RE.search(str(key or "")))


def scrub_credentials(obj):
    """نسخة نظيفة من قاموس/قائمة: كل قيمة تحت مفتاح بيانات اعتماد تُحذف (بشكل تعامدي)."""
    if isinstance(obj, dict):
        return {k: scrub_credentials(v) for k, v in obj.items() if not is_credential_key(k)}
    if isinstance(obj, list):
        return [scrub_credentials(v) for v in obj]
    return obj


def _clean(value: Any) -> str:
    """نص صغير نظيف (رموز القطاع كلها lowercase)."""
    return str(value or "").strip().lower()


# ============================================================
#   حلّ الهوية — المكان الوحيد الذي يُقرَّر فيه قطاع المستأجر
# ============================================================
def _tenant_terminology(tenant) -> Dict[str, str]:
    """تسميات خاصة بالمستأجر تتجاوز تسميات قطاعه الافتراضية.

    أول مصدر غير فارغ يفوز: عمود terminology (ما ضبطه المعالج أو المالك) ثم
    السجل المطبّع ثم settings_json. دالة نقية تقرأ من الكائن فقط.
    """
    dna_json = getattr(tenant, "dna_json", None)
    settings = getattr(tenant, "settings_json", None)
    candidates = (
        getattr(tenant, "terminology", None),
        dna_json.get("terminology") if isinstance(dna_json, dict) else None,
        settings.get("terminology") if isinstance(settings, dict) else None,
    )
    for cand in candidates:
        if isinstance(cand, dict) and cand:
            return {str(k): str(v) for k, v in cand.items()
                    if isinstance(k, str) and v not in (None, "")}
    return {}


def resolve_dna_identity(tenant) -> Dict[str, Any]:
    """يُرجع قاموس الهوية: sector, sub_sector, business_model, capabilities,
    terminology, source.

    دالة نقية بلا Flask: تقرأ من كائن المستأجر فقط، بلا استعلامات.
    """
    identity: Dict[str, Any] = {
        "sector": "",
        "sub_sector": "",
        "business_model": "",
        "capabilities": (),
        "terminology": {},
        "source": SOURCE_DEFAULT,
    }
    if tenant is None:
        return identity

    # تسميات المستأجر تتجاوز تسميات القطاع مهما كان مصدر الهوية
    identity["terminology"] = _tenant_terminology(tenant)

    # 1) السجل المطبّع
    dna_json = getattr(tenant, "dna_json", None)
    if isinstance(dna_json, dict) and _clean(dna_json.get("sector")):
        caps = dna_json.get("capabilities") or ()
        identity.update(
            sector=_clean(dna_json.get("sector")),
            sub_sector=_clean(dna_json.get("sub_sector")),
            business_model=str(dna_json.get("business_model") or ""),
            capabilities=tuple(str(c) for c in caps) if isinstance(caps, (list, tuple)) else (),
            source=SOURCE_DNA_JSON,
        )
        return identity

    # 2) حالة معالج التأسيس الخام
    settings = getattr(tenant, "settings_json", None)
    state = settings.get("dna") if isinstance(settings, dict) else None
    if isinstance(state, dict) and _clean(state.get("sector")):
        caps = state.get("capabilities") or ()
        identity.update(
            sector=_clean(state.get("sector")),
            sub_sector=_clean(state.get("sub_sector")),
            business_model=str(state.get("business_model") or getattr(tenant, "business_model", "") or ""),
            capabilities=tuple(str(c) for c in caps) if isinstance(caps, (list, tuple)) else (),
            source=SOURCE_SETTINGS,
        )
        return identity

    # 3) الأعمدة القديمة
    if _clean(getattr(tenant, "sector", None)):
        identity.update(
            sector=_clean(getattr(tenant, "sector")),
            sub_sector=_clean(getattr(tenant, "sub_sector", None)),
            business_model=str(getattr(tenant, "business_model", "") or ""),
            source=SOURCE_COLUMN,
        )
    return identity


# ============================================================
#   الحقول المشتقّقة من KG — مفصولة بالبروفايل والتشغيلية
# ============================================================
@lru_cache(maxsize=64)
def _routed_fields(code: str) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """يوسّع حقول KG إلى (profile_fields, operational_fields) — نفس توجيه
    AIFieldRouter الذي كان في extract_dna. النتيجة مشتركة (للقراءة فقط)."""
    kg = get_sector_profile(code)
    fields = kg.get("fields") if isinstance(kg.get("fields"), list) else []
    if not fields:
        return {}, {}

    full_fields: Dict[str, Any] = {}
    for f in fields:
        if isinstance(f, dict) and f.get("name"):
            full_fields[f["name"]] = f

    routed = AIFieldRouter.route(full_fields)
    return routed.get("profile", {}), routed.get("operations", {})


# ============================================================
#   SectorContext — كائن القيمة
# ============================================================
@dataclass(frozen=True)
class SectorContext:
    """هوية قطاع المستأجر + ما يشتقّ منها. غير قابل للتعديل."""

    code: str                                   # رمز القطاع، "general" إذا غير معروف
    name_ar: str                                # الاسم العربي
    sub_sector: str                             # رمز النشاط التخصصي المختار (قد يكون فارغاً)
    sub_sector_label: str
    business_model: str
    capabilities: Tuple[str, ...]
    source: str                                 # dna_json | settings_json | column | default
    is_known: bool                              # هل القطاع معرّف في sector_index.json؟
    profile_fields: Dict[str, Any]             # حقول تعريفية (للعميل/المورد) — قراءة فقط
    operational_fields: Dict[str, Any]          # حقول تشغيلية (أمر البيع/الشراء) — قراءة فقط
    kg: Dict[str, Any]                          # KG القطاع الأصلي — قراءة فقط
    terminology: Dict[str, str]                 # تسميات الواجهة (nav.*): قطاع + تجاوزات المستأجر

    @property
    def is_resolved(self) -> bool:
        """True إذا وُجد قطاع فعلي (سجل أو حالة أو عمود) لا مجرد الافتراضي."""
        return bool(self.code) and self.source != SOURCE_DEFAULT

    def term(self, key: str, default: str = "") -> str:
        """تسمية مفتاح واجهة لهذا القطاع (nav.items → «الأطباق والوجبات») أو default."""
        return self.terminology.get(key) or default

    @property
    def rules(self) -> Dict[str, Any]:
        rules = self.kg.get("rules")
        return rules if isinstance(rules, dict) else {}

    @property
    def reports(self) -> Dict[str, Any]:
        reports = self.kg.get("reports")
        return reports if isinstance(reports, dict) else {}

    @property
    def workflows(self) -> Dict[str, Any]:
        wf = self.kg.get("workflows")
        return wf if isinstance(wf, dict) else {}

    def to_dict(self) -> Dict[str, Any]:
        return {
            "sector": self.code,
            "name_ar": self.name_ar,
            "sub_sector": self.sub_sector,
            "sub_sector_label": self.sub_sector_label,
            "business_model": self.business_model,
            "capabilities": list(self.capabilities),
            "source": self.source,
            "is_known": self.is_known,
            "terminology": dict(self.terminology),
            "profile_fields_count": len(self.profile_fields),
            "operational_fields_count": len(self.operational_fields),
        }


# ============================================================
#   التسميات الافتراضية للقطاع — بيانات في sector_index.json (terminology)
# ============================================================
@lru_cache(maxsize=64)
def _index_terminology(code: str) -> Dict[str, str]:
    meta = load_sector_index().get(code) or {}
    terms = meta.get("terminology") if isinstance(meta.get("terminology"), dict) else {}
    return {str(k): str(v).strip() for k, v in terms.items()
            if isinstance(k, str) and isinstance(v, str) and v.strip()}


def _sub_sector_label(kg: Dict[str, Any], sub_sector: str) -> str:
    if not sub_sector:
        return ""
    for ss in kg.get("sub_sectors") or []:
        if isinstance(ss, dict) and _clean(ss.get("value")) == sub_sector:
            return ss.get("label_ar") or ss.get("label") or sub_sector
    return sub_sector


def _build_context(identity: Dict[str, Any]) -> SectorContext:
    code = identity["sector"] or DEFAULT_SECTOR
    known = code in load_sector_index()
    kg = get_sector_profile(code)
    index_meta = (load_sector_index().get(code) or {}) if known else {}
    name_ar = (
        (kg.get("meta") or {}).get("name_ar")
        or index_meta.get("name_ar")
        or ("عام" if code == DEFAULT_SECTOR else code)
    )
    profile, operational = _routed_fields(code)
    # تسميات القطاع من البيانات + تجاوزات المستأجر الخاصة (تفوز)
    terminology = {**_index_terminology(code), **(identity.get("terminology") or {})}
    # نسخة خاصة بكل سياق: تعديل مستهلك لا يلوّث الكاش المشترك
    return SectorContext(
        code=code,
        name_ar=name_ar,
        sub_sector=identity["sub_sector"],
        sub_sector_label=_sub_sector_label(kg, identity["sub_sector"]),
        business_model=identity["business_model"],
        capabilities=tuple(identity["capabilities"] or ()),
        source=identity["source"],
        is_known=known,
        profile_fields={k: dict(v) for k, v in profile.items()},
        operational_fields={k: dict(v) for k, v in operational.items()},
        kg=deepcopy(kg) if known else {},
        terminology=terminology,
    )


_DEFAULT_CONTEXT = _build_context({
    "sector": "", "sub_sector": "", "business_model": "", "capabilities": (),
    "terminology": {}, "source": SOURCE_DEFAULT,
})


def get_sector_context(tenant=None) -> SectorContext:
    """الواجهة العامة الوحيدة لقراءة قطاع المستأجر.

    tenant=None → المستأجر الحالي من الجلسة. النتيجة تُخزَّن في flask.g للطلب
    الواحد (مفتاح الكاش يشمل قيم الهوية، فأي تغيير فيها يُبطل الكاش تلقائياً).
    """
    if tenant is None:
        from modules.tenants.models.tenant_model import Tenant
        tenant = Tenant.get_current()

    if tenant is None:
        return _DEFAULT_CONTEXT

    identity = resolve_dna_identity(tenant)

    cache = None
    if has_app_context():
        cache = getattr(g, "_dna_context_cache", None)
        if cache is None:
            cache = {}
            g._dna_context_cache = cache
        key = (
            "ctx",
            tenant.id,
            identity["sector"],
            identity["sub_sector"],
            identity["business_model"],
            identity["capabilities"],
            tuple(sorted(identity["terminology"].items())),
            identity["source"],
        )
        cached = cache.get(key)
        if cached is not None:
            return cached

    ctx = _build_context(identity)
    if cache is not None:
        cache[key] = ctx
    return ctx


# ============================================================
#   السجل المطبّع dna_json — يُكتب عند التأسيس وعند الترميم
# ============================================================
def build_dna_record(
    sector: Any,
    sub_sector: Any = "",
    business_model: Any = "",
    capabilities=None,
    active_modules=None,
    terminology=None,
) -> Dict[str, Any]:
    """حمولة Tenant.dna_json: الهوية فقط (لا نسخ من حقول KG حتى لا تتقادم
    مع تطور الملفات). الحقول تُشتق من KG وقت القراءة عبر SectorContext."""
    code = _clean(sector) or DEFAULT_SECTOR
    sub = _clean(sub_sector)

    kg = get_sector_profile(code)
    index_meta = (load_sector_index().get(code) or {})
    name_ar = (kg.get("meta") or {}).get("name_ar") or index_meta.get("name_ar") or (
        "عام" if code == DEFAULT_SECTOR else code
    )

    values, labels = [], []
    chosen_label = ""
    for ss in kg.get("sub_sectors") or []:
        if isinstance(ss, dict):
            val = _clean(ss.get("value"))
            if not val:
                continue
            lbl = ss.get("label_ar") or ss.get("label") or val
            values.append(val)
            labels.append(lbl)
            if sub and val == sub:
                chosen_label = lbl
        elif isinstance(ss, str) and ss.strip():
            values.append(ss)
            labels.append(ss)

    modules = sorted({str(m) for m in (active_modules or []) if m})
    caps = sorted({str(c) for c in (capabilities or ()) if c})

    has_pos = "pos" in modules
    has_sales = "sales_orders" in modules
    if has_pos:
        billing_code, billing_label = "pos", "نقطة بيع — فوترة فورية"
    elif has_sales:
        billing_code, billing_label = "sales_orders", "أوامر بيع — فوترة عند اعتماد الطلب"
    else:
        billing_code, billing_label = "none", "لا توجد وحدة فوترة مفعّلة"

    if "inventory" in modules:
        inv_code, inv_label = "warehouse", "مستودعات وتدفقات سلعية"
    else:
        inv_code, inv_label = "none", "بدون إدارة مخزون"

    return {
        "schema_version": "2.0",
        "sector": code,
        "sector_name_ar": name_ar,
        "sub_sector": sub,
        "sub_sector_label": chosen_label,
        "sub_sectors": values,
        "sub_sector_labels": labels,
        "business_model": str(business_model or ""),
        "capabilities": caps,
        "active_modules": modules,
        "terminology": dict(terminology or {}),
        "invoices": {"billing_model": billing_label, "billing_model_code": billing_code},
        "inventory": {"type": inv_label, "type_code": inv_code},
        "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
    }


def has_forbidden_keys(record: Dict[str, Any]) -> bool:
    """فحص دفاعي: هل السجل يحتوي أي مفتاح بيانات اعتماد (حتى المتداخل)؟"""
    if not isinstance(record, dict):
        return False
    for key, value in record.items():
        if is_credential_key(key) or has_forbidden_keys(value):
            return True
    return False


# ============================================================
#   الترميم عند الإقلاع — idempotent
# ============================================================
def backfill_dna_columns() -> int:
    """يملأ أعمدة sector/sub_sector وdna_json للشركات القائمة من settings_json.

    - يعمل بلا سياق طلب (عند الإقلاع) فلا يمر عبر فلتر المستأجر.
    - idempotent: الشركة التي اكتملت أعمدتها تُتخطى ولا يُعاد توليد سجلها.
    - يُرجع عدد الشركات التي تغيّرت.
    """
    from extensions import db
    from modules.tenants.models.tenant_model import Tenant

    repaired = 0
    try:
        for tenant in db.session.query(Tenant).all():
            identity = resolve_dna_identity(tenant)
            if identity["source"] == SOURCE_DEFAULT:
                continue  # لا DNA في أي مكان — لا شيء نملؤه

            changed = False
            sector = identity["sector"]

            if not _clean(getattr(tenant, "sector", None)):
                tenant.sector = sector
                changed = True

            sub = identity["sub_sector"] or _clean(getattr(tenant, "sub_sector", None))
            if sub and not _clean(getattr(tenant, "sub_sector", None)):
                tenant.sub_sector = sub
                changed = True

            existing = getattr(tenant, "dna_json", None)
            if not (isinstance(existing, dict) and _clean(existing.get("sector"))):
                settings = getattr(tenant, "settings_json", None) or {}
                tenant.dna_json = build_dna_record(
                    sector=sector,
                    sub_sector=sub,
                    business_model=identity["business_model"],
                    capabilities=identity["capabilities"],
                    active_modules=getattr(tenant, "active_modules", None) or settings.get("active_modules") or [],
                    terminology=getattr(tenant, "terminology", None) or settings.get("terminology") or {},
                )
                changed = True

            if changed:
                repaired += 1

        if repaired:
            db.session.commit()
    except Exception:
        db.session.rollback()
        raise
    return repaired


def scrub_dna_state_credentials() -> int:
    """عند الإقلاع: يحذف مفاتيح بيانات الاعتماد من settings_json["dna"] للشركات القائمة.

    idempotent: الشركة النظيفة تُتخطى. يُرجع عدد الشركات التي نُظّفت.
    يُعين قاموس جديد بالكامل حتى يلاحظ MutableDict التغيير في القاموس المتداخل.
    """
    from extensions import db
    from modules.tenants.models.tenant_model import Tenant

    repaired = 0
    try:
        for tenant in db.session.query(Tenant).all():
            settings = getattr(tenant, "settings_json", None)
            if not isinstance(settings, dict):
                continue
            state = settings.get("dna")
            if not isinstance(state, dict):
                continue
            clean = scrub_credentials(state)
            if clean == state:
                continue
            new_settings = dict(settings)
            new_settings["dna"] = clean
            tenant.settings_json = new_settings
            repaired += 1
        if repaired:
            db.session.commit()
    except Exception:
        db.session.rollback()
        raise
    return repaired
