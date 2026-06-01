from flask import Blueprint, request, jsonify
from flask_login import login_required, current_user

from extensions import db
from modules.expiry_damage.models.expiry_damage_model import ExpiryDamage
from modules.expiry_damage.services.expiry_damage_service import ExpiryDamageService

expiry_damage_api = Blueprint("expiry_damage_api", __name__, url_prefix="/api/expiry-damage")

service = ExpiryDamageService()


# ---------------------------------------------------------
# List
# ---------------------------------------------------------
@expiry_damage_api.route("/", methods=["GET"])
@login_required
def list_expiry_damage():
    q = ExpiryDamage.query.filter_by(tenant_id=current_user.tenant_id)

    # optional filters
    item_id = request.args.get("item_id", type=int)
    warehouse_id = request.args.get("warehouse_id", type=int)
    reason = request.args.get("reason")
    status = request.args.get("status")

    if item_id:
        q = q.filter(ExpiryDamage.item_id == item_id)
    if warehouse_id:
        q = q.filter(ExpiryDamage.warehouse_id == warehouse_id)
    if reason:
        q = q.filter(ExpiryDamage.reason == reason.upper())
    if status:
        q = q.filter(ExpiryDamage.status == status.upper())

    q = q.order_by(ExpiryDamage.created_at.desc())

    data = [obj.to_dict() for obj in q.all()]
    return jsonify({"data": data})


# ---------------------------------------------------------
# Get single
# ---------------------------------------------------------
@expiry_damage_api.route("/<int:obj_id>", methods=["GET"])
@login_required
def get_expiry_damage(obj_id):
    obj = ExpiryDamage.query.filter_by(
        id=obj_id,
        tenant_id=current_user.tenant_id
    ).first_or_404()
    return jsonify(obj.to_dict())


# ---------------------------------------------------------
# Create
# ---------------------------------------------------------
@expiry_damage_api.route("/", methods=["POST"])
@login_required
def create_expiry_damage():
    payload = request.get_json() or {}

    item_id = payload.get("item_id")
    warehouse_id = payload.get("warehouse_id")
    qty = payload.get("qty")
    reason = payload.get("reason")
    note = payload.get("note")

    obj = service.create(
        item_id=item_id,
        warehouse_id=warehouse_id,
        qty=qty,
        reason=reason,
        note=note
    )

    return jsonify(obj.to_dict()), 201


# ---------------------------------------------------------
# Approve
# ---------------------------------------------------------
@expiry_damage_api.route("/<int:obj_id>/approve", methods=["POST"])
@login_required
def approve_expiry_damage(obj_id):
    obj = ExpiryDamage.query.filter_by(
        id=obj_id,
        tenant_id=current_user.tenant_id
    ).first_or_404()

    obj = service.approve(obj)
    return jsonify(obj.to_dict())


# ---------------------------------------------------------
# Post
# ---------------------------------------------------------
@expiry_damage_api.route("/<int:obj_id>/post", methods=["POST"])
@login_required
def post_expiry_damage(obj_id):
    obj = ExpiryDamage.query.filter_by(
        id=obj_id,
        tenant_id=current_user.tenant_id
    ).first_or_404()

    obj = service.post(obj)
    return jsonify(obj.to_dict())


# ---------------------------------------------------------
# Cancel
# ---------------------------------------------------------
@expiry_damage_api.route("/<int:obj_id>/cancel", methods=["POST"])
@login_required
def cancel_expiry_damage(obj_id):
    obj = ExpiryDamage.query.filter_by(
        id=obj_id,
        tenant_id=current_user.tenant_id
    ).first_or_404()

    obj = service.cancel(obj)
    return jsonify(obj.to_dict())