from datetime import datetime
from extensions import db

from modules.purchase_orders.models.purchase_order_model import PurchaseOrder
from modules.purchase_orders.models.purchase_order_approval_model import PurchaseOrderApproval

# workflow الأساسي (لا نعدّل عليه)
from modules.purchase_orders.workflow import approve_po, POStatus

# نظام الإشعارات
from modules.notifications.services.notifications_service import notify


# ============================================================
#   GET APPROVAL CHAIN
# ============================================================

def get_approval_chain(order_id: int):
    return (
        PurchaseOrderApproval.query
        .filter_by(purchase_order_id=order_id)
        .order_by(PurchaseOrderApproval.step_number.asc())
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
    return None  # السلسلة مكتملة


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

def _add_timeline(order, action, note, user_id):
    from modules.purchase_orders.models.purchase_order_model import PurchaseOrderTimeline

    tl = PurchaseOrderTimeline(
        purchase_order_id=order.id,
        action=action,
        note=note,
        user_id=user_id,
        before_status=order.status,
        after_status=order.status,
    )
    db.session.add(tl)


# ============================================================
#   APPROVE ONE STEP  (FINAL VERSION)
# ============================================================

def approve_step(order_id: int, user):
    step = get_current_step(order_id)

    if not step:
        return {"ok": False, "error": "لا توجد خطوات متبقية للاعتماد"}

    # التحقق من الدور المطلوب
    if not (user.has_role(step.role_required) or user.has_role("Admin")):
        return {"ok": False, "error": "ليس لديك صلاحية لاعتماد هذه المرحلة"}

    # اعتماد المرحلة
    step.status = "approved"
    step.user_id = user.id
    step.approved_at = datetime.utcnow()

    # تسجيل timeline للمرحلة
    order = PurchaseOrder.query.get(order_id)
    _add_timeline(
        order,
        action="step_approved",
        note=f"تم اعتماد المرحلة {step.step_number} ({step.role_required})",
        user_id=user.id,
    )

    # إشعار اعتماد المرحلة
    notify("approval_step_approved", order)

    # إذا اكتملت السلسلة → نعتمد الطلب نفسه
    if is_chain_completed(order_id):
        approve_po(order, user)
        order.approval_status = "approved"
        order.status_sub = "approved"

        _add_timeline(
            order,
            action="order_approved",
            note="تم اعتماد أمر الشراء بعد اكتمال سلسلة الاعتماد",
            user_id=user.id,
        )

        # إشعار اكتمال سلسلة الاعتماد واعتماد الطلب
        notify("approval_chain_completed", order)

    db.session.commit()
    return {"ok": True}


# ============================================================
#   REJECT CURRENT STEP (NEW)
# ============================================================

def reject_step(order_id: int, reason: str, user):
    step = get_current_step(order_id)

    if not step:
        return {"ok": False, "error": "لا توجد مرحلة حالية للرفض"}

    # التحقق من الدور المطلوب
    if not (user.has_role(step.role_required) or user.has_role("Admin")):
        return {"ok": False, "error": "ليس لديك صلاحية لرفض هذه المرحلة"}

    # رفض المرحلة
    step.status = "rejected"
    step.user_id = user.id
    step.approved_at = datetime.utcnow()

    # رفض الطلب بالكامل
    order = PurchaseOrder.query.get(order_id)
    order.status = POStatus.REJECTED.value
    order.status_sub = "rejected"
    order.approval_status = "rejected"
    order.rejected_at = datetime.utcnow()
    order.rejected_by_id = user.id
    order.rejection_reason = reason

    # timeline
    _add_timeline(
        order,
        action="step_rejected",
        note=f"تم رفض المرحلة {step.step_number} ({step.role_required}) — {reason}",
        user_id=user.id,
    )

    _add_timeline(
        order,
        action="order_rejected",
        note=f"تم رفض أمر الشراء — {reason}",
        user_id=user.id,
    )

    # إشعار رفض المرحلة ورفض الطلب
    notify("approval_step_rejected", order)

    db.session.commit()
    return {"ok": True}


# ============================================================
#   OVERRIDE ENTIRE CHAIN (FINAL VERSION)
# ============================================================

def override_approval_chain(order_id: int, user):
    # يجب أن يمتلك صلاحية override
    if not user.can("purchase_orders.override_approval"):
        return {"ok": False, "error": "ليس لديك صلاحية تجاوز سلسلة الاعتماد"}

    chain = get_approval_chain(order_id)

    for step in chain:
        step.status = "approved"
        step.skipped = True
        step.user_id = user.id
        step.approved_at = datetime.utcnow()

    # اعتماد الطلب مباشرة
    order = PurchaseOrder.query.get(order_id)
    approve_po(order, user)
    order.approval_status = "approved"
    order.status_sub = "approved"

    _add_timeline(
        order,
        action="override_approval",
        note="تم تجاوز سلسلة الاعتماد واعتماد الطلب مباشرة",
        user_id=user.id,
    )

    # إشعار تجاوز سلسلة الاعتماد واعتماد الطلب
    notify("approval_chain_overridden", order)

    db.session.commit()

    return {"ok": True}