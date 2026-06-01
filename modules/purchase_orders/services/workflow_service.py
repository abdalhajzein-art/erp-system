from datetime import datetime
from extensions import db

from modules.purchase_orders.models.purchase_order_model import (
    PurchaseOrder,
)

# استيراد عناصر الـ workflow الرئيسي
from modules.purchase_orders.workflow import (
    POStatus,
    _ensure_user_can,
    _ensure_transition_allowed,
    PERM_RECEIVE,
)

# استيراد نظام الإشعارات
from modules.notifications.services.notifications_service import notify


# ============================================================
#   Helpers — Timeline
# ============================================================

def _add_timeline(order: PurchaseOrder, action: str, note: str = None, user_id=None,
                  before_status=None, after_status=None):
    from modules.purchase_orders.models.purchase_order_model import PurchaseOrderTimeline

    tl = PurchaseOrderTimeline(
        purchase_order_id=order.id,
        action=action,
        note=note,
        user_id=user_id,
        before_status=before_status,
        after_status=after_status,
    )
    db.session.add(tl)


# ============================================================
#   APPROVE PURCHASE ORDER
# ============================================================

def approve_purchase_order(order_id: int):
    from flask_login import current_user
    from modules.purchase_orders.workflow import approve_po

    order = PurchaseOrder.query.get_or_404(order_id)

    if order.status != POStatus.SUBMITTED.value:
        return {"ok": False, "error": "لا يمكن اعتماد هذا الطلب في حالته الحالية"}

    before = order.status

    try:
        approve_po(order, current_user)
    except Exception as e:
        return {"ok": False, "error": str(e)}

    _add_timeline(
        order,
        action="approved",
        note="تم اعتماد أمر الشراء (مسار مباشر بدون سلسلة اعتماد)",
        user_id=getattr(current_user, "id", None),
        before_status=before,
        after_status=order.status,
    )

    notify("approve", order)

    db.session.commit()
    return {"ok": True}


# ============================================================
#   CANCEL PURCHASE ORDER
# ============================================================

def cancel_purchase_order(order_id: int):
    order = PurchaseOrder.query.get_or_404(order_id)

    if order.status in [
        POStatus.PARTIAL.value,
        POStatus.RECEIVED.value,
        "partially_received",
    ]:
        return {"ok": False, "error": "لا يمكن إلغاء طلب تم استلامه"}

    before = order.status

    order.status = POStatus.CANCELLED.value
    order.status_sub = "cancelled"
    order.approval_status = "cancelled"
    order.updated_at = datetime.utcnow()

    _add_timeline(
        order,
        action="cancelled",
        note="تم إلغاء أمر الشراء",
        user_id=None,
        before_status=before,
        after_status=order.status,
    )

    notify("cancel", order)

    db.session.commit()
    return {"ok": True}


# ============================================================
#   RECEIVE PURCHASE ORDER
# ============================================================

def receive_po(po, user):
    _ensure_user_can(user, PERM_RECEIVE)

    total_ordered = sum((it.quantity or 0) for it in po.items)
    total_received = sum(
        (rl.received_qty or 0)
        for h in po.receiving_headers
        for rl in h.lines
    )

    if total_received == 0:
        target = POStatus.APPROVED.value
    elif total_received < total_ordered:
        target = POStatus.PARTIAL.value
    else:
        target = POStatus.RECEIVED.value

    _ensure_transition_allowed(po.status, target)

    before = po.status

    po.status = target
    po.status_sub = target
    po.received_at = datetime.utcnow()
    po.received_by = getattr(user, "id", None)

    _add_timeline(
        po,
        action="received",
        note="تم تحديث حالة الاستلام",
        user_id=getattr(user, "id", None),
        before_status=before,
        after_status=po.status,
    )

    notify("receive", po)

    db.session.commit()
    return po


def receive_purchase_order(order_id: int):
    from flask_login import current_user
    po = PurchaseOrder.query.get_or_404(order_id)
    return receive_po(po, current_user)


# ============================================================
#   SUBMIT PURCHASE ORDER
# ============================================================

