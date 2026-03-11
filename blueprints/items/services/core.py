from extensions import db
from models.items import Item
from sqlalchemy import func
import re


# ============================================================
# Normalization
# ============================================================
def normalize_text(text):
    if not text:
        return ""

    text = text.strip()

    # إزالة التشكيل
    text = re.sub(r"[\u0617-\u061A\u064B-\u0652]", "", text)

    # توحيد الهمزات
    text = text.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")

    # توحيد الهاء/التاء المربوطة
    text = text.replace("ة", "ه")

    # توحيد الياء/الألف المقصورة
    text = text.replace("ى", "ي")

    # إزالة المسافات المكررة
    text = re.sub(r"\s+", " ", text)

    return text.lower()


# ============================================================
# Fuzzy Similarity (Levenshtein)
# ============================================================
def fuzzy_similarity(a, b):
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
                dp[i - 1][j] + 1,      # حذف
                dp[i][j - 1] + 1,      # إضافة
                dp[i - 1][j - 1] + cost  # استبدال
            )

    distance = dp[la][lb]
    max_len = max(la, lb)
    return 1 - (distance / max_len)


# ============================================================
# Find Similar Items
# ============================================================
def find_similar_items(normalized_name, threshold=0.85):
    items = Item.query.all()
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
                "similarity": score
            })

    return results


# ============================================================
# Duplicate Check
# ============================================================
def check_duplicate_item(name):
    normalized = normalize_text(name)
    return find_similar_items(normalized, threshold=0.90)


# ============================================================
# Create
# ============================================================
def create_item(data):
    name = (data.get("name") or "").strip()
    normalized = normalize_text(name)

    item = Item(
        name=name,
        normalized_name=normalized,

        code=data.get("code"),
        sku=data.get("sku"),
        type=data.get("type"),
        status=data.get("status", "active"),
        behavior=data.get("behavior"),

        base_unit=data.get("base_unit"),
        base_price=data.get("base_price", 0),
        cost_price=data.get("cost_price", 0),

        has_weight=data.get("has_weight", False),
        has_volume=data.get("has_volume", False),
        is_expirable=data.get("is_expirable", False),
        is_batch_tracked=data.get("is_batch_tracked", False),
        is_serial_tracked=data.get("is_serial_tracked", False),
        is_composite=data.get("is_composite", False),
    )

    db.session.add(item)
    db.session.commit()

    return item.id


# ============================================================
# Update
# ============================================================
def update_item(item_id, data):
    item = Item.query.get_or_404(item_id)

    if "name" in data:
        item.name = (data["name"] or "").strip()
        item.normalized_name = normalize_text(item.name)

    # تحديث الحقول النصية والرقمية
    for field in [
        "code", "sku", "type", "status", "behavior",
        "base_unit", "base_price", "cost_price",
    ]:
        if field in data:
            setattr(item, field, data[field])

    # تحديث الحقول المنطقية
    for field in [
        "has_weight", "has_volume", "is_expirable",
        "is_batch_tracked", "is_serial_tracked", "is_composite",
    ]:
        if field in data:
            setattr(item, field, bool(data[field]))

    db.session.commit()
    return True


# ============================================================
# Get One
# ============================================================
def get_item_by_id(item_id):
    item = Item.query.get_or_404(item_id)
    return item.to_dict()


# ============================================================
# Delete
# ============================================================
def delete_item(item_id):
    item = Item.query.get_or_404(item_id)
    db.session.delete(item)
    db.session.commit()
    return True