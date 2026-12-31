from flask import Blueprint, render_template, Response, stream_with_context, g, session, current_app
from flask_login import current_user
from extensions import db

from modules.customers.models.customers_model import Customer
from modules.suppliers.models.suppliers_model import Supplier
from modules.items.models.items_model import Item
from modules.inventory.models.inventory_model import InventoryItem
from modules.transactions.models.financial_transaction_model import FinancialTransaction

from rbac.middleware.access_control import permission_required
from rbac.services.session_service import get_session_info

import time
import json

bp = Blueprint(
    "dashboard",
    __name__,
    url_prefix="/dashboard",
    template_folder="../templates/dashboard"
)


def _resolve_tid():
    tid = getattr(g, "current_tenant_id", None) or session.get("current_tenant_id") or getattr(current_user, "tenant_id", None)
    return int(tid) if tid is not None else None


def _safe_order_stats(tenant_id):
    stats = {
        "sales_orders": 0,
        "sales_pending": 0,
        "purchase_orders": 0,
        "purchase_pending": 0,
    }
    try:
        from modules.sales_orders.models.sales_orders_model import SalesOrder
        stats["sales_orders"] = SalesOrder.query.filter_by(tenant_id=tenant_id).count()
        stats["sales_pending"] = SalesOrder.query.filter(
            SalesOrder.tenant_id == tenant_id,
            SalesOrder.status.in_(["draft", "pending", "pending_approval", "submitted"])
        ).count()
    except Exception:
        pass
    try:
        from modules.purchase_orders.models.purchase_order_model import PurchaseOrder
        stats["purchase_orders"] = PurchaseOrder.query.filter_by(tenant_id=tenant_id).count()
        stats["purchase_pending"] = PurchaseOrder.query.filter(
            PurchaseOrder.tenant_id == tenant_id,
            PurchaseOrder.status.in_(["draft", "pending", "pending_approval", "submitted"])
        ).count()
    except Exception:
        pass
    return stats


def _calc_inventory_value(tenant_id):
    return float(
        db.session.query(db.func.sum(InventoryItem.on_hand * Item.base_price))
        .join(Item, Item.id == InventoryItem.item_id)
        .filter(InventoryItem.tenant_id == tenant_id)
        .filter(Item.tenant_id == tenant_id)
        .scalar()
        or 0
    )


@bp.route("/")
@permission_required("dashboard.view")
def index():
    tenant_id = _resolve_tid()

    customers_count = Customer.query.filter_by(tenant_id=tenant_id).count()
    suppliers_count = Supplier.query.filter_by(tenant_id=tenant_id).count()
    items_count = Item.query.filter_by(tenant_id=tenant_id, status="active").count()
    inventory_items = InventoryItem.query.filter_by(tenant_id=tenant_id).count()
    inventory_value = _calc_inventory_value(tenant_id)
    order_stats = _safe_order_stats(tenant_id)

    recent_transactions = (
        FinancialTransaction.query
        .filter_by(tenant_id=tenant_id)
        .order_by(FinancialTransaction.id.desc())
        .limit(8)
        .all()
    )

    session_info = get_session_info(current_user.id)

    sector_ctx = None
    try:
        from modules.tenants.models.tenant_model import Tenant
        from core.dna.sector_profile import get_tenant_sector_context
        t_obj = db.session.get(Tenant, tenant_id) if tenant_id is not None else Tenant.get_current()
        sector_ctx = get_tenant_sector_context(t_obj)
    except Exception:
        sector_ctx = None

    return render_template(
        "dashboard/dashboard.html",
        customers_count=customers_count,
        suppliers_count=suppliers_count,
        items_count=items_count,
        inventory_items=inventory_items,
        inventory_value=inventory_value,
        order_stats=order_stats,
        recent_transactions=recent_transactions,
        session_info=session_info,
        sector_ctx=sector_ctx,
    )


@bp.route("/api/kpis")
@permission_required("dashboard.view")
def api_kpis():
    tenant_id = _resolve_tid()
    order_stats = _safe_order_stats(tenant_id)
    return {
        "customers": Customer.query.filter_by(tenant_id=tenant_id).count(),
        "suppliers": Supplier.query.filter_by(tenant_id=tenant_id).count(),
        "items": Item.query.filter_by(tenant_id=tenant_id, status="active").count(),
        "inventory": InventoryItem.query.filter_by(tenant_id=tenant_id).count(),
        "value": _calc_inventory_value(tenant_id),
        "sales_orders": order_stats["sales_orders"],
        "purchase_orders": order_stats["purchase_orders"],
    }


@bp.route("/stream/kpis")
@permission_required("dashboard.view")
def stream_kpis():
    # بث SSE غير مستخدم من الواجهة (تعتمد الاستقصاء عبر /api/kpis)؛ يُغلق عندما تكون القنوات الدائمة معطّلة
    if not current_app.config.get("SSE_ENABLED", True):
        return Response(status=204)
    tenant_id = _resolve_tid()

    def event_stream():
        last_payload = None
        for _ in range(30):
            payload = {
                "customers": Customer.query.filter_by(tenant_id=tenant_id).count(),
                "suppliers": Supplier.query.filter_by(tenant_id=tenant_id).count(),
                "items": Item.query.filter_by(tenant_id=tenant_id, status="active").count(),
                "inventory": InventoryItem.query.filter_by(tenant_id=tenant_id).count(),
                "value": _calc_inventory_value(tenant_id),
            }
            data_str = json.dumps(payload)
            if data_str != last_payload:
                last_payload = data_str
                yield f"data: {data_str}\n\n"
            time.sleep(2)

    return Response(stream_with_context(event_stream()), mimetype="text/event-stream")
