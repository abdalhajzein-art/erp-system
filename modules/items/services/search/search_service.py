from sqlalchemy import or_
from flask_login import current_user

from modules.items.models.items_model import Item
from core.product_intelligence.naming import (
    normalize_name,
    semantic_normalize_name,
)

from modules.items.services.overview.overview_service import get_item_overview


# ============================================================
# Tenant Helper
# ============================================================
def _tenant_filter(query):
    try:
        tenant_id = current_user.tenant_id
        return query.filter(Item.tenant_id == tenant_id)
    except Exception:
        return query


# ============================================================
# Autocomplete (Top 10) — SaaS‑Ready
# ============================================================
def autocomplete_items(query: str, limit: int = 10):
    if not query:
        return []

    raw = query.strip()
    if not raw:
        return []

    normalized = normalize_name(raw)
    semantic = semantic_normalize_name(raw)

    q = (
        Item.query
        .filter(Item.status.in_(["active", "draft"]))
        .filter(
            or_(
                Item.name.ilike(f"%{raw}%"),
                Item.name.ilike(f"%{normalized}%"),
                Item.name.ilike(f"%{semantic}%"),
                Item.normalized_name.ilike(f"%{raw}%"),
                Item.normalized_name.ilike(f"%{normalized}%"),
                Item.normalized_name.ilike(f"%{semantic}%"),
            )
        )
        .order_by(Item.name.asc())
        .limit(limit)
    )

    q = _tenant_filter(q)
    items = q.all()

    return [
        {
            "id": i.id,
            "name": i.name or "",
            "code": i.code or "",
            "price": float(i.base_price or 0),
        }
        for i in items
    ]


# ============================================================
# Pagination Helper (SaaS‑Ready)
# ============================================================
def paginate(query, page: int, page_size: int):
    query = _tenant_filter(query)

    total = query.count()

    items = (
        query
        .order_by(Item.name.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    safe_items = []
    for i in items:
        overview = get_item_overview(i.id)
        if overview:
            safe_items.append(overview)

    return {
        "items": safe_items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "has_next": (page * page_size) < total,
    }


# ============================================================
# Normalized Search (Full) — SaaS‑Ready
# ============================================================
def normalized_search_items(query: str | None, page: int = 1, page_size: int = 100):
    base = Item.query.filter(Item.status.in_(["active", "draft"]))
    base = _tenant_filter(base)

    if not query:
        return paginate(base, page, page_size)

    raw = query.strip()
    if not raw:
        return paginate(base, page, page_size)

    normalized = normalize_name(raw)
    semantic = semantic_normalize_name(raw)

    q = base.filter(
        or_(
            Item.name.ilike(f"%{raw}%"),
            Item.normalized_name.ilike(f"%{normalized}%"),
            Item.normalized_name.ilike(f"%{semantic}%"),
        )
    )

    return paginate(q, page, page_size)


# ============================================================
# Unified Search (Paginated) — SaaS‑Ready
# ============================================================
def search_items_paginated(
    query: str | None = None,
    type_filter: str | None = None,
    behavior_filter: str | None = None,
    page: int = 1,
    page_size: int = 100,
):
    q = Item.query.filter(Item.status.in_(["active", "draft"]))
    q = _tenant_filter(q)

    if query:
        raw = query.strip()
        if raw:
            normalized = normalize_name(raw)
            semantic = semantic_normalize_name(raw)

            q = q.filter(
                or_(
                    Item.name.ilike(f"%{raw}%"),
                    Item.normalized_name.ilike(f"%{normalized}%"),
                    Item.normalized_name.ilike(f"%{semantic}%"),
                )
            )

    if type_filter and type_filter != "any":
        q = q.filter(Item.type == type_filter)

    if behavior_filter and behavior_filter != "any":
        q = q.filter(Item.behavior == behavior_filter)

    return paginate(q, page, page_size)


# ============================================================
# Search with Filters (Legacy Wrapper) — SaaS‑Ready
# ============================================================
def search_items(
    query: str | None = None,
    type_filter: str | None = None,
    behavior_filter: str | None = None,
    page: int = 1,
    page_size: int = 100,
):
    return search_items_paginated(
        query=query,
        type_filter=type_filter,
        behavior_filter=behavior_filter,
        page=page,
        page_size=page_size,
    )


# ============================================================
# List All Items (Paginated) — SaaS‑Ready
# ============================================================
def list_all_items(page: int = 1, page_size: int = 100):
    q = Item.query.filter(Item.status.in_(["active", "draft"]))
    q = _tenant_filter(q)
    return paginate(q, page, page_size)