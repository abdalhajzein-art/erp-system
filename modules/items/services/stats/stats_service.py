from extensions import db
from sqlalchemy import func, distinct
from modules.purchase_orders.models.purchase_order_model import (
    PurchaseOrder,
    PurchaseOrderItem,
)
from flask_login import current_user
from functools import lru_cache
from datetime import datetime, timedelta
import time


# ============================================================
# Tenant Helper
# ============================================================
def _tenant_filter_po(query):
    """فلترة حسب tenant على مستوى PurchaseOrder."""
    try:
        tenant_id = current_user.tenant_id
        return query.filter(PurchaseOrder.tenant_id == tenant_id)
    except Exception:
        return query


# ============================================================
# إعدادات الكاش
# ============================================================
CACHE_TTL = 10  # ثواني


# ============================================================
# الاستعلام الأساسي (Query واحد بدل 6)
# ============================================================
def _compute_item_stats(item_id):
    """
    نسخة SaaS‑Ready من إحصائيات الأصناف:
    - استعلام واحد بدل 6
    - tenant‑aware
    - أداء عالي
    """

    # ----------------------------
    # Unified Stats Query
    # ----------------------------
    q = (
        db.session.query(
            func.count(PurchaseOrderItem.id).label("purchase_count"),
            func.sum(PurchaseOrderItem.quantity).label("total_quantity"),
            func.avg(PurchaseOrderItem.unit_price).label("avg_price"),
            func.count(distinct(PurchaseOrder.supplier_id)).label("suppliers_count"),
            func.count(distinct(PurchaseOrder.warehouse_id)).label("warehouses_count"),
            func.max(PurchaseOrder.order_date).label("last_purchase_date"),
        )
        .join(PurchaseOrder, PurchaseOrder.id == PurchaseOrderItem.purchase_order_id)
        .filter(PurchaseOrderItem.item_id == item_id)
    )

    q = _tenant_filter_po(q)
    row = q.first()

    # ----------------------------
    # Last Price
    # ----------------------------
    q_last = (
        db.session.query(PurchaseOrderItem.unit_price)
        .join(PurchaseOrder, PurchaseOrder.id == PurchaseOrderItem.purchase_order_id)
        .filter(PurchaseOrderItem.item_id == item_id)
        .order_by(PurchaseOrder.order_date.desc())
        .limit(1)
    )

    q_last = _tenant_filter_po(q_last)
    last_price = q_last.scalar() or 0

    return {
        "purchase_count": int(row.purchase_count or 0),
        "total_quantity": float(row.total_quantity or 0),
        "avg_price": float(row.avg_price or 0),
        "last_price": float(last_price),
        "suppliers_count": int(row.suppliers_count or 0),
        "warehouses_count": int(row.warehouses_count or 0),
        "last_purchase_date": str(row.last_purchase_date) if row.last_purchase_date else None,
    }


# ============================================================
# كاش SaaS‑Ready (tenant‑aware)
# ============================================================

@lru_cache(maxsize=5000)
def _cached_stats(item_id, tenant_id, bucket):
    """
    الكاش الآن يعتمد على:
    - item_id
    - tenant_id
    - bucket (كل 10 ثواني)
    """
    return _compute_item_stats(item_id)


def get_item_stats(item_id):
    """
    دالة الإحصائيات النهائية:
    - تستخدم كاش tenant‑aware
    - تتجدد كل CACHE_TTL ثانية
    - سريعة جدًا
    """
    try:
        tenant_id = current_user.tenant_id
    except Exception:
        tenant_id = None

    bucket = int(time.time() // CACHE_TTL)
    return _cached_stats(item_id, tenant_id, bucket)