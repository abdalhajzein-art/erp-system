# core/dna/sector_profile.py
"""
Unified DNA Sector Profile Loader (Schema v2.0).
Provides a single, reliable interface for ANY module (customers, suppliers,
items, pos, sales_orders, purchase_orders, dashboard) to consume normalized
.kg.json sector definitions without custom key guessing.
"""
import json
from functools import lru_cache
from pathlib import Path

_KG_BASE = Path(__file__).resolve().parent.parent / "knowledge_engine" / "sectors"
_INDEX_PATH = Path(__file__).resolve().parent.parent / "knowledge_engine" / "sector_index.json"


@lru_cache(maxsize=1)
def load_sector_index():
    if not _INDEX_PATH.exists():
        return {}
    return json.loads(_INDEX_PATH.read_text(encoding="utf-8"))


@lru_cache(maxsize=64)
def get_sector_profile(sector_code: str) -> dict:
    code = (sector_code or "").strip().lower()
    kg_path = _KG_BASE / f"{code}.kg.json"
    if not code or not kg_path.exists():
        return {
            "schema_version": "2.0",
            "code": code or "general",
            "meta": {"code": code or "general", "name_ar": "عام"},
            "sub_sectors": [],
            "fields": [],
            "supplier_fields": [],
            "ui": {},
            "reports": {},
            "workflows": {},
            "rules": {},
            "sector_extensions": {},
        }
    data = json.loads(kg_path.read_text(encoding="utf-8"))
    data["code"] = code
    return data


def get_module_dna_hints(sector_code: str, module_name: str) -> dict:
    """Returns tailored UI hints, extra fields, and workflow rules for any module."""
    profile = get_sector_profile(sector_code)
    mod = (module_name or "").strip().lower()
    ui = profile.get("ui") if isinstance(profile.get("ui"), dict) else {}
    return {
        "sector": profile.get("code"),
        "schema_version": profile.get("schema_version", "2.0"),
        "name_ar": (profile.get("meta") or {}).get("name_ar", profile.get("code")),
        "sub_sectors": profile.get("sub_sectors", []),
        "fields": profile.get("supplier_fields", []) if mod == "suppliers" else profile.get("fields", []),
        "ui_profile": ui.get(mod, {}) if isinstance(ui.get(mod), dict) else {},
        "rules": profile.get("rules", {}),
        "reports": profile.get("reports", {}),
        "sector_extensions": profile.get("sector_extensions", {}),
    }


_SECTOR_LABELS = {
    "restaurant": {
        "customers_label": "إجمالي الضيوف والعملاء",
        "orders_label": "طلبات المطعم والتوصيل",
        "items_title": "قوائم الطعام والأصناف",
        "items_subtitle": "إدارة الوجبات، المكونات، التسعير، والوحدات الخاصة بقطاع المطاعم.",
    },
    "pharmacy": {
        "customers_label": "إجمالي المرضى والعملاء",
        "orders_label": "المبيعات والوصفات الطبية",
        "items_title": "الأدوية والمستحضرات",
        "items_subtitle": "إدارة الأصناف الدوائية، الوحدات، والتسعير لقطاع الصيدليات.",
    },
    "healthcare": {
        "customers_label": "إجمالي المرضى",
        "orders_label": "الخدمات والفواتير الطبية",
        "items_title": "الخدمات والمستلزمات الطبية",
        "items_subtitle": "إدارة باقات العلاج، المستهلكات، والخدمات الصحية.",
    },
    "medical": {
        "customers_label": "إجمالي المرضى والمراجعين",
        "orders_label": "الطلبات والخدمات الطبية",
        "items_title": "الخدمات والمواد الطبية",
        "items_subtitle": "إدارة الأجهزة، المستهلكات، والخدمات الطبية.",
    },
    "construction": {
        "customers_label": "إجمالي العملاء والمشاريع",
        "orders_label": "عقود وأوامر التنفيذ",
        "items_title": "المواد والمعدات الإنشائية",
        "items_subtitle": "إدارة مواد البناء، البنود، ووحدات القياس الهندسية.",
    },
    "retail": {
        "customers_label": "إجمالي المتسوقين والعملاء",
        "orders_label": "مبيعات التجزئة والفواتير",
        "items_title": "المنتجات وباركود التجزئة",
        "items_subtitle": "إدارة الأصناف المعروضة، الأسعار، وتصنيفات المتجر.",
    },
    "wholesale": {
        "customers_label": "إجمالي التجار والعملاء",
        "orders_label": "طلبيات الجملة",
        "items_title": "أصناف الجملة والعبوات",
        "items_subtitle": "إدارة الكراتين، الوحدات الكبرى، وأسعار الجملة.",
    },
    "manufacturing": {
        "customers_label": "إجمالي العملاء الصناعيين",
        "orders_label": "أوامر البيع والتوريد",
        "items_title": "المواد الخام والمنتجات المصنّعة",
        "items_subtitle": "إدارة مدخلات الإنتاج، المنتجات النهائية، والوحدات.",
    },
    "automotive": {
        "customers_label": "إجمالي أصحاب المركبات",
        "orders_label": "أوامر الصيانة والمبيعات",
        "items_title": "قطع الغيار والخدمات",
        "items_subtitle": "إدارة القطع، الموديلات، وخدمات السيارات.",
    },
    "logistics": {
        "customers_label": "إجمالي عملاء الشحن",
        "orders_label": "بوالص وطلبات النقل",
        "items_title": "خدمات الشحن والتغليف",
        "items_subtitle": "إدارة تعرفة الشحن، المسارات، ومواد التغليف.",
    },
    "hospitality": {
        "customers_label": "إجمالي النزلاء والضيوف",
        "orders_label": "الحجوزات والخدمات الفندقية",
        "items_title": "الغرف والباقات والخدمات",
        "items_subtitle": "إدارة الإقامة، المرافق، والخدمات الضيافية.",
    },
    "education": {
        "customers_label": "إجمالي الطلاب وأولياء الأمور",
        "orders_label": "التسجيلات والرسوم الدراسية",
        "items_title": "البرامج والدورات والكتب",
        "items_subtitle": "إدارة المسارات التعليمية، الكورسات، والموارد.",
    },
}

