# core/profiles/item_profile.py

from typing import Dict, Any, List


def build_item_profile(
    dna: Dict[str, Any],
    expanded: Dict[str, Any]
) -> Dict[str, Any]:

    item_dna = dna.get("items", {}) or {}
    requested_types = item_dna.get("types", []) or []
    requested_fields = item_dna.get("fields", []) or []

    # 🔥 FIX: قراءة الحقول من داخل item_profile["fields"]
    item_profile = expanded.get("item_profile", {})
    raw_fields: List[Dict[str, Any]] = item_profile.get("fields", [])

    final_fields = []

    for field in raw_fields:
        name = field.get("name")
        if name in requested_fields:
            final_fields.append(field)

    return {
        "types": requested_types,
        "fields": final_fields,
        "kg": item_profile.get("kg", {})
    }