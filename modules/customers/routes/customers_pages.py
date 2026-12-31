from flask import Blueprint, render_template, jsonify, g, session
from flask_login import current_user
from flask_login import login_required
from rbac.middleware.access_control import permission_required
import json

from modules.tenants.models.tenant_model import Tenant

bp = Blueprint(
    "customers_pages",
    __name__,
    url_prefix="/customers",
    template_folder="../templates/customers",
    static_folder="../static/customers",
    static_url_path="/static/customers"
)

# ============================================================
# LISTING PAGE
# ============================================================
@bp.get("/")
@login_required
@permission_required("customers.view")
def index():
    tenant = Tenant.get_current()
    settings = tenant.get_settings()

    tenant_profile_json = json.dumps(settings, ensure_ascii=False)

    cust_kpis = {"total": 0, "active": 0, "archived": 0, "orders": 0}
    try:
        from modules.customers.models.customers_model import Customer
        tid = getattr(g, "current_tenant_id", None) or session.get("current_tenant_id") or getattr(current_user, "tenant_id", None)
        if tid is not None:
            q = Customer.query.filter_by(tenant_id=int(tid))
            all_c = q.all()
            cust_kpis["total"] = len(all_c)
            cust_kpis["archived"] = sum(1 for c in all_c if getattr(c, "is_archived", False))
            cust_kpis["active"] = cust_kpis["total"] - cust_kpis["archived"]
        try:
            from modules.sales_orders.models.sales_orders_model import SalesOrder
            if tid is not None:
                cust_kpis["orders"] = SalesOrder.query.filter_by(tenant_id=int(tid)).count()
        except Exception:
            pass
    except Exception:
        pass

    return render_template(
        "customers/index.html",
        tenant_profile_json=tenant_profile_json,
        cust_kpis=cust_kpis,
    )

# ============================================================
# DYNAMIC CUSTOMER MODAL — DISABLED
# ============================================================
@bp.get("/dynamic/add")
@login_required
@permission_required("customers.add")
def dynamic_add_customer():
    return "dynamic_add_disabled", 200

# ============================================================
# TIMELINE PAGE
# ============================================================
@bp.get("/<int:customer_id>/timeline")
@login_required
@permission_required("customers.view")
def customer_timeline_page(customer_id):
    return render_template("customers/timeline.html", customer_id=customer_id)

# ============================================================
# TEMPLATE FOR DETAILS MODAL
# ============================================================
@bp.get("/details-modal-template")
@login_required
@permission_required("customers.view")
def details_modal_template():
    return render_template("customers/details_modal.html")
    
@bp.get("/<int:customer_id>/report-data")
@login_required
@permission_required("customers.view")
def customer_report_data(customer_id):
    from modules.customers.services.customers_service import get_customer_report_data
    data = get_customer_report_data(customer_id)
    return jsonify({"ok": True, "report": data})    
    
    