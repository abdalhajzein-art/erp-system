from flask import Blueprint, render_template, Response, stream_with_context, g
from flask_login import current_user
from extensions import db

# استيراد الموديلات
from modules.customers.models.customers_model import Customer
from modules.suppliers.models.suppliers_model import Supplier
from modules.items.models.items_model import Item
from modules.inventory.models.inventory_model import InventoryItem
from modules.transactions.models.financial_transaction_model import FinancialTransaction

# RBAC + Session
from rbac.middleware.access_control import permission_required
from rbac.services.session_service import get_session_info

# استيرادات خاصة بـ SSE
import time
import json

# استيراد دوال البيهافيور
from modules.behavior.services.services import (
    get_risky_users,
    get_sensitive_usage,
    get_denied_attempts,
    get_channel_stats,
    list_users
)

bp = Blueprint(
    "dashboard",
    __name__,
    url_prefix="/dashboard",
    template_folder="../templates/dashboard"
)


# ============================
#   الصفحة الرئيسية للوحة التحكم
# ============================
@bp.route("/")
@permission_required("dashboard.view")
def index():

    tenant_id = g.current_tenant_id

    customers_count = Customer.query.filter_by(tenant_id=tenant_id).count()
    suppliers_count = Supplier.query.filter_by(tenant_id=tenant_id).count()
    items_count = Item.query.filter_by(tenant_id=tenant_id, status="active").count()
    inventory_items = InventoryItem.query.filter_by(tenant_id=tenant_id).count()

    inventory_value = (
        db.session.query(
            db.func.sum(InventoryItem.on_hand * Item.base_price)
        )
        .join(Item, Item.id == InventoryItem.item_id)
        .filter(InventoryItem.tenant_id == tenant_id)
        .filter(Item.tenant_id == tenant_id)
        .scalar()
        or 0
    )

    recent_transactions = (
        FinancialTransaction.query
        .filter_by(tenant_id=tenant_id)
        .order_by(FinancialTransaction.id.desc())
        .limit(10)
        .all()
    )

    session_info = get_session_info(current_user.id)

    return render_template(
        "dashboard/dashboard.html",
        customers_count=customers_count,
        suppliers_count=suppliers_count,
        items_count=items_count,
        inventory_items=inventory_items,
        inventory_value=inventory_value,
        recent_transactions=recent_transactions,
        session_info=session_info,
    )


# ============================
#   API: KPIs (عدادات حيّة)
# ============================
@bp.route("/api/kpis")
@permission_required("dashboard.view")
def api_kpis():

    tenant_id = g.current_tenant_id

    return {
        "customers": Customer.query.filter_by(tenant_id=tenant_id).count(),
        "suppliers": Supplier.query.filter_by(tenant_id=tenant_id).count(),
        "items": Item.query.filter_by(tenant_id=tenant_id, status="active").count(),
        "inventory": InventoryItem.query.filter_by(tenant_id=tenant_id).count(),
        "value": (
            db.session.query(
                db.func.sum(InventoryItem.on_hand * Item.base_price)
            )
            .join(Item, Item.id == InventoryItem.item_id)
            .filter(InventoryItem.tenant_id == tenant_id)
            .filter(Item.tenant_id == tenant_id)
            .scalar()
            or 0
        ),
    }


# ============================
#   SSE: بث حي للـ KPIs
# ============================
@bp.route("/stream/kpis")
@permission_required("dashboard.view")
def stream_kpis():

    tenant_id = g.current_tenant_id

    def event_stream():
        last_payload = None

        while True:
            payload = {
                "customers": Customer.query.filter_by(tenant_id=tenant_id).count(),
                "suppliers": Supplier.query.filter_by(tenant_id=tenant_id).count(),
                "items": Item.query.filter_by(tenant_id=tenant_id, status="active").count(),
                "inventory": InventoryItem.query.filter_by(tenant_id=tenant_id).count(),
                "value": (
                    db.session.query(
                        db.func.sum(InventoryItem.on_hand * Item.base_price)
                    )
                    .join(Item, Item.id == InventoryItem.item_id)
                    .filter(InventoryItem.tenant_id == tenant_id)
                    .filter(Item.tenant_id == tenant_id)
                    .scalar()
                    or 0
                ),
            }

            data_str = json.dumps(payload)

            if data_str != last_payload:
                last_payload = data_str
                yield f"data: {data_str}\n\n"

            time.sleep(2)

    return Response(
        stream_with_context(event_stream()),
        mimetype="text/event-stream",
    )