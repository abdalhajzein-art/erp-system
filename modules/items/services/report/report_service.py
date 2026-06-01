from modules.items.models.items_model import Item
from flask_login import current_user
from extensions import db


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
# Items Report (SaaS‑Ready)
# ============================================================
def get_items_report(filters=None):
    filters = filters or {}

    type_filter = filters.get("type")
    behavior_filter = filters.get("behavior")
    status_filter = filters.get("status")

    # Base query
    query = Item.query
    query = _tenant_filter(query)

    # Filter by type
    if type_filter and type_filter != "any":
        query = query.filter(Item.type == type_filter)

    # Filter by behavior
    if behavior_filter and behavior_filter != "any":
        query = query.filter(Item.behavior == behavior_filter)

    # Filter by status
    if status_filter and status_filter != "any":
        query = query.filter(Item.status == status_filter)

    items = query.order_by(Item.name.asc()).all()

    # Unified SaaS‑Ready structure
    return [
        {
            "id": item.id,
            "name": item.name,
            "code": item.code,
            "type": item.type,
            "behavior": item.behavior,
            "base_price": float(item.base_price or 0),
            "cost_price": float(item.cost_price or 0),
            "status": item.status,
            "created_at": str(item.created_at),
            "updated_at": str(item.updated_at),
        }
        for item in items
    ]