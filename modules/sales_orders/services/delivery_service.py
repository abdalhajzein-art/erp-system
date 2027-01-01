from datetime import datetime
from extensions import db

from modules.sales_orders.models.sales_orders_model import (
    SalesOrder,
    SalesOrderItem,
    STATUS_APPROVED,
    STATUS_PARTIAL,
    STATUS_SHIPPED,
    STATUS_CANCELLED,
)

from modules.sales_orders.models.sales_order_timeline import SalesOrderTimeline
from modules.shipments.services.shipments_service import ShipmentService


class DeliveryError(Exception):
    pass


# ============================================================
#   VALIDATION HELPERS
# ============================================================

def _ensure_can_ship(order: SalesOrder):
    if order.status in [STATUS_CANCELLED, STATUS_SHIPPED]:
        raise DeliveryError(f"لا يمكن الشحن، حالة الطلب: {order.status}")

    if not order.items:
        raise DeliveryError("لا يمكن الشحن، الطلب لا يحتوي على أصناف.")

    if order.remaining_to_ship <= 0:
        raise DeliveryError("لا يوجد كميات متبقية للشحن.")


def _validate_lines(order: SalesOrder, shipment_lines: list[dict]):
    items_by_id = {i.item_id: i for i in order.items}

    for line in shipment_lines:
        item_id = line.get("item_id")
        qty = float(line.get("qty") or line.get("quantity") or 0)

        if qty <= 0:
            raise DeliveryError(f"كمية الشحن للصنف {item_id} يجب أن تكون > 0.")

        so_item = items_by_id.get(item_id)
        if not so_item:
            raise DeliveryError(f"الصنف {item_id} غير موجود في الطلب.")

        if qty > so_item.remaining_qty:
            raise DeliveryError(
                f"لا يمكن شحن {qty} من الصنف {item_id}. المتبقي: {so_item.remaining_qty}."
            )


# ============================================================
#   INTERNAL: APPLY SHIPMENT TO SO ITEMS
# ============================================================

def _apply_shipment(order: SalesOrder, shipment_lines: list[dict]):
    items_by_id = {i.item_id: i for i in order.items}

    for line in shipment_lines:
        item_id = line["item_id"]
        qty = float(line.get("qty") or line.get("quantity") or 0)
        so_item = items_by_id[item_id]

        so_item.shipped_qty = (so_item.shipped_qty or 0) + qty


def _update_status(order: SalesOrder):
    if order.remaining_to_ship <= 0:
        order.status = STATUS_SHIPPED
    elif order.shipped_sum > 0:
        order.status = STATUS_PARTIAL
    else:
        order.status = STATUS_APPROVED


def _add_timeline_for_shipment(order: SalesOrder, shipment_lines: list[dict]):
    for line in shipment_lines:
        item_id = line["item_id"]
        qty = float(line.get("qty") or line.get("quantity") or 0)

        SalesOrderTimeline.add_event(
            order_id=order.id,
            action="SHIPMENT",
            note=f"تم شحن {qty} من الصنف {item_id}",
            tags="shipment"
        )

    if order.status == STATUS_PARTIAL:
        SalesOrderTimeline.add_event(
            order_id=order.id,
            action="PARTIAL_SHIPMENT",
            note="تم شحن جزء من الطلب",
            tags="shipment,partial"
        )

    if order.status == STATUS_SHIPPED:
        SalesOrderTimeline.add_event(
            order_id=order.id,
            action="FULLY_SHIPPED",
            note="تم شحن الطلب بالكامل",
            tags="shipment,complete"
        )


# ============================================================
#   PUBLIC API — CREATE DELIVERY (Unified with ShipmentService)
# ============================================================

def create_delivery(sales_order_id: int, shipment_lines: list[dict]):
    """
    نسخة جديدة متوافقة مع ShipmentService الرسمي.
    """

    order: SalesOrder = SalesOrder.query.get(sales_order_id)
    if not order:
        raise DeliveryError(f"SalesOrder #{sales_order_id} غير موجود.")

    # 1) تحقق من إمكانية الشحن
    _ensure_can_ship(order)

    # 2) تحقق من الكميات
    _validate_lines(order, shipment_lines)

    # 3) إنشاء مستند شحن رسمي
    try:
        shipment_header = ShipmentService.create_shipment(
            customer_id=order.customer_id,
            warehouse_id=order.warehouse_id,
            tenant_id=order.tenant_id,
            note=f"Delivery for SO #{order.id}",
        )
    except Exception as e:
        raise DeliveryError(f"فشل إنشاء مستند الشحن: {e}")

    # 4) تجهيز سطور الشحن (🔥 الآن مع sales_order_item_id)
    lines_payload = []
    for line in shipment_lines:
        qty = float(line.get("qty") or line.get("quantity") or 0)

        so_item = next(
            (it for it in order.items if it.item_id == line["item_id"]),
            None
        )

        lines_payload.append({
            "item_id": line["item_id"],
            "quantity": qty,
            "unit": None,
            "unit_price": so_item.unit_price if so_item else 0,
            "sales_order_item_id": so_item.id if so_item else None,   # 🔥 أهم سطر
        })

    # 5) إضافة السطور
    try:
        ShipmentService.add_lines(shipment_header.id, lines_payload)
    except Exception as e:
        raise DeliveryError(f"فشل إضافة سطور الشحن: {e}")

    # 6) تأكيد الشحن (OUT)
    try:
        ShipmentService.confirm_shipment(shipment_header.id)
    except Exception as e:
        raise DeliveryError(f"فشل تأكيد الشحنة: {e}")

    # 7) تحديث كميات أمر البيع
    _apply_shipment(order, shipment_lines)

    # 8) تحديث حالة الطلب
    _update_status(order)

    order.updated_at = datetime.utcnow()
    db.session.commit()

    # 9) تسجيل الأحداث
    _add_timeline_for_shipment(order, shipment_lines)
    db.session.commit()

    # 10) إرجاع نتيجة نظيفة
    return {
        "shipment_id": shipment_header.id,
        "order": order.to_dict(),
        "shipped_sum": order.shipped_sum,
        "remaining_to_ship": order.remaining_to_ship,
        "status": order.status,
    }