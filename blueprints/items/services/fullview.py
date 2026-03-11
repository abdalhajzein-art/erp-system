from .overview import get_item_overview
from .stats import get_item_stats
from .relations import (
    get_item_last_orders,
    get_item_suppliers,
    get_item_warehouses,
    get_item_prices,
    get_item_advanced_relations,
)


# ============================================================
# FullView — Unified Item View (v2.0)
# ============================================================
def get_item_fullview(item_id):
    """
    FullView 2.0:
    - overview: ملخص عام
    - stats: إحصائيات أساسية
    - relations: العلاقات الأساسية
    - advanced: العلاقات المتقدمة (Relations 2.0)
    """

    overview = get_item_overview(item_id)
    stats = get_item_stats(item_id)

    relations = {
        "last_orders": get_item_last_orders(item_id),
        "suppliers": get_item_suppliers(item_id),
        "warehouses": get_item_warehouses(item_id),
        "prices": get_item_prices(item_id),
    }

    advanced = get_item_advanced_relations(item_id)

    return {
        "item_id": item_id,
        "overview": overview,
        "stats": stats,
        "relations": relations,
        "advanced": advanced,
    }