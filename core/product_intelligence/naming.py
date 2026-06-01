# core/product_intelligence/naming.py

"""
Smart Naming & Normalization Engine — v2.0

المهمة (على مستويين):

1) محرك تطبيع عام للأسماء (Canonical Normalization)
   - تطبيع الأرقام (عربي/إنجليزي)
   - تطبيع الحروف العربية (أ/إ/آ → ا ، ى → ي ، ة → ه أو تبقى حسب السياسة)
   - إزالة التشكيل والكشيدة
   - تنظيف الرموز غير المهمة
   - توحيد المسافات
   - إنتاج normalized_name ثابت للاستخدام في:
        - منع التكرار
        - البحث
        - المطابقة

2) محرك Smart Naming خاص بالمنتجات (اختياري)
   - استخراج الحجم
   - استخراج الوحدة
   - تنظيف الاسم
   - ترتيب الكلمات
   - إنتاج اسم عرض احترافي (display_name)
"""

import re
from typing import Optional

try:
    from modules.items.services.core import normalize_text as legacy_normalize_text
except Exception:
    legacy_normalize_text = None


# ============================================================
# 1) Canonical Normalization
# ============================================================

ARABIC_DIACRITICS_PATTERN = re.compile(
    r"[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED]"
)
KASHIDA_PATTERN = re.compile(r"\u0640")

ARABIC_DIGITS = "٠١٢٣٤٥٦٧٨٩"
ENGLISH_DIGITS = "0123456789"
DIGIT_TRANS = str.maketrans(ARABIC_DIGITS, ENGLISH_DIGITS)

ARABIC_LETTER_MAP = str.maketrans(
    {
        "أ": "ا",
        "إ": "ا",
        "آ": "ا",
        "ى": "ي",
        "ة": "ه",
    }
)

SYMBOLS_TO_SPACE_PATTERN = re.compile(r"[^\w\s\u0600-\u06FF]")
MULTI_SPACE_PATTERN = re.compile(r"\s+")


def normalize_numbers(text: str) -> str:
    if not text:
        return ""
    return text.translate(DIGIT_TRANS)


def normalize_arabic_letters(text: str) -> str:
    if not text:
        return ""
    return text.translate(ARABIC_LETTER_MAP)


def strip_diacritics(text: str) -> str:
    if not text:
        return ""
    text = ARABIC_DIACRITICS_PATTERN.sub("", text)
    text = KASHIDA_PATTERN.sub("", text)
    return text


def clean_symbols(text: str) -> str:
    if not text:
        return ""
    return SYMBOLS_TO_SPACE_PATTERN.sub(" ", text)


def normalize_spaces(text: str) -> str:
    if not text:
        return ""
    return MULTI_SPACE_PATTERN.sub(" ", text).strip()


def normalize_name(raw_name: str) -> str:
    if not raw_name:
        return ""

    name = str(raw_name).lower()
    name = normalize_numbers(name)
    name = normalize_arabic_letters(name)
    name = strip_diacritics(name)
    name = clean_symbols(name)
    name = normalize_spaces(name)

    return name


def semantic_normalize_name(raw_name: str) -> str:
    return normalize_name(raw_name)


# ============================================================
# 2) Smart Naming Engine
# ============================================================

class SmartNamingEngine:
    """
    Smart Naming Engine v2.0
    - تنظيف الاسم
    - استخراج الحجم والوحدة
    - ترتيب الكلمات
    - إنتاج Display Name
    """

    def normalize_numbers(self, text: str) -> str:
        return normalize_numbers(text)

    def extract_size(self, text: str) -> Optional[str]:
        text = self.normalize_numbers(text)
        match = re.search(r"(\d+(\.\d+)?)", text)
        return match.group(1) if match else None

    def extract_unit(self, text: str) -> Optional[str]:
        text = text.lower()

        unit_map = {
            "مل": "ml",
            "ملل": "ml",
            "مللي": "ml",
            "ml": "ml",
            "مليلتر": "ml",
            "لتر": "l",
            "lt": "l",
            "l": "l",
            "جرام": "g",
            "غرام": "g",
            "g": "g",
            "kg": "kg",
            "كيلو": "kg",
        }

        for k, v in unit_map.items():
            if k in text:
                return v

        return None

    def clean_name(self, text: str) -> str:
        text = clean_symbols(text)
        text = normalize_spaces(text)
        return text

    def reorder(self, name: str, size: Optional[str], unit: Optional[str]) -> str:
        parts = []

        base = name.strip()
        if base:
            parts.append(base)

        if size and unit:
            parts.append(f"{size}{unit}")
        elif size:
            parts.append(size)

        return " ".join(parts)

    def smart_name(self, raw_name: str) -> str:
        if not raw_name:
            return raw_name

        name = self.normalize_numbers(raw_name)

        size = self.extract_size(name)
        unit = self.extract_unit(name)

        cleaned = self.clean_name(name)

        if size:
            cleaned = re.sub(rf"\b{re.escape(size)}\b", " ", cleaned)
        if unit:
            cleaned = cleaned.replace(unit, " ")

        cleaned = normalize_spaces(cleaned)

        final_name = self.reorder(cleaned, size, unit)

        return final_name.strip() if final_name else raw_name


