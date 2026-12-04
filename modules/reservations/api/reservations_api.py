from flask import Blueprint, request, jsonify
from flask_login import login_required
from extensions import db
from modules.reservations.services.reservations_service import ReservationService
from modules.reservations.models.reservations_model import Reservation
from modules.tenants.utils import current_tenant_id
from rbac.middleware.access_control import permission_required

reservations_api = Blueprint("reservations_api", __name__, url_prefix="/api/reservations")
service = ReservationService()


# ============================
# 1) عرض كل الحجوزات (للواجهة)
# 🔒 محمي: كانت مكشوفة بلا توثيق — تسريب بيانات مخزون كل المستأجرين
# ============================
@reservations_api.route("/", methods=["GET"])
@login_required
@permission_required("inventory.view")
def list_reservations():
    reservations = Reservation.query.all()
    return jsonify([r.to_dict() for r in reservations])


# ============================
# 2) إنشاء حجز
# 🔒 محمي — كان مكشوفاً ويثق بـ tenant_id من الحمولة (حقن عبر المستأجرين)
# ============================
@reservations_api.route("/reserve", methods=["POST"])
@login_required
@permission_required("inventory.add")
def reserve_item():
    data = request.get_json(silent=True) or {}
    order_item_id = data.get("order_item_id")
    qty = data.get("qty")

    # 🔒 أمن: tenant_id من الجلسة فقط — لا يُؤتمن من الحمولة
    tenant_id = current_tenant_id()

    try:
        reservation = service.create_reservation(order_item_id, qty, tenant_id)
        db.session.commit()
        return jsonify({"status": "success", "reservation": reservation.to_dict()})
    except Exception as e:
        db.session.rollback()
        return jsonify({"status": "error", "message": str(e)}), 400


# ============================
# 3) إلغاء حجز
# 🔒 محمي بنفس الطريقة
# ============================
@reservations_api.route("/unreserve", methods=["POST"])
@login_required
@permission_required("inventory.add")
def unreserve_item():
    data = request.get_json(silent=True) or {}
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
# 🔒 محمي: بيانات مخزون
# ============================
@reservations_api.route("/order/<int:order_id>")
@login_required
@permission_required("inventory.view")
def get_order_reservations(order_id):
    reservations = service.get_reservations_by_order(order_id)
    return jsonify([r.to_dict() for r in reservations])


# ============================
# 5) حجوزات حسب الصنف
# 🔒 محمي: بيانات مخزون
# ============================
@reservations_api.route("/item/<int:item_id>")
@login_required
@permission_required("inventory.view")
def get_item_reservations(item_id):
    reservations = service.get_reservations_by_item(item_id)
    return jsonify([r.to_dict() for r in reservations])
