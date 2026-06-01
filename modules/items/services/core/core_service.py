from modules.items.models.items_model import Item
from core.product_intelligence.naming import (
    normalize_name,
    semantic_normalize_name,
)


# ============================================================
# Normalization
# ============================================================

def normalize_text(text):
    """
    تطبيع قياسي للاسم لاستخدامه في البحث ومنع التكرار.
    هذه دالة "واجهة" قديمة، الآن تعتمد على محرك التطبيع الجديد.
    """
    if not text:
        return ""
    return normalize_name(str(text))


# ============================================================
# Fuzzy Similarity (Levenshtein)
# ============================================================

def fuzzy_similarity(a, b):
    """Compute normalized Levenshtein similarity between two strings."""
    if not a or not b:
        return 0

    a, b = a.lower(), b.lower()
    la, lb = len(a), len(b)

    dp = [[0] * (lb + 1) for _ in range(la + 1)]

    for i in range(la + 1):
        dp[i][0] = i
    for j in range(lb + 1):
        dp[0][j] = j

    for i in range(1, la + 1):
        for j in range(1, lb + 1):
            cost = 0 if a[i - 1] == b[j - 1] else 1
            dp[i][j] = min(
                dp[i - 1][j] + 1,        # deletion
                dp[i][j - 1] + 1,        # insertion
                dp[i - 1][j - 1] + cost  # substitution
            )

    distance = dp[la][lb]
    max_len = max(la, lb)
    return 1 - (distance / max_len)


# ============================================================
# Find Similar Items
# ============================================================

def find_similar_items(normalized_name, threshold=0.85):
    """
    إرجاع الأصناف ذات تشابه ضبابي أعلى من العتبة.
    المتوقّع أن normalized_name قادم من normalize_name / normalize_text.
    """
    if not normalized_name:
        return []

    items = Item.query.with_entities(
        Item.id, Item.name, Item.normalized_name
    ).all()

    results = []

    for item in items:
        if not item.normalized_name:
            continue

        score = fuzzy_similarity(normalized_name, item.normalized_name)
        if score >= threshold:
            results.append({
                "id": item.id,
                "name": item.name,
                "normalized_name": item.normalized_name,
                "similarity": score,
            })

    results.sort(key=lambda x: x["similarity"], reverse=True)
    return results


# ============================================================
# Duplicate Check
# ============================================================

def check_duplicate_item(name):
    """
    فحص تكرار/تشابه اسم صنف:
    - يطبّع الاسم باستخدام محرك التطبيع الجديد
    - يستخدم fuzzy similarity على normalized_name
    """
    if not name:
        return []

    normalized = normalize_name(name)
    return find_similar_items(normalized, threshold=0.90)