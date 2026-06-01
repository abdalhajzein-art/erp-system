from flask import Blueprint, request, jsonify
from flask_login import login_required, current_user

from extensions import db
from modules.cycle_count.models.cycle_count_header_model import CycleCountHeader
from modules.cycle_count.models.cycle_count_line_model import CycleCountLine
from modules.cycle_count.services.cycle_count_service import CycleCountService

cycle_count_api = Blueprint("cycle_count_api", __name__, url_prefix="/api/cycle-count")

service = CycleCountService()


# ---------------------------------------------------------
# List headers
# ---------------------------------------------------------
@cycle_count_api.route("/", methods=["GET"])
@login_required
def list_headers():
    q = CycleCountHeader.query.filter_by(tenant_id=current_user.tenant_id)

    warehouse_id = request.args.get("warehouse_id", type=int)
    status = request.args.get("status")

    if warehouse_id:
        q = q.filter(CycleCountHeader.warehouse_id == warehouse_id)
    if status:
        q = q.filter(CycleCountHeader.status == status.upper())

    q = q.order_by(CycleCountHeader.created_at.desc())

    data = [h.to_dict() for h in q.all()]
    return jsonify({"data": data})


# ---------------------------------------------------------
# Get single header + lines
# ---------------------------------------------------------
@cycle_count_api.route("/<int:header_id>", methods=["GET"])
@login_required
def get_header(header_id):
    header = CycleCountHeader.query.filter_by(
        id=header_id,
        tenant_id=current_user.tenant_id
    ).first_or_404()

    lines = [l.to_dict() for l in header.lines]

    return jsonify({
        "header": header.to_dict(),
        "lines": lines
    })


# ---------------------------------------------------------
# Create header
# ---------------------------------------------------------
@cycle_count_api.route("/", methods=["POST"])
@login_required
def create_header():
    payload = request.get_json() or {}

    warehouse_id = payload.get("warehouse_id")
    note = payload.get("note")

    header = service.create_header(warehouse_id, note)
    return jsonify(header.to_dict()), 201


# ---------------------------------------------------------
# Add line
# ---------------------------------------------------------
@cycle_count_api.route("/<int:header_id>/add-line", methods=["POST"])
@login_required
def add_line(header_id):
    payload = request.get_json() or {}

    item_id = payload.get("item_id")
    counted_qty = payload.get("counted_qty")

    header = CycleCountHeader.query.filter_by(
        id=header_id,
        tenant_id=current_user.tenant_id
    ).first_or_404()

    line = service.add_line(header, item_id, counted_qty)
    return jsonify(line.to_dict()), 201


# ---------------------------------------------------------
# Update line
# ---------------------------------------------------------
@cycle_count_api.route("/line/<int:line_id>/update", methods=["POST"])
@login_required
def update_line(line_id):
    payload = request.get_json() or {}

    counted_qty = payload.get("counted_qty")

    line = CycleCountLine.query.filter_by(
        id=line_id,
        tenant_id=current_user.tenant_id
    ).first_or_404()

    line = service.update_line(line, counted_qty)
    return jsonify(line.to_dict())


# ---------------------------------------------------------
# Approve
# ---------------------------------------------------------
@cycle_count_api.route("/<int:header_id>/approve", methods=["POST"])
@login_required
def approve(header_id):
    header = CycleCountHeader.query.filter_by(
        id=header_id,
        tenant_id=current_user.tenant_id
    ).first_or_404()

    header = service.approve(header)
    return jsonify(header.to_dict())


# ---------------------------------------------------------
# Post
# ---------------------------------------------------------
@cycle_count_api.route("/<int:header_id>/post", methods=["POST"])
@login_required
def post(header_id):
    header = CycleCountHeader.query.filter_by(
        id=header_id,
        tenant_id=current_user.tenant_id
    ).first_or_404()

    header = service.post(header)
    return jsonify(header.to_dict())


# ---------------------------------------------------------
# Cancel
# ---------------------------------------------------------
@cycle_count_api.route("/<int:header_id>/cancel", methods=["POST"])
@login_required
def cancel(header_id):
    header = CycleCountHeader.query.filter_by(
        id=header_id,
        tenant_id=current_user.tenant_id
    ).first_or_404()

    header = service.cancel(header)
    return jsonify(header.to_dict())