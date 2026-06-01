from flask import Blueprint, render_template, jsonify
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

    return render_template(
        "customers/index.html",
        tenant_profile_json=tenant_profile_json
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
    
    