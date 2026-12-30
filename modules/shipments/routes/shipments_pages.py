# ============================================================
#   Shipments HTML Pages (Completing previously stubbed UI)
# ============================================================

from flask import Blueprint, g, render_template, request
from flask_login import current_user, login_required

from modules.shipments.models.shipments_model import ShipmentHeader

bp = Blueprint(
    "shipments_pages",
    __name__,
    url_prefix="/shipments",
    template_folder="../templates/shipments",
)


@bp.route("/")
@login_required
def index():
    tenant_id = getattr(g, "current_tenant_id", None) or getattr(current_user, "tenant_id", None)
    status_filter = (request.args.get("status") or "").strip().lower()

    shipments = []
    if tenant_id:
        q = ShipmentHeader.query.filter_by(tenant_id=tenant_id)
        if status_filter in ("draft", "confirmed", "cancelled"):
            q = q.filter_by(status=status_filter)
        shipments = q.order_by(ShipmentHeader.id.desc()).limit(100).all()

    total_count = len(shipments)
    draft_count = sum(1 for s in shipments if s.status == "draft")
    confirmed_count = sum(1 for s in shipments if s.status == "confirmed")
    total_lines = sum(len(s.lines or []) for s in shipments)

    return render_template(
        "index.html",
        shipments=shipments,
        status_filter=status_filter,
        kpis={
            "total": total_count,
            "draft": draft_count,
            "confirmed": confirmed_count,
            "lines": total_lines,
        },
    )
