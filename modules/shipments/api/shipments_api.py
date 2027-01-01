from flask import Blueprint, g, request, jsonify
from flask_login import current_user, login_required
from extensions import db

from modules.shipments.services.shipments_service import ShipmentService

shipment_api = Blueprint("shipment_api", __name__, url_prefix="/api/shipments")


# ============================================================
#   إنشاء مستند شحن جديد
# ============================================================
@shipment_api.post("/create")
@login_required
def create_shipment():
    data = request.json or {}

    customer_id = data.get("customer_id")
    warehouse_id = data.get("warehouse_id")
    note = data.get("note")

    if not warehouse_id:
        return jsonify({"error": "warehouse_id مطلوب"}), 400

    tenant_id = getattr(g, "current_tenant_id", None) or getattr(current_user, "tenant_id", None)
    if not tenant_id:
        return jsonify({"error": "tenant context مطلوب"}), 403

    try:
        header = ShipmentService.create_shipment(
            customer_id=customer_id,
            warehouse_id=warehouse_id,
            tenant_id=tenant_id,
            note=note
        )
    except Exception as exc:
        db.session.rollback()
        return jsonify({"error": str(exc)}), 400

    return jsonify({"shipment": header.to_dict()}), 201


# ============================================================
#   إضافة سطور الشحن
# ============================================================
@shipment_api.post("/<int:shipment_id>/add-lines")
@login_required
def add_lines(shipment_id):
    data = request.json or {}
    lines = data.get("lines")
    tenant_id = getattr(g, "current_tenant_id", None) or getattr(current_user, "tenant_id", None)
    if not tenant_id:
        return jsonify({"error": "tenant context مطلوب"}), 403

    if not lines:
        return jsonify({"error": "lines مطلوب"}), 400

    try:
        header = ShipmentService.add_lines(shipment_id, lines, tenant_id)
        return jsonify({"shipment": header.to_dict()})
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 400


# ============================================================
#   تأكيد الشحن (OUT)
# ============================================================
@shipment_api.post("/<int:shipment_id>/confirm")
@login_required
def confirm_shipment(shipment_id):
    tenant_id = getattr(g, "current_tenant_id", None) or getattr(current_user, "tenant_id", None)
    if not tenant_id:
        return jsonify({"error": "tenant context مطلوب"}), 403
    try:
        header = ShipmentService.confirm_shipment(shipment_id, tenant_id)
        return jsonify({"shipment": header.to_dict()})
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 400


# ============================================================
#   إلغاء الشحن
# ============================================================
@shipment_api.post("/<int:shipment_id>/cancel")
@login_required
def cancel_shipment(shipment_id):
    tenant_id = getattr(g, "current_tenant_id", None) or getattr(current_user, "tenant_id", None)
    if not tenant_id:
        return jsonify({"error": "tenant context مطلوب"}), 403
    try:
        header = ShipmentService.cancel_shipment(shipment_id, tenant_id)
        return jsonify({"shipment": header.to_dict()})
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 400


# ============================================================
#   جلب مستند شحن
# ============================================================
@shipment_api.get("/<int:shipment_id>")
@login_required
def get_shipment(shipment_id):
    tenant_id = getattr(g, "current_tenant_id", None) or getattr(current_user, "tenant_id", None)
    if not tenant_id:
        return jsonify({"error": "tenant context مطلوب"}), 403
    header = ShipmentService.get_shipment(shipment_id, tenant_id)
    if not header:
        return jsonify({"error": "Shipment not found"}), 404

    return jsonify({"shipment": header.to_dict()})