from typing import Dict, List, Any


# ============================================================
# 🔥 AI FIELD ROUTER
# ============================================================
class AIFieldRouter:
    """
    يفصل الحقول إلى:
    - profile_fields  → للعميل / المورد (تعريفية)
    - operational_fields → لأوامر البيع / الشراء (تشغيلية)
    الاعتماد الأساسي هنا على group القادم من الـ KG.
    """

    # كل هذه الـ groups تعتبر تشغيلية (operations)
    OPERATIONS_GROUPS = [
        "sender",
        "receiver",
        "package",
        "transport",
        "customs",
        "warehouse",
        "payment",
        "timeline",
        "workflow",
        "operations",
    ]

    @classmethod
    def classify(cls, key: str, meta: Dict[str, Any]) -> str:
        """
        يحدد إذا كان الحقل profile أو operations
        بناءً على group بالدرجة الأولى.
        """
        group = (meta.get("group") or "").lower()

        if group in cls.OPERATIONS_GROUPS:
            return "operations"

        # أي شيء خارج الـ groups التشغيلية → نعتبره profile
        return "profile"

    @classmethod
    def route(cls, fields: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
        """
        يقسم full_fields إلى:
        - profile
        - operations
        """
        profile: Dict[str, Any] = {}
        operations: Dict[str, Any] = {}

        for key, meta in fields.items():
            if not isinstance(meta, dict):
                continue

            target = cls.classify(key, meta)

            if target == "operations":
                operations[key] = meta
            else:
                profile[key] = meta

        return {"profile": profile, "operations": operations}


# ============================================================
# 🔧 Normalize field types
# ============================================================
def _normalize_field_type(field: Dict[str, Any]) -> str:
    t = (field.get("type") or "text").lower()

    if t in ["string", "text", "char"]:
        return "text"
    if t in ["int", "integer", "float", "number"]:
        return "number"
    if t in ["bool", "boolean", "checkbox"]:
        return "boolean"
    if t in ["date"]:
        return "date"
    if t in ["datetime", "timestamp"]:
        return "datetime"
    if t in ["select", "choice", "dropdown"]:
        return "select"
    if t in ["textarea", "longtext"]:
        return "textarea"
    if t in ["file", "upload"]:
        return "file"
    if t in ["table"]:
        return "table"

    return "text"


# ============================================================
# 🔥 Group fields by UI groups
# ============================================================
def _group_fields(fields: List[Dict[str, Any]], kg: Dict[str, Any] = None) -> List[Dict[str, Any]]:
    groups: Dict[str, Dict[str, Any]] = {}

    ui = kg.get("ui", {}) if kg else {}
    group_names_map = ui.get("groups", {})

    for f in fields:
        if not isinstance(f, dict):
            continue

        group = f.get("group", "general")

        group_label = (
            f.get("group_label")
            or group_names_map.get(group)
            or group
        )

        options = f.get("options", [])
        if kg and "options_ref" in f:
            ref = f["options_ref"]
            if ref in kg:
                options = kg[ref]

        field_obj = {
            "name": f.get("name"),
            "label": f.get("label"),
            "label_ar": f.get("label_ar") or f.get("label"),
            "type": _normalize_field_type(f),
            "options": options,
            "placeholder": f.get("placeholder", "")
        }

        if group not in groups:
            groups[group] = {
                "group": group,
                "group_label": group_label,
                "group_label_ar": group_label,
                "fields": []
            }

        groups[group]["fields"].append(field_obj)

    return list(groups.values())


# ============================================================
# 🔥 Build Dynamic Profile (Customer/Supplier)
# ============================================================
def build_dynamic_profile(profile_fields: Dict[str, Any], kg: Dict[str, Any]):
    """
    يبني UI Profile ديناميكي بالكامل من profile_fields
    (للعميل أو المورد)
    """
    fields: List[Dict[str, Any]] = []

    for key, meta in profile_fields.items():
        if not isinstance(meta, dict):
            continue

        fields.append({
            "name": key,
            "label": meta.get("label", key),
            "label_ar": meta.get("label_ar", meta.get("label", key)),
            "type": meta.get("type", "text"),
            "group": meta.get("group", "general"),
            "options": meta.get("options", []),
            "placeholder": meta.get("placeholder", "")
        })

    return _group_fields(fields, kg)


# ============================================================
# 🔥 Build Dynamic Operations Block (Sales/Purchase)
# ============================================================
def build_dynamic_operations(operational_fields: Dict[str, Any]):
    """
    يبني بلوك ديناميكي لأمر البيع/الشراء
    من operational_fields (بعد الـ routing)
    """
    fields: List[Dict[str, Any]] = []

    for key, meta in operational_fields.items():
        if not isinstance(meta, dict):
            continue

        fields.append({
            "name": key,
            "label": meta.get("label", key),
            "label_ar": meta.get("label_ar", meta.get("label", key)),
            "type": meta.get("type", "text"),
            "group": meta.get("group", "operations"),
            "options": meta.get("options", []),
            "placeholder": meta.get("placeholder", "")
        })

    return fields


# ============================================================
# 🔥 UI Profiles (Customer + Supplier + Item)
# ============================================================
def build_ui_profiles(
    dna: Dict[str, Any],
    expanded: Dict[str, Any],
    customer_profile: Dict[str, Any],
    supplier_profile: Dict[str, Any],
    item_profile: Dict[str, Any]
) -> Dict[str, Any]:

    kg = expanded.get("kg", {})

    customer_ui = build_dynamic_profile(dna.get("profile_fields", {}), kg)
    supplier_ui = build_dynamic_profile(dna.get("profile_fields", {}), kg)
    item_ui = build_item_ui_profile(item_profile, expanded)

    return {
        "customer_ui_profile": customer_ui,
        "supplier_ui_profile": supplier_ui,
        "item_ui_profile": item_ui,
    }


# ============================================================
# 🔥 UI Profile للعميل فقط
# ============================================================
def build_customer_ui_profile(customer_profile: Dict[str, Any], expanded: Dict[str, Any]):
    kg = expanded.get("kg", {})
    return build_dynamic_profile(customer_profile.get("profile_fields", {}), kg)


# ============================================================
# 🔥 UI Profile للمورد فقط
# ============================================================
def build_supplier_ui_profile(supplier_profile: Dict[str, Any], expanded: Dict[str, Any]):
    kg = expanded.get("kg", {})
    return build_dynamic_profile(supplier_profile.get("profile_fields", {}), kg)


# ============================================================
# 🔥 UI Profile للأصناف فقط
# ============================================================
def build_item_ui_profile(item_profile: Dict[str, Any], expanded: Dict[str, Any]):
    kg = expanded.get("kg", {})
    fields = item_profile.get("fields", [])
    return _group_fields(fields, kg)