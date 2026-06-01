from datetime import datetime
from extensions import db

from modules.sales_orders.models.sales_orders_model import SalesOrder
from modules.sales_orders.models.sales_order_approval_model import SalesOrderApproval

# workflow الأساسي (لا نعدّل عليه)

# نظام الإشعارات
from modules.notifications.services.notifications_service import notify


# ============================================================
#   GET APPROVAL CHAIN
# ============================================================

def get_approval_chain(order_id: int):
    return (
        SalesOrderApproval.query
        .filter_by(sales_order_id=order_id)
        .order_by(SalesOrderApproval.step_number.asc())
        .all()
    )


# ============================================================
#   CURRENT STEP
# ============================================================

def get_current_step(order_id: int):
    chain = get_approval_chain(order_id)
    for step in chain:
        if step.status == "pending":
            return step
    return None


# ============================================================
#   NEXT STEP
# ============================================================

def get_next_step(order_id: int):
    chain = get_approval_chain(order_id)
    found_current = False

    for step in chain:
        if step.status == "pending":
            found_current = True
            continue
        if found_current:
            return step

    return None


# ============================================================
#   IS CHAIN COMPLETED?
# ============================================================

def is_chain_completed(order_id: int):
    chain = get_approval_chain(order_id)
    return all(step.status == "approved" or step.skipped for step in chain)


# ============================================================
#   INTERNAL — TIMELINE
# ============================================================

def _add_timeline(order, action, note, user_id, before_status=None, after_status=None):
    from modules.sales_orders.models.sales_order_timeline import SalesOrderTimeline

    tl = SalesOrderTimeline(
        tenant_id=order.tenant_id,
        sales_order_id=order.id,
        action=action,
        note=note,
        user_id=user_id,
        before_status=before_status or order.status,
        after_status=after_status or order.status,
    )
    db.session.add(tl)


# ============================================================
#   APPROVE ONE STEP
# ============================================================

def approve_step(order_id: int, user):
    step = get_current_step(order_id)

    if not step:
        return {"ok": False, "error": "لا توجد خطوات متبقية للاعتماد"}

    if not user.can("sales_orders.approve"):
        return {"ok": False, "error": "ليس لديك صلاحية لاعتماد هذه المرحلة"}

    step.status = "approved"
    step.user_id = user.id
    step.approved_at = datetime.utcnow()

    order = SalesOrder.query.get(order_id)
    _add_timeline(
        order,
        action="step_approved",
        note=f"تم اعتماد المرحلة {step.step_number} ({step.role_required})",
        user_id=user.id,
    )

    notify("sales_approval_step_approved", order)

    if is_chain_completed(order_id):
        from modules.sales_orders.services.workflow_service import approve_sales_order
        approve_sales_order(order_id)

        order.approval_status = "approved"
        order.status_sub = "approved"

        _add_timeline(
            order,
            action="order_approved",
            note="تم اعتماد أمر البيع بعد اكتمال سلسلة الاعتماد",
            user_id=user.id,
        )

        notify("sales_approval_chain_completed", order)

    db.session.commit()
    return {"ok": True}


# ============================================================
#   REJECT CURRENT STEP
# ============================================================

def reject_step(order_id: int, reason: str, user):
    from modules.sales_orders.services.workflow_service import SOStatus

    step = get_current_step(order_id)

    if not step:
        return {"ok": False, "error": "لا توجد مرحلة حالية للرفض"}

    if not (user.has_role(step.role_required) or user.has_role("Admin")):
        return {"ok": False, "error": "ليس لديك صلاحية لرفض هذه المرحلة"}

    step.status = "rejected"
    step.user_id = user.id
    step.approved_at = datetime.utcnow()

    order = SalesOrder.query.get(order_id)
    order.status = SOStatus.REJECTED.value
    order.status_sub = "rejected"
    order.approval_status = "rejected"
    order.rejected_at = datetime.utcnow()
    order.rejected_by_id = user.id
    order.rejection_reason = reason

    _add_timeline(
        order,
        action="step_rejected",
        note=f"تم رفض المرحلة {step.step_number} ({step.role_required}) — {reason}",
        user_id=user.id,
    )

    _add_timeline(
        order,
        action="order_rejected",
        note=f"تم رفض أمر البيع — {reason}",
        user_id=user.id,
    )

    notify("sales_approval_step_rejected", order)

    db.session.commit()
    return {"ok": True}


# ============================================================
#   OVERRIDE ENTIRE CHAIN — تجاوز سلسلة الاعتماد بالكامل
# ============================================================

def override_approval_chain(order_id: int, user):

    if not user.can("sales_orders.override_approval") and not user.has_role("Owner"):
        return {"ok": False, "error": "ليس لديك صلاحية تجاوز سلسلة الاعتماد"}

    order = SalesOrder.query.get_or_404(order_id)
    chain = get_approval_chain(order_id)

    for step in chain:
        step.status = "approved"
        step.skipped = True
        step.user_id = user.id
        step.approved_at = datetime.utcnow()

    # 🔥🔥🔥 أهم تعديل — تنفيذ الحجز فعليًا
    from modules.sales_orders.services.workflow_service import approve_sales_order
    approve_sales_order(order_id)

    order.approval_status = "approved"
    order.status_sub = "approved"
    order.status = "approved"

    _add_timeline(
        order,
        action="override_approval",
        note="تم تجاوز سلسلة الاعتماد واعتماد أمر البيع مباشرة",
        user_id=user.id,
    )

    notify("sales_approval_chain_overridden", order)

    db.session.commit()
    return {"ok": True}


# ============================================================
#   CREATE APPROVAL CHAIN FOR SALES ORDER
# ============================================================

def create_approval_chain_for_sales_order(order_id: int):

    SalesOrderApproval.query.filter_by(sales_order_id=order_id).delete()

    so = SalesOrder.query.get_or_404(order_id)

    chain = [
        {"step": 1, "role": "Manager"},
        {"step": 2, "role": "Finance"},
        {"step": 3, "role": "Owner"},
    ]

    for c in chain:
        step = SalesOrderApproval(
            tenant_id=so.tenant_id,
            sales_order_id=order_id,
            step_number=c["step"],
            role_required=c["role"],
            status="pending",
            skipped=False,
            user_id=None,
            approved_at=None,
            comment=None,
        )
        db.session.add(step)

    db.session.commit()
    return True