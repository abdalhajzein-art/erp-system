from enum import Enum
from datetime import datetime
from extensions import db


class POStatus(str, Enum):
    DRAFT = "draft"
    SUBMITTED = "submitted"      # ← جديد
    APPROVED = "approved"
    REJECTED = "rejected"        # ← جديد
    PARTIAL = "partial"
    RECEIVED = "received"
    CANCELLED = "cancelled"
    CLOSED = "closed"            # ← جديد


ALLOWED_TRANSITIONS = {
    POStatus.DRAFT: {
        POStatus.SUBMITTED,
        POStatus.APPROVED,
        POStatus.CANCELLED,
    },

    POStatus.SUBMITTED: {
        POStatus.APPROVED,
        POStatus.REJECTED,
        POStatus.CANCELLED,
    },

    POStatus.APPROVED: {
        POStatus.PARTIAL,
        POStatus.RECEIVED,
        POStatus.CANCELLED,
        POStatus.CLOSED,
    },

    POStatus.PARTIAL: {
        POStatus.PARTIAL,
        POStatus.RECEIVED,
        POStatus.CANCELLED,
        POStatus.CLOSED,
    },

    POStatus.RECEIVED: {
        POStatus.CLOSED,
    },

    POStatus.REJECTED: set(),
    POStatus.CANCELLED: set(),
    POStatus.CLOSED: set(),
}


PERM_APPROVE = "purchase_orders.approve"
PERM_RECEIVE = "purchase_orders.receive"
PERM_CANCEL = "purchase_orders.cancel"


def _ensure_transition_allowed(current_status: str, target_status: str):
    current_status = (current_status or "").lower()
    target_status = (target_status or "").lower()

    current = POStatus(current_status)
    target = POStatus(target_status)

    allowed = ALLOWED_TRANSITIONS.get(current, set())
    if target not in allowed:
        raise ValueError(f"لا يمكن الانتقال من {current.value} إلى {target.value}")


def _ensure_user_can(user, permission_code: str):
    if not user.can(permission_code):
        raise PermissionError("ليس لديك صلاحية لتنفيذ هذا الإجراء")


# ============================================================
#   APPROVE
# ============================================================

def approve_po(po, user):
    from modules.notifications.services.notifications_service import notify

    _ensure_user_can(user, PERM_APPROVE)
    _ensure_transition_allowed(po.status, POStatus.APPROVED.value)

    po.status = POStatus.APPROVED.value
    po.approved_at = datetime.utcnow()
    po.approved_by = getattr(user, "id", None)

    # إشعار اعتماد الطلب
    notify("approve", po)

    return po

# ============================================================
#   RECEIVE (FULL / PARTIAL)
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

    po.status = target
    po.received_at = datetime.utcnow()
    po.received_by = getattr(user, "id", None)

    return po


# ============================================================
#   CANCEL
# ============================================================

def cancel_po(po, user):
    _ensure_user_can(user, PERM_CANCEL)
    _ensure_transition_allowed(po.status, POStatus.CANCELLED.value)

    po.status = POStatus.CANCELLED.value
    po.cancelled_at = datetime.utcnow()
    po.cancelled_by = getattr(user, "id", None)

    return po