# كائن جاهز للاستخدام
smart_naming_engine = SmartNamingEngine()

# ============================================================
# 3) Smart Identity Engine — Item Identity Signature (IIS)
# ============================================================

import hashlib
import json


class IdentityEngine:
    """
    Smart Identity Engine v1.0
    - توليد بصمة هوية كاملة للعنصر
    - تستخدم لمنع التطابق التام 100%
    - تعتمد على:
        * normalized_name
        * cleaned_name
        * semantic_name
        * behavior
        * attributes
        * units
        * dimensions
        * flags
        * prices
    """

    def _stable_json(self, data) -> str:
        """تحويل أي dict إلى JSON ثابت (نفس الترتيب دائماً)."""
        return json.dumps(data, ensure_ascii=False, sort_keys=True)

    def _hash(self, text: str) -> str:
        """إنتاج SHA256 ثابت."""
        return hashlib.sha256(text.encode("utf-8")).hexdigest()

    # -----------------------------
    # Normalizers
    # -----------------------------

    def normalize_name(self, name: str) -> str:
        return normalize_name(name)

    def normalize_semantic(self, name: str) -> str:
        return semantic_normalize_name(name)

    def normalize_cleaned(self, name: str) -> str:
        return smart_naming_engine.smart_name(name)

    def normalize_behavior(self, behavior: str) -> str:
        return (behavior or "").strip().lower()

    def normalize_attributes(self, attrs: list) -> list:
        """ترتيب attributes بشكل ثابت."""
        normalized = []
        for a in attrs or []:
            normalized.append({
                "key": normalize_name(a.get("key", "")),
                "value": normalize_name(a.get("value", "")),
                "type": (a.get("type") or "").lower()
            })
        return sorted(normalized, key=lambda x: (x["key"], x["value"], x["type"]))

    def normalize_units(self, units: list) -> list:
        normalized = []
        for u in units or []:
            normalized.append({
                "name": normalize_name(u.get("name", "")),
                "factor": float(u.get("factor") or 0),
                "is_base": bool(u.get("is_base"))
            })
        return sorted(normalized, key=lambda x: (x["name"], x["factor"], x["is_base"]))

    def normalize_dimensions(self, dims: dict) -> dict:
        return {
            "length": float(dims.get("length") or 0),
            "width": float(dims.get("width") or 0),
            "height": float(dims.get("height") or 0),
            "net_weight": float(dims.get("net_weight") or 0),
            "gross_weight": float(dims.get("gross_weight") or 0),
            "volume": float(dims.get("volume") or 0),
        }

    def normalize_flags(self, item: dict) -> dict:
        return {
            "is_expirable": bool(item.get("is_expirable")),
            "is_batch_tracked": bool(item.get("is_batch_tracked")),
            "is_serial_tracked": bool(item.get("is_serial_tracked")),
            "is_composite": bool(item.get("is_composite")),
            "has_weight": bool(item.get("has_weight")),
            "has_volume": bool(item.get("has_volume")),
        }

    # -----------------------------
    # Main Identity Generator
    # -----------------------------

    def generate_identity_signature(self, item: dict) -> str:
        """
        توليد بصمة الهوية الكاملة للعنصر.
        """
        data = {
            "normalized_name": self.normalize_name(item.get("name", "")),
            "semantic_name": self.normalize_semantic(item.get("name", "")),
            "cleaned_name": self.normalize_cleaned(item.get("name", "")),
            "behavior": self.normalize_behavior(item.get("behavior", "")),
            "attributes": self.normalize_attributes(item.get("attributes", [])),
            "units": self.normalize_units(item.get("units", [])),
            "dimensions": self.normalize_dimensions(item),
            "flags": self.normalize_flags(item),
            "base_price": float(item.get("base_price") or 0),
            "cost_price": float(item.get("cost_price") or 0),
        }

        stable = self._stable_json(data)
        return self._hash(stable)


# كائن جاهز للاستخدام
identity_engine = IdentityEngine()