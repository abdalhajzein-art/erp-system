from flask import Blueprint, request, jsonify
from extensions import db
from modules.reservations.services.reservations_service import ReservationService
from modules.reservations.models.reservations_model import Reservation

reservations_api = Blueprint("reservations_api", __name__, url_prefix="/api/reservations")
service = ReservationService()


# ============================
# 1) عرض كل الحجوزات (للواجهة)
# ============================
@reservations_api.route("/", methods=["GET"])
def list_reservations():
    reservations = Reservation.query.all()
    return jsonify([r.to_dict() for r in reservations])


# ============================
# 2) إنشاء حجز
# ============================
@reservations_api.route("/reserve", methods=["POST"])
def reserve_item():
    data = request.json
    order_item_id = data.get("order_item_id")
    qty = data.get("qty")
    tenant_id = data.get("tenant_id")

    try:
        reservation = service.create_reservation(order_item_id, qty, tenant_id)
        db.session.commit()
        return jsonify({"status": "success", "reservation": reservation.to_dict()})
    except Exception as e:
        db.session.rollback()
        return jsonify({"status": "error", "message": str(e)}), 400


# ============================
# 3) إلغاء حجز
# ============================
@reservations_api.route("/unreserve", methods=["POST"])
def unreserve_item():
    data = request.json
    reservation_id = data.get("reservation_id")

    try:
        reservation = service.cancel_reservation(reservation_id)
        db.session.commit()
        return jsonify({"status": "success", "reservation": reservation.to_dict()})
    except Exception as e:
        db.session.rollback()
        return jsonify({"status": "error", "message": str(e)}), 400


# ============================
# 4) حجوزات حسب الطلب
# ============================
@reservations_api.route("/order/<int:order_id>")
def get_order_reservations(order_id):
    reservations = service.get_reservations_by_order(order_id)
    return jsonify([r.to_dict() for r in reservations])


# ============================
# 5) حجوزات حسب الصنف
# ============================
@reservations_api.route("/item/<int:item_id>")
def get_item_reservations(item_id):
    reservations = service.get_reservations_by_item(item_id)
    return jsonify([r.to_dict() for r in reservations])