from flask import Blueprint, request, jsonify
from extensions import db

from modules.shipments.services.shipment_service import ShipmentService

shipment_api = Blueprint("shipment_api", __name__, url_prefix="/api/shipments")


# ============================================================
#   إنشاء مستند شحن جديد
# ============================================================
@shipment_api.post("/create")
def create_shipment():
    data = request.json or {}

    customer_id = data.get("customer_id")
    warehouse_id = data.get("warehouse_id")
    note = data.get("note")

    if not warehouse_id:
        return jsonify({"error": "warehouse_id مطلوب"}), 400

    header = ShipmentService.create_shipment(
        customer_id=customer_id,
        warehouse_id=warehouse_id,
        note=note
    )

    return jsonify({"shipment": header.to_dict()}), 201


# ============================================================
#   إضافة سطور الشحن
# ============================================================
@shipment_api.post("/<int:shipment_id>/add-lines")
def add_lines(shipment_id):
    data = request.json or {}
    lines = data.get("lines")

    if not lines:
        return jsonify({"error": "lines مطلوب"}), 400

    try:
        header = ShipmentService.add_lines(shipment_id, lines)
        return jsonify({"shipment": header.to_dict()})
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 400


# ============================================================
#   تأكيد الشحن (OUT)
# ============================================================
@shipment_api.post("/<int:shipment_id>/confirm")
def confirm_shipment(shipment_id):
    try:
        header = ShipmentService.confirm_shipment(shipment_id)
        return jsonify({"shipment": header.to_dict()})
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 400


# ============================================================
#   إلغاء الشحن
# ============================================================
@shipment_api.post("/<int:shipment_id>/cancel")
def cancel_shipment(shipment_id):
    try:
        header = ShipmentService.cancel_shipment(shipment_id)
        return jsonify({"shipment": header.to_dict()})
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 400


# ============================================================
#   جلب مستند شحن
# ============================================================
@shipment_api.get("/<int:shipment_id>")
def get_shipment(shipment_id):
    header = ShipmentService.get_shipment(shipment_id)
    if not header:
        return jsonify({"error": "Shipment not found"}), 404

    return jsonify({"shipment": header.to_dict()})