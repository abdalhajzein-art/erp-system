from datetime import datetime

from extensions import db
from modules.purchase_orders.models.purchase_order_model import (
    PurchaseOrder,
    PurchaseOrderItem,
)

from modules.inventory.services.inventory_engine.receiving_service import ReceivingService


class ReceivingError(Exception):
    pass


receiving_engine = ReceivingService()


# ------------------------------------------------------------
#  INTERNAL: CHECK IF ORDER CAN BE RECEIVED
# ------------------------------------------------------------

def _ensure_can_receive(order: PurchaseOrder):
    if order.status in ["cancelled", "received"]:
        raise ReceivingError(f"لا يمكن الاستلام، حالة الطلب: {order.status}")

    if not order.items:
        raise ReceivingError("لا يمكن الاستلام، الطلب لا يحتوي على أصناف.")

    if hasattr(order, "remaining_to_receive") and order.remaining_to_receive <= 0:
        raise ReceivingError("لا يوجد كميات متبقية للاستلام.")


# ------------------------------------------------------------
#  VALIDATE RECEIVING LINES
# ------------------------------------------------------------

def _validate_lines(order: PurchaseOrder, receiving_lines: list[dict]):
    items_by_id = {i.item_id: i for i in order.items}

    for line in receiving_lines:
        item_id = line.get("item_id")
        qty = float(line.get("qty") or 0)

        if qty <= 0:
            raise ReceivingError(f"كمية الاستلام للصنف {item_id} يجب أن تكون > 0.")

        po_item = items_by_id.get(item_id)
        if not po_item:
            raise ReceivingError(f"الصنف {item_id} غير موجود في الطلب.")

        if hasattr(po_item, "remaining_qty") and qty > po_item.remaining_qty:
            raise ReceivingError(
                f"لا يمكن استلام {qty} من الصنف {item_id}. المتبقي: {po_item.remaining_qty}."
            )


# ------------------------------------------------------------
#  APPLY RECEIVING
# ------------------------------------------------------------

def _apply_receiving(order: PurchaseOrder, receiving_lines: list[dict]):
    items_by_id = {i.item_id: i for i in order.items}

    for line in receiving_lines:
        item_id = line["item_id"]
        qty = float(line["qty"])
        po_item = items_by_id[item_id]

        po_item.received_qty = (po_item.received_qty or 0) + qty


# ------------------------------------------------------------
#  UPDATE STATUS
# ------------------------------------------------------------

def _update_status(order: PurchaseOrder):
    if hasattr(order, "remaining_to_receive") and order.remaining_to_receive <= 0:
        order.status = "received"
    elif hasattr(order, "received_sum") and order.received_sum > 0:
        order.status = "partial"
    else:
        order.status = "approved"


# ------------------------------------------------------------
#  CREATE RECEIVING (BRIDGE)
# ------------------------------------------------------------

def create_receiving(purchase_order_id: int, receiving_lines: list[dict]):
    order: PurchaseOrder = PurchaseOrder.query.get(purchase_order_id)
    if not order:
        raise ReceivingError(f"PurchaseOrder #{purchase_order_id} غير موجود.")

    _ensure_can_receive(order)
    _validate_lines(order, receiving_lines)

    # تنفيذ IN في المخزون
    try:
        receiving_result = receiving_engine.commit_receiving(
            order_id=order.id,
            warehouse_id=order.warehouse_id,
            items=receiving_lines
        )
    except Exception as e:
        raise ReceivingError(f"فشل تنفيذ الاستلام في المخزون: {e}")

    # تحديث كميات الطلب
    _apply_receiving(order, receiving_lines)
    _update_status(order)

    order.updated_at = datetime.utcnow()
    db.session.add(order)
    db.session.commit()

    # 🔗 الربط المحاسبي — قيد تلقائي عند الاستلام (المخزون / الموردون)
    # محمي بـ try/except حتى لا يتعطل الاستلام مهما حدث في المحاسبة
    try:
        from modules.accounting.services.posting_service import post_purchase_receiving_journal
        post_purchase_receiving_journal(purchase_order_id)
    except Exception as e:
        print(f"⚠ تعذر ترحيل قيد استلام أمر الشراء رقم {purchase_order_id}: {e}")

    return {
        "receiving": receiving_result,
        "order": order.to_dict(),
        "received_sum": getattr(order, "received_sum", None),
        "remaining_to_receive": getattr(order, "remaining_to_receive", None),
        "status": order.status,
    }