# core/product_intelligence/consolidation.py

"""
Smart Consolidation Engine — v2.0

المهمة:
- كشف المنتجات المكررة (Exact)
- كشف التشابه الجزئي (Fuzzy)
- اقتراح الدمج
- تنفيذ الدمج بأمان
"""

from modules.items.models.items_model import Item
from modules.items.services.core.core_service import fuzzy_similarity
from core.product_intelligence.naming import (
    normalize_name,
    semantic_normalize_name,
)
from extensions import db


class ConsolidationEngine:

    # ------------------------------------------------------------
    # 1) كشف التكرار الكامل (بعد التطبيع الجديد)
    # ------------------------------------------------------------
    def find_exact_duplicates(self):
        items = Item.query.with_entities(
            Item.id, Item.name, Item.normalized_name
        ).all()

        groups = {}

        for item in items:
            key = normalize_name(item.normalized_name or item.name)
            groups.setdefault(key, []).append({
                "id": item.id,
                "name": item.name,
            })

        # رجّع فقط المجموعات اللي فيها أكثر من عنصر
        return {
            k: v for k, v in groups.items()
            if len(v) > 1
        }

    # ------------------------------------------------------------
    # 2) كشف التشابه الجزئي (Fuzzy + Semantic)
    # ------------------------------------------------------------
    def find_fuzzy_duplicates(self, threshold=0.88):
        items = Item.query.with_entities(
            Item.id, Item.name, Item.normalized_name
        ).all()

        results = []

        for i in range(len(items)):
            for j in range(i + 1, len(items)):
                a = items[i]
                b = items[j]

                # تطبيع إضافي لضمان الاتساق
                na = normalize_name(a.normalized_name or a.name)
                nb = normalize_name(b.normalized_name or b.name)

                if na == nb:
                    continue  # هذا تطابق كامل، مش تشابه

                # التشابه الضبابي
                score_fuzzy = fuzzy_similarity(na, nb)

                # التشابه الدلالي
                sa = semantic_normalize_name(a.name)
                sb = semantic_normalize_name(b.name)
                score_semantic = fuzzy_similarity(sa, sb)

                # أعلى نتيجة بين الطريقتين
                score = max(score_fuzzy, score_semantic)

                if score >= threshold:
                    results.append({
                        "a": {"id": a.id, "name": a.name},
                        "b": {"id": b.id, "name": b.name},
                        "similarity": round(score, 4),
                    })

        return sorted(results, key=lambda x: x["similarity"], reverse=True)

    # ------------------------------------------------------------
    # 3) دمج عنصرين
    # ------------------------------------------------------------
    def merge_items(self, master_id, duplicate_id):
        """
        ينقل كل العلاقات من duplicate → master
        ثم يحذف duplicate
        """

        if master_id == duplicate_id:
            return False

        master = Item.query.get(master_id)
        duplicate = Item.query.get(duplicate_id)

        if not master or not duplicate:
            return False

        # 🔥 نقل الحركات (Stock Movements)
        db.session.execute("""
            UPDATE stock_movement
            SET item_id = :master
            WHERE item_id = :dup
        """, {"master": master_id, "dup": duplicate_id})

        # 🔥 نقل المشتريات
        db.session.execute("""
            UPDATE purchase_order_items
            SET item_id = :master
            WHERE item_id = :dup
        """, {"master": master_id, "dup": duplicate_id})

        # 🔥 نقل المبيعات
        db.session.execute("""
            UPDATE sales_order_items
            SET item_id = :master
            WHERE item_id = :dup
        """, {"master": master_id, "dup": duplicate_id})

        # 🔥 نقل العلاقات الأخرى (إن وجدت)
        # يمكنك إضافة المزيد هنا حسب الجداول الموجودة عندك

        # 🔥 حذف العنصر المكرر
        db.session.delete(duplicate)
        db.session.commit()

        return True

    # ------------------------------------------------------------
    # 4) دمج مجموعة كاملة
    # ------------------------------------------------------------
    def merge_group(self, items_list):
        """
        items_list = [ {id, name}, {id, name}, ... ]
        أول عنصر هو master
        """
        if len(items_list) < 2:
            return 0

        master = items_list[0]["id"]
        merged_count = 0

        for item in items_list[1:]:
            if self.merge_items(master, item["id"]):
                merged_count += 1

        return merged_count


# كائن جاهز للاستخدام
consolidation_engine = ConsolidationEngine()