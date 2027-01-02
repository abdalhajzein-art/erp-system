from datetime import datetime
from flask import Blueprint, render_template, Response, stream_with_context, g, session, current_app, request
from flask_login import current_user
from extensions import db
from sqlalchemy import and_, func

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


def sector_accent_name(color):
    """يحوّل لون القطاع (hex) إلى صنف تمييز من رموز النظام — بلا قيم لون في القالب."""
    try:
        color = (color or "").lstrip("#")
        if len(color) == 3:
            color = "".join(ch * 2 for ch in color)
        r, g, b = (int(color[i:i + 2], 16) / 255 for i in (0, 2, 4))
    except (ValueError, TypeError):
        return "cyan"
    import colorsys
    hue, light, sat = colorsys.rgb_to_hls(r, g, b)
    hue *= 360
    if hue < 15 or hue >= 340:
        return "rose"
    if hue < 55:
        return "amber"
    if hue < 165:
        return "green"
    if hue < 200:
        return "cyan"
    if hue < 230:
        return "blue"
    if hue < 275:
        return "indigo"
    return "violet"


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
    """قيمة المخزون بالتكلفة (المتوسط المتحرك) من المصدر الواحد CostingEngine —
    كانت تُحسب بسعر البيع base_price فتبدّل ربحًا غير محقق أصلًا."""
    from modules.inventory.services.inventory_engine.costing import CostingEngine

    return CostingEngine.inventory_value(tenant_id)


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

    # التنبيهات الذكية المشتركة (المرحلة 4): مصدر واحد يشاركه مركز المخزون
    from modules.alerts.services.smart_alerts import build_smart_alerts

    alerts = build_smart_alerts(tenant_id, limit=6) if tenant_id is not None else None

    return render_template(
        "dashboard/dashboard.html",
        alerts=alerts,
        customers_count=customers_count,
        suppliers_count=suppliers_count,
        items_count=items_count,
        inventory_items=inventory_items,
        inventory_value=inventory_value,
        order_stats=order_stats,
        recent_transactions=recent_transactions,
        session_info=session_info,
        sector_ctx=sector_ctx,
        sector_accent=sector_accent_name((sector_ctx or {}).get("color")) if sector_ctx else "cyan",
    )