def submit_purchase_order(order_id: int, approver_user_id: int = None, user_id=None):
    from flask_login import current_user
    from modules.purchase_orders.models.purchase_order_approval_model import PurchaseOrderApproval

    order = PurchaseOrder.query.get_or_404(order_id)

    if user_id is None:
        user_id = current_user.id

    if order.status != POStatus.DRAFT.value:
        return {"ok": False, "error": "لا يمكن إرسال طلب غير مسودة"}

    before = order.status

    order.status = POStatus.SUBMITTED.value
    order.status_sub = "submitted"
    order.approval_status = "pending"
    order.submitted_at = datetime.utcnow()
    order.submitted_by_id = user_id

    # حذف أي خطوات قديمة
    PurchaseOrderApproval.query.filter_by(purchase_order_id=order.id).delete()

    approval_steps = [
        {"step": 1, "role": "Manager"},
        {"step": 2, "role": "Finance"},
        {"step": 3, "role": "Owner"},
    ]

    # إضافة الخطوات مع tenant_id
    for s in approval_steps:
        db.session.add(PurchaseOrderApproval(
            tenant_id=current_user.tenant_id,      # ← أهم سطر
            purchase_order_id=order.id,
            step_number=s["step"],
            role_required=s["role"],
            status="pending",
        ))

    _add_timeline(
        order,
        action="submitted_for_approval",
        note="تم إرسال الطلب للاعتماد (Manager → Finance → Owner)",
        user_id=user_id,
        before_status=before,
        after_status=order.status,
    )

    notify("submit", order)

    db.session.commit()
    return {"ok": True}


# ============================================================
#   REJECT PURCHASE ORDER
# ============================================================

def reject_purchase_order(order_id: int, reason: str, user_id=None):
    from flask_login import current_user

    order = PurchaseOrder.query.get_or_404(order_id)

    if user_id is None:
        user_id = current_user.id

    if order.status not in [POStatus.SUBMITTED.value, POStatus.APPROVED.value]:
        return {"ok": False, "error": "لا يمكن رفض هذا الطلب في حالته الحالية"}

    before = order.status

    order.status = POStatus.REJECTED.value
    order.status_sub = "rejected"
    order.approval_status = "rejected"
    order.rejected_at = datetime.utcnow()
    order.rejected_by_id = user_id
    order.rejection_reason = reason

    _add_timeline(
        order,
        action="rejected",
        note=reason or "تم رفض أمر الشراء",
        user_id=user_id,
        before_status=before,
        after_status=order.status,
    )

    notify("reject", order)

    db.session.commit()
    return {"ok": True}


# ============================================================
#   CLOSE PURCHASE ORDER
# ============================================================

def close_purchase_order(order_id: int, reason: str, user_id=None):
    from flask_login import current_user

    order = PurchaseOrder.query.get_or_404(order_id)

    if user_id is None:
        user_id = current_user.id

    if order.status not in [
        POStatus.APPROVED.value,
        POStatus.PARTIAL.value,
        POStatus.RECEIVED.value,
    ]:
        return {"ok": False, "error": "لا يمكن إغلاق هذا الطلب"}

    before = order.status

    order.status = POStatus.CLOSED.value
    order.status_sub = "closed"
    order.closed_at = datetime.utcnow()
    order.closed_by_id = user_id
    order.close_reason = reason

    _add_timeline(
        order,
        action="closed",
        note=reason or "تم إغلاق أمر الشراء",
        user_id=user_id,
        before_status=before,
        after_status=order.status,
    )

    notify("close", order)

    db.session.commit()
    return {"ok": True}


# ============================================================
#   REOPEN PURCHASE ORDER
# ============================================================

def reopen_purchase_order(order_id: int, user_id=None):
    from flask_login import current_user

    order = PurchaseOrder.query.get_or_404(order_id)

    if user_id is None:
        user_id = current_user.id

    if order.status != POStatus.CLOSED.value:
        return {"ok": False, "error": "الطلب غير مغلق"}

    before = order.status

    order.status = POStatus.APPROVED.value
    order.status_sub = "reopened"
    order.reopened_at = datetime.utcnow()
    order.reopened_by_id = user_id

    _add_timeline(
        order,
        action="reopened",
        note="تم إعادة فتح أمر الشراء",
        user_id=user_id,
        before_status=before,
        after_status=order.status,
    )

    # إشعار إعادة الفتح
    notify("reopen", order)

    db.session.commit()
    return {"ok": True}