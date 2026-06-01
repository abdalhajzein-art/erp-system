# core/profiles/supplier_profile.py

from typing import Dict, Any, List

def build_supplier_profile(
    dna: Dict[str, Any],
    expanded: Dict[str, Any]
) -> Dict[str, Any]:

    # KG الموردين الحقيقي
    kg = expanded.get("kg", {}) or {}

    # ------------------------------------------------------------
    # الشكل الجديد: fields + ui في الجذر
    # ------------------------------------------------------------
    fields = kg.get("fields", [])
    ui_profile = kg.get("ui", {})

    # حماية: تجاهل أي عنصر مو dict
    fields = [f for f in fields if isinstance(f, dict)]

    # هذا هو الشكل الوحيد اللي لازم يرجع
    return {
        "types": [],
        "fields": fields,
        "ui_profile": ui_profile,
        "kg": kg
    }