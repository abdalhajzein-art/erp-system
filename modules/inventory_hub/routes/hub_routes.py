from flask import Blueprint, render_template, g, redirect, request
from flask_login import current_user
from flask_login import login_required
from rbac.middleware.access_control import permission_required

from modules.items.models.items_model import Item
from modules.warehouses.models.warehouses_model import Warehouse

bp = Blueprint(
    "inventory_hub",
    __name__,
    url_prefix="/inventory-hub",
    template_folder="templates",
    static_folder="static/inventory_hub",
    static_url_path="/static/inventory_hub"
)

# ---------------------------------------------------------
# الصفحة الرئيسية للـ Inventory Hub
# ---------------------------------------------------------
@bp.get("/")
@login_required
@permission_required("inventory.view")
def hub():
    # التنبيهات الذكية المشتركة (المرحلة 4): نفس اللوحة المعروضة في لوحة التحكم
    from modules.alerts.services.smart_alerts import build_smart_alerts

    tenant_id = getattr(g, "current_tenant_id", None) or getattr(current_user, "tenant_id", None)
    alerts = build_smart_alerts(tenant_id, limit=12) if tenant_id is not None else None
    return render_template("inventory_hub/hub.html", alerts=alerts)


# ---------------------------------------------------------
# Inventory Intelligence Routes
# ---------------------------------------------------------

def intelligence_page(page):
    # هذه الأقسام أجزاء تُحقن داخل مودال «ذكاء المخزون» عبر fetch.
    # الفتح المباشر كصفحة (تنقّل في المتصفح) يعيد المستخدم إلى المركز بدل صفحة بيضاء خام.
    if request.headers.get("Sec-Fetch-Mode") == "navigate":
        return redirect(f"/inventory-hub/?section={page}")
    return render_template(f"inventory_hub/intelligence/sections/{page}.html")


@bp.get("/intelligence/overview")
@login_required
@permission_required("inventory.view")
def intelligence_overview():
    return intelligence_page("overview")


@bp.get("/intelligence/movements")
@login_required
@permission_required("inventory.view")
def intelligence_movements():
    return intelligence_page("movements")


@bp.get("/intelligence/forecast")
@login_required
@permission_required("inventory.view")
def intelligence_forecast():
    return intelligence_page("forecast")


@bp.get("/intelligence/reorder-point")
@login_required
@permission_required("inventory.view")
def intelligence_reorder_point():
    return intelligence_page("reorder_point")


@bp.get("/intelligence/safety-stock")
@login_required
@permission_required("inventory.view")
def intelligence_safety_stock():
    return intelligence_page("safety_stock")


@bp.get("/intelligence/demand-planning")
@login_required
@permission_required("inventory.view")
def intelligence_demand_planning():
    return intelligence_page("demand_planning")


@bp.get("/intelligence/aging")
@login_required
@permission_required("inventory.view")
def intelligence_aging():
    return intelligence_page("aging")


@bp.get("/intelligence/abc")
@login_required
@permission_required("inventory.view")
def intelligence_abc():
    return intelligence_page("abc")


@bp.get("/intelligence/reservations")
@login_required
@permission_required("inventory.view")
def intelligence_reservations():
    return intelligence_page("reservations")


@bp.get("/intelligence/shipments")
@login_required
@permission_required("inventory.view")
def intelligence_shipments():
    return intelligence_page("shipments")


@bp.get("/intelligence/receiving")
@login_required
@permission_required("inventory.view")
def intelligence_receiving():
    return intelligence_page("receiving")


@bp.get("/intelligence/transfers")
@login_required
@permission_required("inventory.view")
def intelligence_transfers():
    return intelligence_page("transfers")


@bp.get("/intelligence/adjustments")
@login_required
@permission_required("inventory.view")
def intelligence_adjustments():
    return intelligence_page("adjustments")


@bp.get("/intelligence/corrections")
@login_required
@permission_required("inventory.view")
def intelligence_corrections():
    return intelligence_page("corrections")


@bp.get("/intelligence/cycle-count")
@login_required
@permission_required("inventory.view")
def intelligence_cycle_count():
    return intelligence_page("cycle_count")


@bp.get("/intelligence/reversals")
@login_required
@permission_required("inventory.view")
def intelligence_reversals():
    return intelligence_page("reversals")


@bp.get("/intelligence/audit")
@login_required
@permission_required("inventory.view")
def intelligence_audit():
    return intelligence_page("audit")
    
    
# ---------------------------------------------------------
# Operations Modals (Stock Operations inside the Hub)
# ---------------------------------------------------------
@bp.get("/operations/movement-add")
@login_required
@permission_required("inventory.view")
def op_movement_add():

    tenant_id = g.current_tenant_id

    # القالب inventory_hub/operation/movement_add.html غير موجود؛ إضافة الحركة تتم عبر مودال الحركات في المركز
    return redirect("/inventory-hub/")
    
# ---------------------------------------------------------
# Snapshot API
# ---------------------------------------------------------
from flask import request, jsonify
from modules.inventory_hub.services.snapshot_service import SnapshotService


@bp.get("/api/inventory/snapshot")
@login_required
@permission_required("inventory.view")
def api_snapshot():
    tenant_id = current_user.tenant_id

    warehouse = request.args.get("warehouse")
    item = request.args.get("item")

    data = SnapshotService.get_snapshot(
        tenant_id=tenant_id,
        warehouse_id=warehouse,
        item_query=item
    )

    return jsonify({"ok": True, "items": data})    