_DEFAULT_LABELS = {
    "customers_label": "إجمالي العملاء",
    "orders_label": "العملاء وأوامر البيع",
    "items_title": "العناصر / المنتجات",
    "items_subtitle": "إدارة المنتجات والعناصر — بحث + فلاتر + عرض كامل.",
}


def get_tenant_sector_context(tenant) -> dict:
    """
    Returns a safe, UI-ready DNA context dict for any tenant.
    Never raises even if tenant or sector is missing.
    """
    sector_code = "general"
    sub_sector = ""
    if tenant is not None:
        settings = (getattr(tenant, "settings_json", None) or {})
        dna_cfg = settings.get("dna") if isinstance(settings.get("dna"), dict) else {}
        sector_code = (
            dna_cfg.get("sector")
            or getattr(tenant, "sector", None)
            or "general"
        )
        sector_code = str(sector_code).strip().lower() or "general"
        sub_sector = str(
            dna_cfg.get("sub_sector")
            or getattr(tenant, "sub_sector", None)
            or ""
        ).strip()

    profile = get_sector_profile(sector_code)
    meta = profile.get("meta") if isinstance(profile.get("meta"), dict) else {}
    ui = profile.get("ui") if isinstance(profile.get("ui"), dict) else {}
    idx = load_sector_index()
    idx_meta = idx.get(sector_code) if isinstance(idx, dict) and isinstance(idx.get(sector_code), dict) else {}

    name_ar = (
        idx_meta.get("name_ar")
        or meta.get("name_ar")
        or ("عام" if sector_code == "general" else sector_code)
    )
    color = ui.get("color") or idx_meta.get("color") or "#22d3ee"

    raw_groups = ui.get("groups") if isinstance(ui.get("groups"), dict) else {}
    group_labels = [
        {"key": k, "label": v}
        for k, v in raw_groups.items()
        if isinstance(v, str) and v.strip()
    ]

    sub_sectors = profile.get("sub_sectors") if isinstance(profile.get("sub_sectors"), list) else []
    sub_sector_labels = []
    sub_sector_ar = sub_sector
    for ss in sub_sectors:
        if isinstance(ss, dict):
            lbl = ss.get("label_ar") or ss.get("label") or ss.get("value") or ""
            val = ss.get("value") or ""
            if lbl:
                sub_sector_labels.append({"value": val, "label": lbl})
            if sub_sector and val == sub_sector:
                sub_sector_ar = lbl
        elif isinstance(ss, str) and ss.strip():
            sub_sector_labels.append({"value": ss, "label": ss})

    fields = profile.get("fields") if isinstance(profile.get("fields"), list) else []
    supplier_fields = profile.get("supplier_fields") if isinstance(profile.get("supplier_fields"), list) else []

    labels = dict(_DEFAULT_LABELS)
    if sector_code in _SECTOR_LABELS:
        labels.update(_SECTOR_LABELS[sector_code])

    custom_fields_count = 0
    if tenant is not None:
        settings = (getattr(tenant, "settings_json", None) or {})
        custom_labels = settings.get("custom_labels") if isinstance(settings.get("custom_labels"), dict) else {}
        for k, v in custom_labels.items():
            if k in labels and isinstance(v, str) and v.strip():
                labels[k] = v.strip()
        cf = settings.get("custom_fields") if isinstance(settings.get("custom_fields"), dict) else {}
        if isinstance(cf.get("items"), list):
            custom_fields_count = len(cf.get("items"))

    return {
        "code": sector_code,
        "name_ar": name_ar,
        "description_ar": meta.get("description_ar") or "",
        "sub_sector": sub_sector,
        "sub_sector_ar": sub_sector_ar,
        "color": color,
        "is_specialized": sector_code != "general" and (len(fields) > 0 or len(group_labels) > 0),
        "fields_count": len(fields),
        "supplier_fields_count": len(supplier_fields),
        "custom_fields_count": custom_fields_count,
        "groups": group_labels[:8],
        "sub_sectors": sub_sector_labels[:8],
        "labels": labels,
    }
