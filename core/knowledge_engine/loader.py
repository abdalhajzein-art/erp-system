# core/knowledge_engine/loader.py

import json
from pathlib import Path

# ------------------------------------------------------------
# BASE PATHS
# ------------------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent.parent  # core/
KE_DIR = BASE_DIR / "knowledge_engine"
SECTOR_INDEX_PATH = KE_DIR / "sector_index.json"


# ------------------------------------------------------------
# LOAD SECTOR INDEX
# ------------------------------------------------------------

def load_sector_index():
    if not SECTOR_INDEX_PATH.exists():
        raise FileNotFoundError(f"sector_index.json not found at {SECTOR_INDEX_PATH}")

    with open(SECTOR_INDEX_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


SECTOR_INDEX = load_sector_index()


# ------------------------------------------------------------
# LOAD CUSTOMER KG
# ------------------------------------------------------------

def _load_customer_kg(sector_code: str):
    meta = SECTOR_INDEX.get(sector_code)
    if not meta:
        return {}

    raw_path = meta.get("file")
    if not raw_path:
        return {}

    file_path = KE_DIR / raw_path
    if not file_path.exists():
        return {}

    try:
        with open(file_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


# ------------------------------------------------------------
# LOAD SUPPLIER KG
# ------------------------------------------------------------

def _load_supplier_kg(sector_code: str):
    meta = SECTOR_INDEX.get(sector_code)
    if not meta:
        return {}

    raw_path = meta.get("supplier_file")
    if not raw_path:
        return {}

    file_path = KE_DIR / raw_path
    if not file_path.exists():
        return {}

    try:
        with open(file_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


# ------------------------------------------------------------
# PUBLIC FUNCTION — LOAD KG BY MODE
# ------------------------------------------------------------

def load_sector_kg(sector_code: str, mode: str = "customer"):
    """
    mode = "customer" → load customer KG
    mode = "supplier" → load supplier KG
    """

    if mode == "supplier":
        return _load_supplier_kg(sector_code) or {}

    return _load_customer_kg(sector_code) or {}