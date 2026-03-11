from models.items import Item


# ============================================================
# Items Report (Filtered Listing)
# ============================================================
def get_items_report(filters=None):
    filters = filters or {}

    type_filter = filters.get("type")
    behavior_filter = filters.get("behavior")
    status_filter = filters.get("status")

    query = Item.query

    # فلترة حسب النوع
    if type_filter:
        query = query.filter(Item.type == type_filter)

    # فلترة حسب السلوك
    if behavior_filter:
        query = query.filter(Item.behavior == behavior_filter)

    # فلترة حسب الحالة
    if status_filter:
        query = query.filter(Item.status == status_filter)

    items = query.order_by(Item.name.asc()).all()

    report = []
    for item in items:
        report.append({
            "id": item.id,
            "name": item.name,
            "code": item.code,
            "sku": item.sku,
            "type": item.type,
            "behavior": item.behavior,
            "base_unit": item.base_unit,
            "base_price": float(item.base_price or 0),
            "cost_price": float(item.cost_price or 0),
            "status": item.status,
        })

    return report