# ------------------------------------------------------------
#  EXPORT ALL SERVICES (Unified Interface)
# ------------------------------------------------------------

from .core_service import (
    create_purchase_order,
    update_purchase_order,
    delete_purchase_order,
    add_item_to_purchase_order,      # ✔ صحيح
    update_purchase_order_item,      # ✔ صحيح
    delete_purchase_order_item,      # ✔ صحيح
)

from .totals_service import (
    recalc_totals,
    generate_po_number,
)

from .search_service import (
    list_purchase_orders,
)

# لم يعد هناك receive_purchase_order في receiving_service الجديد
# from .receiving_service import (
#     receive_purchase_order,
# )

from .workflow_service import (
    approve_purchase_order,          # ✔ اسم صحيح
    cancel_purchase_order,           # ✔ اسم صحيح
    receive_purchase_order,          # ✔ اسم صحيح
)

from .fullview_service import (
    get_purchase_order_details,
    get_purchase_order_extra,
    get_purchase_order_stats,
    get_purchase_order_fullview,
)

from .report_service import (
    report_purchases,
    get_warehouse_purchase_data,
)