@bp.route("/work")
@permission_required("dashboard.view")
def work():
    """Unified, tenant-scoped queue for approvals the current user can act on."""
    from core.i18n import t
    from modules.sales_orders.models.sales_orders_model import SalesOrder
    from modules.sales_orders.models.sales_order_approval_model import SalesOrderApproval
    from modules.purchase_orders.models.purchase_order_model import PurchaseOrder
    from modules.purchase_orders.models.purchase_order_approval_model import PurchaseOrderApproval
    from modules.hr.models.hr_models import LeaveRequest
    from sqlalchemy.orm import joinedload

    tenant_id = _resolve_tid()
    tasks = []

    if tenant_id is not None:
        if current_user.can("sales_orders.view") and current_user.can("sales_orders.approve"):
            current_step = (
                db.session.query(
                    SalesOrderApproval.sales_order_id.label("order_id"),
                    func.min(SalesOrderApproval.step_number).label("step_number"),
                )
                .filter(
                    SalesOrderApproval.tenant_id == tenant_id,
                    SalesOrderApproval.status == "pending",
                )
                .group_by(SalesOrderApproval.sales_order_id)
                .subquery()
            )
            sales_rows = (
                db.session.query(SalesOrderApproval, SalesOrder)
                .join(
                    current_step,
                    and_(
                        SalesOrderApproval.sales_order_id == current_step.c.order_id,
                        SalesOrderApproval.step_number == current_step.c.step_number,
                    ),
                )
                .join(SalesOrder, SalesOrder.id == SalesOrderApproval.sales_order_id)
                .filter(
                    SalesOrderApproval.tenant_id == tenant_id,
                    SalesOrderApproval.status == "pending",
                    SalesOrder.tenant_id == tenant_id,
                )
                .order_by(SalesOrderApproval.created_at.asc(), SalesOrderApproval.id.asc())
                .limit(200)
                .all()
            )
            for approval, order in sales_rows:
                customer = order.customer
                customer_name = (
                    customer.name
                    if customer and customer.tenant_id == tenant_id
                    else t("work.customer", "عميل")
                )
                tasks.append({
                    "kind": "sales",
                    "kind_label": t("work.sales", "مبيعات"),
                    "title": t("work.sales_approval", "اعتماد أمر بيع"),
                    "reference": f"SO-{order.id}",
                    "description": f"{customer_name} · {approval.role_required}",
                    "created_at": approval.created_at or order.submitted_at,
                    "href": f"/sales-orders/{order.id}",
                })

        if current_user.can("purchase_orders.view") and current_user.can("purchase_orders.approve"):
            roles = {role.name for role in current_user.roles}
            is_admin = "Admin" in roles
            current_step = (
                db.session.query(
                    PurchaseOrderApproval.purchase_order_id.label("order_id"),
                    func.min(PurchaseOrderApproval.step_number).label("step_number"),
                )
                .filter(
                    PurchaseOrderApproval.tenant_id == tenant_id,
                    PurchaseOrderApproval.status == "pending",
                )
                .group_by(PurchaseOrderApproval.purchase_order_id)
                .subquery()
            )
            purchase_rows = (
                db.session.query(PurchaseOrderApproval, PurchaseOrder)
                .join(
                    current_step,
                    and_(
                        PurchaseOrderApproval.purchase_order_id == current_step.c.order_id,
                        PurchaseOrderApproval.step_number == current_step.c.step_number,
                    ),
                )
                .join(
                    PurchaseOrder,
                    PurchaseOrder.id == PurchaseOrderApproval.purchase_order_id,
                )
                .filter(
                    PurchaseOrderApproval.tenant_id == tenant_id,
                    PurchaseOrderApproval.status == "pending",
                    PurchaseOrder.tenant_id == tenant_id,
                )
            )
            if not is_admin and roles:
                purchase_rows = purchase_rows.filter(
                    PurchaseOrderApproval.role_required.in_(roles)
                )
            elif not is_admin:
                purchase_rows = []
            if is_admin or roles:
                purchase_rows = (
                    purchase_rows.order_by(
                        PurchaseOrderApproval.created_at.asc(),
                        PurchaseOrderApproval.id.asc(),
                    )
                    .limit(200)
                    .all()
                )
            for approval, order in purchase_rows:
                supplier = order.supplier
                supplier_name = (
                    supplier.name
                    if supplier and supplier.tenant_id == tenant_id
                    else t("work.supplier", "مورد")
                )
                tasks.append({
                    "kind": "purchase",
                    "kind_label": t("work.purchases", "مشتريات"),
                    "title": t("work.purchase_approval", "اعتماد أمر شراء"),
                    "reference": order.po_number,
                    "description": f"{supplier_name} · {approval.role_required}",
                    "created_at": approval.created_at or order.submitted_at,
                    "href": f"/purchase-orders/{order.id}",
                })

        if current_user.can("hr.leaves.view") and current_user.can("hr.leaves.approve"):
            leaves = (
                LeaveRequest.query.options(joinedload(LeaveRequest.employee))
                .filter_by(tenant_id=tenant_id, status="pending")
                .order_by(LeaveRequest.created_at.asc(), LeaveRequest.id.asc())
                .limit(200)
                .all()
            )
            for leave in leaves:
                employee = leave.employee
                if not employee or employee.tenant_id != tenant_id:
                    continue
                tasks.append({
                    "kind": "leave",
                    "kind_label": t("work.people", "الموارد البشرية"),
                    "title": t("work.leave_approval", "مراجعة طلب إجازة"),
                    "reference": f"LV-{leave.id}",
                    "description": (
                        f"{employee.full_name} · {leave.start_date} – {leave.end_date}"
                    ),
                    "created_at": leave.created_at,
                    "href": "/hr/leaves",
                })

    tasks.sort(
        key=lambda task: task["created_at"] or datetime.min,
    )
    summary = {
        kind: sum(1 for task in tasks if task["kind"] == kind)
        for kind in ("sales", "purchase", "leave")
    }
    selected_kind = request.args.get("kind", "all")
    if selected_kind not in {"all", "sales", "purchase", "leave"}:
        selected_kind = "all"
    visible_tasks = (
        tasks if selected_kind == "all"
        else [task for task in tasks if task["kind"] == selected_kind]
    )
    return render_template(
        "dashboard/work.html",
        tasks=visible_tasks,
        summary=summary,
        total=len(tasks),
        selected_kind=selected_kind,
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
