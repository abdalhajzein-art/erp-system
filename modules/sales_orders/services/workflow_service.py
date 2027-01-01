from datetime import datetime
from enum import Enum

from flask_login import current_user
from extensions import db

from modules.sales_orders.models.sales_orders_model import (
    SalesOrder,
)
from modules.sales_orders.models.sales_order_timeline import SalesOrderTimeline
from modules.sales_orders.services.approval_chain_service import (
    create_approval_chain_for_sales_order,
)

# محرك المخزون (RSV / URS / OUT)
from modules.inventory.services.core.operations_coordinator import OperationsCoordinator
from modules.inventory.services.inventory_engine.errors import InventoryErrors

# مستندات الشحن
from modules.shipments.services.shipments_service import ShipmentService

# نظام الإشعارات
from modules.notifications.services.notifications_service import notify


# ============================================================
#   ENUM — SALES ORDER STATUS
# ============================================================

class SOStatus(Enum):
    DRAFT = "draft"
    SUBMITTED = "submitted"
    APPROVED = "approved"
    PARTIAL = "partial"
    SHIPPED = "shipped"
    REJECTED = "rejected"
    CANCELLED = "cancelled"
    CLOSED = "closed"


# ============================================================
#   HELPERS — TIMELINE (SaaS Ready)
# ============================================================

def _add_timeline(order: SalesOrder, action: str, note: str = None,
                  user_id=None, before_status=None, after_status=None):

    tl = SalesOrderTimeline(
        tenant_id=order.tenant_id,        # 🔥 أهم سطر
        sales_order_id=order.id,
        action=action,
        note=note,
        user_id=user_id,
        before_status=before_status,
        after_status=after_status,
    )

    db.session.add(tl)


# ============================================================
#   SUBMIT SALES ORDER (WORKFLOW START)
# ============================================================

def submit_sales_order(order_id: int):
    order = SalesOrder.query.get_or_404(order_id)

    if order.status != SOStatus.DRAFT.value:
        return {"ok": False, "error": "لا يمكن إرسال هذا الطلب للاعتماد في حالته الحالية"}

    if not order.items or len(order.items) == 0:
        return {"ok": False, "error": "لا يمكن إرسال طلب بدون أصناف"}

    # ============================================================
    #   🔵 SOFT CHECK — فحص توفر الكميات قبل الإرسال (بدون حجز)
    # ============================================================

    from modules.inventory.models.inventory_model import InventoryItem

    for it in order.items:
        qty_required = float(it.quantity or 0)
        if qty_required <= 0:
            continue

        item = InventoryItem.query.filter_by(
            item_id=it.item_id,
            warehouse_id=order.warehouse_id,
            tenant_id=order.tenant_id,
        ).first()

        available = item.available if item else 0
        available_str = f"{available:,.15g}"

        if qty_required > available:
            return {
                "ok": False,
                "error": f"لا يمكن إرسال الطلب لأن الكمية المطلوبة للصنف ({it.item.name}) "
                         f"تتجاوز الكمية المتاحة ({available_str})"
            }

    # ============================================================
    #   🔵 إذا وصلنا هنا → الكميات كافية → نسمح بالـ SUBMIT
    # ============================================================

    before = order.status

    order.status = SOStatus.SUBMITTED.value
    order.status_sub = "submitted"
    order.approval_status = "pending"
    order.submitted_at = datetime.utcnow()
    order.submitted_by_id = getattr(current_user, "id", None)

    from modules.sales_orders.models.sales_order_approval_model import SalesOrderApproval
    SalesOrderApproval.query.filter_by(sales_order_id=order.id).delete()
    create_approval_chain_for_sales_order(order.id)

    _add_timeline(
        order,
        action="submitted_for_approval",
        note="تم إرسال أمر البيع للاعتماد (Manager → Finance → Owner)",
        user_id=getattr(current_user, "id", None),
        before_status=before,
        after_status=order.status,
    )

    notify("submit_so", order)

    db.session.commit()
    return {"ok": True}

# ============================================================
#   FINAL APPROVAL (ADMIN + RESERVATION)
#   يُستدعى بعد اكتمال سلسلة الاعتماد
# ============================================================

