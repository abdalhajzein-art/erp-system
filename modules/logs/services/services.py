from extensions import db
from modules.logs.models.logs_model import Log
from sqlalchemy import desc, and_


# ============================================================
#   Get All Logs (Basic)
# ============================================================

def list_logs(limit=200):
    """
    إرجاع آخر السجلات بدون فلترة (للاستخدام البسيط)
    """
    return (
        Log.query
        .order_by(Log.created_at.desc())
        .limit(limit)
        .all()
    )


# ============================================================
#   Filtered Logs (Dashboard API)
#   محسّنة + تدعم Pagination + Filtering متقدم
# ============================================================

def get_logs_filtered(filters, page=1, per_page=200):
    """
    فلترة السجلات حسب:
    - event_type
    - user_id
    - entity
    - entity_id
    - action
    - date_from
    - date_to
    """

    q = Log.query

    # -----------------------------
    # فلترة حسب النوع
    # -----------------------------
    if filters.get("event_type"):
        q = q.filter(Log.event_type == filters["event_type"])

    # -----------------------------
    # فلترة حسب المستخدم
    # -----------------------------
    if filters.get("user_id"):
        q = q.filter(Log.user_id == filters["user_id"])

    # -----------------------------
    # فلترة حسب الكيان
    # -----------------------------
    if filters.get("entity"):
        q = q.filter(Log.entity == filters["entity"])

    if filters.get("entity_id"):
        q = q.filter(Log.entity_id == filters["entity_id"])

    # -----------------------------
    # فلترة حسب الإجراء
    # -----------------------------
    if filters.get("action"):
        q = q.filter(Log.action == filters["action"])

    # -----------------------------
    # فلترة حسب التاريخ
    # -----------------------------
    if filters.get("date_from"):
        q = q.filter(Log.created_at >= filters["date_from"])

    if filters.get("date_to"):
        q = q.filter(Log.created_at <= filters["date_to"])

    # -----------------------------
    # ترتيب + Pagination
    # -----------------------------
    q = q.order_by(Log.created_at.desc())

    return q.limit(per_page).offset((page - 1) * per_page).all()


# ============================================================
#   Get Single Log
# ============================================================

def get_log_by_id(log_id):
    return Log.query.get(log_id)


# ============================================================
#   Delete Log
# ============================================================

def delete_log(log_id):
    log = Log.query.get(log_id)
    if not log:
        return False

    db.session.delete(log)
    db.session.commit()
    return True