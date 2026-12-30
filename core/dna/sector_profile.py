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
