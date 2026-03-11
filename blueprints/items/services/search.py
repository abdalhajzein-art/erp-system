from models.items import Item
from sqlalchemy import or_
from .core import normalize_text


# ============================================================
# Autocomplete (Top 10)
# ============================================================
def autocomplete_items(query, limit=10):
    if not query:
        return []

    normalized = normalize_text(query)

    items = (
        Item.query
        .filter(Item.normalized_name.ilike(f"%{normalized}%"))
        .order_by(Item.name.asc())
        .limit(limit)
        .all()
    )

    return [{"id": i.id, "name": i.name} for i in items]


# ============================================================
# Normalized Search (Full)
# ============================================================
def normalized_search_items(query):
    if not query:
        return []

    normalized = normalize_text(query)

    items = (
        Item.query
        .filter(Item.normalized_name.ilike(f"%{normalized}%"))
        .order_by(Item.name.asc())
        .all()
    )

    return [i.to_dict() for i in items]


# ============================================================
# Search with Filters
# ============================================================
def search_items(query=None, type_filter=None, behavior_filter=None):
    q = Item.query

    if query:
        normalized = normalize_text(query)
        q = q.filter(Item.normalized_name.ilike(f"%{normalized}%"))

    if type_filter and type_filter != "any":
        q = q.filter(Item.type == type_filter)

    if behavior_filter and behavior_filter != "any":
        q = q.filter(Item.behavior == behavior_filter)

    items = q.order_by(Item.name.asc()).all()
    return [i.to_dict() for i in items]


# ============================================================
# List All Items
# ============================================================
def list_all_items():
    items = Item.query.order_by(Item.name.asc()).all()
    return [i.to_dict() for i in items]