def approve_sales_order(order_id: int):
    order = SalesOrder.query.get_or_404(order_id)

    # لا يمكن اعتماد طلب غير مُرسل
    if order.status != SOStatus.SUBMITTED.value or order.approval_status != "pending":
        return {"ok": False, "error": "لا يمكن اعتماد هذا الطلب في حالته الحالية"}

    # تجهيز خطوط الحجز
    reservation_lines = [
        {"item_id": it.item_id, "qty": float(it.quantity or 0)}
        for it in order.items
        if float(it.quantity or 0) > 0
    ]

    if not reservation_lines:
        return {"ok": False, "error": "لا يمكن اعتماد طلب بدون أصناف"}

    try:
        # حجز المخزون (RSV)
        for line in reservation_lines:
            OperationsCoordinator.apply_rsv(
                item_id=line["item_id"],
                warehouse_id=order.warehouse_id,
                qty=line["qty"],
                ref_type="SO",
                ref_id=order.id,
                tenant_id=order.tenant_id,   # 🔥 أهم سطر
            )

    except ValueError as e:
        db.session.rollback()
        msg = str(e)

        if msg == InventoryErrors.RESERVATION_EXCEEDS_AVAILABLE:
            return {
                "ok": False,
                "error": "لا يمكن اعتماد أمر البيع لأن الكمية المطلوبة تتجاوز الكمية المتاحة في المخزون",
            }

        return {"ok": False, "error": msg}

    # تحديث الحالة
    before = order.status

    order.status = SOStatus.APPROVED.value
    order.status_sub = "approved"
    order.approval_status = "approved"
    order.updated_at = datetime.utcnow()

    # تسجيل في الـ timeline
    _add_timeline(
        order,
        action="order_approved",
        note="تم اعتماد أمر البيع بعد اكتمال سلسلة الاعتماد وحجز المخزون",
        user_id=getattr(current_user, "id", None),
        before_status=before,
        after_status=order.status,
    )

    notify("approve_so", order)

    db.session.commit()

    # 🔗 الربط المحاسبي — قيد إيراد تلقائي (العملاء / إيرادات المبيعات)
    # محمي بـ try/except حتى لا يتعطل اعتماد البيع مهما حدث في المحاسبة
    try:
        from modules.accounting.services.posting_service import post_sales_order_journal
        post_sales_order_journal(order_id)
    except Exception as e:
        print(f"⚠ تعذر ترحيل قيد إيراد أمر البيع رقم {order_id}: {e}")

    return {"ok": True}


# ============================================================
#   REJECT SALES ORDER
# ============================================================

def reject_sales_order(order_id: int, reason: str):
    order = SalesOrder.query.get_or_404(order_id)

    if order.status not in [SOStatus.SUBMITTED.value, SOStatus.APPROVED.value]:
        return {"ok": False, "error": "لا يمكن رفض هذا الطلب في حالته الحالية"}

    before = order.status

    order.status = SOStatus.REJECTED.value
    order.status_sub = "rejected"
    order.approval_status = "rejected"
    order.rejected_at = datetime.utcnow()
    order.rejected_by_id = getattr(current_user, "id", None)
    order.rejection_reason = reason

    _add_timeline(
        order,
        action="order_rejected",
        note=reason or "تم رفض أمر البيع",
        user_id=getattr(current_user, "id", None),
        before_status=before,
        after_status=order.status,
    )

    notify("reject_so", order)

    db.session.commit()
    return {"ok": True}


# ============================================================
#   CANCEL SALES ORDER (WITH UNRESERVATION)
# ============================================================

