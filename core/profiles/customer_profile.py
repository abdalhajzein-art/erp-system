# core/profiles/customer_profile.py

from typing import Dict, List, Any

def build_customer_profile(
    dna: Dict[str, Any],
    expanded: Dict[str, Any]
) -> Dict[str, Any]:

    kg = expanded.get("kg", {})

    # 1) إذا الـ KG يحتوي على customer_fields → استخدمها
    kg_customer_fields = expanded.get("customer_fields")
    if isinstance(kg_customer_fields, list):
        return {
            "types": [],
            "fields": kg_customer_fields,
            "kg": kg
        }

    # 2) fallback: إذا ما في customer_fields داخل الـ KG
    customer_dna = dna.get("customers", {}) or {}
    requested_types = customer_dna.get("types", []) or []
    requested_fields = customer_dna.get("fields", []) or []

    raw = expanded.get("customer_profile") or {}
    raw_fields = raw.get("fields", []) if isinstance(raw, dict) else []

    raw_fields = [f for f in raw_fields if isinstance(f, dict)]

    if not requested_fields:
        final_fields = raw_fields
    else:
        final_fields = [f for f in raw_fields if f.get("name") in requested_fields]

    return {
        "types": requested_types,
        "fields": final_fields,
        "kg": kg
    }