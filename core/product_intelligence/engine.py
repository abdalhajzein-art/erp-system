# core/product_intelligence/engine.py

"""
Product Intelligence Engine — v2.0

تحسينات رئيسية:
- استخدام normalize_name بدل normalize_text
- استخدام semantic_normalize_name لزيادة الدقة
- دمج SmartNamingEngine بشكل أعمق
- تحسين كشف التطابق الكامل
- تحسين كشف التشابه الجزئي
- تحسين ترتيب النتائج
"""

from dataclasses import dataclass
from typing import List, Optional, Dict, Any

from modules.items.models.items_model import Item
from modules.items.services.core.core_service import fuzzy_similarity

# 🔥 التطبيع الجديد
from core.product_intelligence.naming import (
    normalize_name,
    semantic_normalize_name,
    smart_naming_engine,
)


@dataclass
class ItemAnalysisResult:
    raw_name: str
    normalized_name: str
    exact_match: bool = False
    existing_item: Optional[Dict[str, Any]] = None
    similar_matches: List[Dict[str, Any]] = None
    cleaned_name: Optional[str] = None


class ProductIntelligenceEngine:
    """
    محرك فهم المنتجات — نسخة محسّنة v2.0
    """

    # ------------------------------------------------------------
    # 1) فحص التطابق الكامل (Strict Exact Match)
    # ------------------------------------------------------------
    def _find_exact_match(self, normalized_name: str):
        existing = Item.query.filter(
            Item.normalized_name == normalized_name
        ).first()

        if existing:
            return {
                "id": existing.id,
                "name": existing.name,
            }

        return None

    # ------------------------------------------------------------
    # 2) فحص التشابه الجزئي (Fuzzy + Semantic)
    # ------------------------------------------------------------
    def _find_similar(self, normalized_name: str, raw_name: str, threshold=0.88):
        items = Item.query.with_entities(
            Item.id, Item.name, Item.normalized_name
        ).all()

        results = []

        # التطبيع الدلالي للاسم المدخل
        semantic_query = semantic_normalize_name(raw_name)

        for item in items:
            if not item.normalized_name:
                continue

            # تطبيع الاسم المخزن
            norm_item = normalize_name(item.normalized_name or item.name)
            semantic_item = semantic_normalize_name(item.name)

            # تجاهل التطابق الكامل
            if norm_item == normalized_name:
                continue

            # حساب التشابه
            score_fuzzy = fuzzy_similarity(normalized_name, norm_item)
            score_semantic = fuzzy_similarity(semantic_query, semantic_item)

            score = max(score_fuzzy, score_semantic)

            if score >= threshold:
                results.append({
                    "id": item.id,
                    "name": item.name,
                    "similarity": round(score, 4),
                })

        return sorted(results, key=lambda x: x["similarity"], reverse=True)

    # ------------------------------------------------------------
    # 3) التحليل الرئيسي
    # ------------------------------------------------------------
    def analyze_item(self, name: str) -> Dict[str, Any]:
        raw_name = (name or "").strip()

        # 🔥 التطبيع الجديد
        normalized = normalize_name(raw_name)

        # 1) تطابق كامل
        exact = self._find_exact_match(normalized)

        # 2) تشابه جزئي (Fuzzy + Semantic)
        similar = self._find_similar(normalized, raw_name)

        # 3) Smart Naming Engine
        cleaned = smart_naming_engine.smart_name(raw_name)
        cleaned = cleaned if cleaned != raw_name else None

        result = ItemAnalysisResult(
            raw_name=raw_name,
            normalized_name=normalized,
            exact_match=bool(exact),
            existing_item=exact,
            similar_matches=similar,
            cleaned_name=cleaned,
        )

        return {
            "raw_name": result.raw_name,
            "normalized_name": result.normalized_name,
            "exact_match": result.exact_match,
            "existing_item": result.existing_item,
            "similar_matches": result.similar_matches,
            "cleaned_name": result.cleaned_name,
        }


# كائن جاهز للاستخدام
product_engine = ProductIntelligenceEngine()