def cancel_sales_order(order_id: int):
    order = SalesOrder.query.get_or_404(order_id)

    if order.status in [SOStatus.PARTIAL.value, SOStatus.SHIPPED.value]:
        return {"ok": False, "error": "لا يمكن إلغاء طلب تم شحنه جزئياً أو كلياً"}

    # إذا كان معتمد، نفك الحجز
    if order.status == SOStatus.APPROVED.value:
        try:
            for it in order.items:
                qty = float(it.quantity or 0)
                if qty <= 0:
                    continue

                OperationsCoordinator.apply_urs(
                    item_id=it.item_id,
                    warehouse_id=order.warehouse_id,
                    qty=qty,
                    ref_type="SO",
                    ref_id=order.id,
                    tenant_id=order.tenant_id,
                )
        except ValueError as e:
            db.session.rollback()
            return {"ok": False, "error": str(e)}

    before = order.status

    order.status = SOStatus.CANCELLED.value
    order.status_sub = "cancelled"
    order.approval_status = "cancelled"
    order.updated_at = datetime.utcnow()

    _add_timeline(
        order,
        action="cancelled",
        note="تم إلغاء أمر البيع",
        user_id=getattr(current_user, "id", None),
        before_status=before,
        after_status=order.status,
    )

    notify("cancel_so", order)

    db.session.commit()
    return {"ok": True}


# ============================================================
#   SHIP SALES ORDER (FULL / PARTIAL) — عبر مستند شحن
# ============================================================

def _update_items_shipped_quantities(order: SalesOrder, shipment_lines: list):
    shipped_map = {
        int(line["sales_order_item_id"]): float(
            line.get("quantity") or line.get("qty") or 0
        )
        for line in shipment_lines
        if line.get("sales_order_item_id")
    }

    for item in order.items:
        shipped_for_item = shipped_map.get(item.id, 0.0)
        if shipped_for_item <= 0:
            continue

        current_shipped = float(item.shipped_qty or 0.0)
        item.shipped_qty = current_shipped + shipped_for_item

    db.session.flush()


def _recalculate_status_after_shipment(order: SalesOrder):
    ordered_sum = order.ordered_sum
    shipped_sum = order.shipped_sum

    if shipped_sum <= 0:
        return

    before = order.status

    if shipped_sum >= ordered_sum:
        order.status = SOStatus.SHIPPED.value
        order.status_sub = "shipped"
    else:
        order.status = SOStatus.PARTIAL.value
        order.status_sub = "partial"

    order.updated_at = datetime.utcnow()

    _add_timeline(
        order,
        action="shipped",
        note="تم تحديث حالة الشحن (جزئي/كامل)",
        user_id=getattr(current_user, "id", None),
        before_status=before,
        after_status=order.status,
    )

    notify("ship_so", order)

    db.session.commit()


def ship_sales_order(order_id: int, shipment_lines: list | None = None):
    order = SalesOrder.query.get_or_404(order_id)

    # الشحن مسموح فقط من APPROVED أو PARTIAL
    if order.status not in [SOStatus.APPROVED.value, SOStatus.PARTIAL.value]:
        return {"ok": False, "error": "لا يمكن الشحن في هذه الحالة"}

    # تجهيز خطوط الشحن
    if not shipment_lines:
        shipment_lines = [
            {"item_id": i.item_id, "qty": i.remaining_qty}
            for i in order.items
            if i.remaining_qty > 0
        ]

    if not shipment_lines:
        return {"ok": False, "error": "لا توجد كميات متبقية للشحن"}

    # حماية من الشحن الزائد
    for line in shipment_lines:
        item_id = int(line["item_id"])
        qty = float(line.get("quantity") or line.get("qty") or 0)

        so_item = next((it for it in order.items if it.item_id == item_id), None)
        if not so_item:
            return {"ok": False, "error": "صنف غير موجود في أمر البيع"}

        if qty > so_item.remaining_qty + 1e-9:
            return {"ok": False, "error": "لا يمكن شحن كمية أكبر من المتبقي في أمر البيع"}

    # 1) إنشاء مستند شحن
    shipment_header = ShipmentService.create_shipment(
        customer_id=order.customer_id,
        warehouse_id=order.warehouse_id,
        tenant_id=order.tenant_id,
        note=f"Shipment for SO #{order.id}",
    )

    shipment_header.sales_order_id = order.id
    db.session.flush()

    # 2) تجهيز سطور الشحن
    lines_payload = []
    for line in shipment_lines:
        item_id = int(line["item_id"])
        qty = float(line.get("quantity") or line.get("qty") or 0)

        so_item = next((it for it in order.items if it.item_id == item_id), None)
        if not so_item or qty <= 0:
            continue

        lines_payload.append({
            "item_id": item_id,
            "quantity": qty,
            "unit": None,
            "unit_price": so_item.unit_price,
            "sales_order_item_id": so_item.id,
        })

    if not lines_payload:
        return {"ok": False, "error": "لا توجد سطور صالحة للشحن"}

    ShipmentService.add_lines(shipment_header.id, lines_payload)

    # 3) تأكيد مستند الشحن (خصم المخزون)
    try:
        ShipmentService.confirm_shipment(shipment_header.id)
    except Exception as e:
        db.session.rollback()
        return {"ok": False, "error": f"فشل تأكيد الشحن: {str(e)}"}

    # 4) تحديث كميات الشحن (بدون لمس remaining_qty)
    #    ملاحظة: نمرر lines_payload لأنها تحمل sales_order_item_id
    #    (الخطوط الخام shipment_lines لا تحمله — إصلاح خلل عدم تحديث shipped_qty)
    _update_items_shipped_quantities(order, lines_payload)

    # 5) تحديث حالة الطلب
    _recalculate_status_after_shipment(order)

    # 6) حفظ التغييرات
    db.session.commit()

    # 7) تحديث نسخة order بعد commit
    db.session.refresh(order)

    return {"ok": True}


