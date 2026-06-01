from flask import Blueprint, render_template, request
from modules.receiving.services.receiving_service import ReceivingService
from modules.purchase_orders.models.purchase_order_model import PurchaseOrder

receiving_pages = Blueprint("receiving_pages", __name__)


# ============================================================
#   صفحة إنشاء استلام من أمر شراء
# ============================================================
@receiving_pages.route("/receiving/create/<int:po_id>")
def receiving_create_page(po_id):
    po = PurchaseOrder.query.get(po_id)
    if not po:
        return "أمر الشراء غير موجود", 404

    # إنشاء استلام جديد
    header = ReceivingService.create_from_po(po_id)

    return render_template(
        "receiving/index.html",
        receiving_id=header.id,
        po=po
    )


# ============================================================
#   صفحة عرض استلام
# ============================================================
@receiving_pages.route("/receiving/view/<int:receiving_id>")
def receiving_view_page(receiving_id):
    header = ReceivingService.get_receiving(receiving_id)
    if not header:
        return "الاستلام غير موجود", 404

    return render_template(
        "receiving/index.html",
        receiving_id=header.id,
        po=header.po
    )