# ============================================================
#   CLOSE / REOPEN SALES ORDER
# ============================================================

def close_sales_order(order_id: int, reason: str = None):
    order = SalesOrder.query.get_or_404(order_id)

    # الإغلاق مسموح فقط من الحالات التالية
    if order.status not in [
        SOStatus.APPROVED.value,
        SOStatus.PARTIAL.value,
        SOStatus.SHIPPED.value,
    ]:
        return {"ok": False, "error": "لا يمكن إغلاق هذا الطلب في حالته الحالية"}

    # ============================================================
    #   🔵 فكّ الحجز قبل الإغلاق (إذا الطلب غير مشحون بالكامل)
    # ============================================================

    # فقط إذا كان الطلب Approved أو Partial → يعني فيه حجز
    if order.status in [SOStatus.APPROVED.value, SOStatus.PARTIAL.value]:
        try:
            for it in order.items:
                remaining = float(it.remaining_qty or 0)
                if remaining > 0:
                    OperationsCoordinator.apply_urs(
                        item_id=it.item_id,
                        warehouse_id=order.warehouse_id,
                        qty=remaining,
                        ref_type="SO",
                        ref_id=order.id,
                        tenant_id=order.tenant_id,
                    )
        except ValueError as e:
            db.session.rollback()
            return {"ok": False, "error": str(e)}

    # ============================================================
    #   🔵 تحديث حالة الطلب إلى CLOSED
    # ============================================================

    before = order.status

    order.status = SOStatus.CLOSED.value
    order.status_sub = "closed"
    order.closed_at = datetime.utcnow()
    order.closed_by_id = getattr(current_user, "id", None)
    order.close_reason = reason

    _add_timeline(
        order,
        action="closed",
        note=reason or "تم إغلاق أمر البيع",
        user_id=getattr(current_user, "id", None),
        before_status=before,
        after_status=order.status,
    )

    notify("close_so", order)

    db.session.commit()
    return {"ok": True}


def reopen_sales_order(order_id: int):
    order = SalesOrder.query.get_or_404(order_id)

    if order.status != SOStatus.CLOSED.value:
        return {"ok": False, "error": "الطلب غير مغلق"}

    before = order.status

    order.status = SOStatus.APPROVED.value
    order.status_sub = "reopened"
    order.reopened_at = datetime.utcnow()
    order.reopened_by_id = getattr(current_user, "id", None)

    _add_timeline(
        order,
        action="reopened",
        note="تم إعادة فتح أمر البيع",
        user_id=getattr(current_user, "id", None),
        before_status=before,
        after_status=order.status,
    )

    notify("reopen_so", order)

    db.session.commit()
    return {"ok": True}