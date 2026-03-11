from flask import render_template, jsonify
from . import global_edit_modal_bp   # ← ضروري جدًا، يجب أن يكون أول استيراد

from blueprints.purchase_orders.services import get_purchase_order
from blueprints.items.services import get_item_by_id
from blueprints.suppliers.services import get_supplier
from blueprints.warehouses.services import get_warehouse
from models.suppliers import Supplier
from models.warehouses import Warehouse


@global_edit_modal_bp.route("/<entity>/<int:entity_id>")
def load_edit_modal(entity, entity_id):
    context = {"entity": entity}

    # ============================
    # Purchase Order
    # ============================
    if entity == "po":
        po = get_purchase_order(entity_id)
        if not po:
            return jsonify({"error": "Purchase Order not found"}), 404

        context["po"] = po
        context["items"] = po.items
        context["suppliers"] = Supplier.query.all()
        context["warehouses"] = Warehouse.query.all()

        return render_template("purchase_orders/partials/po.html", **context)

    # ============================
    # Item
    # ============================
    elif entity == "item":
        item = get_item_by_id(entity_id)
        if not item:
            return jsonify({"error": "Item not found"}), 404

        context["item"] = item
        return render_template("purchase_orders/partials/item.html", **context)

    # ============================
    # Supplier
    # ============================
    elif entity == "supplier":
        supplier = get_supplier(entity_id)
        if not supplier:
            return jsonify({"error": "Supplier not found"}), 404

        context["supplier"] = supplier
        return render_template("purchase_orders/partials/supplier.html", **context)

    # ============================
    # Warehouse
    # ============================
    elif entity == "warehouse":
        warehouse = get_warehouse(entity_id)
        if not warehouse:
            return jsonify({"error": "Warehouse not found"}), 404

        context["warehouse"] = warehouse
        return render_template("purchase_orders/partials/warehouse.html", **context)

    # ============================
    # Unknown Entity
    # ============================
    return jsonify({"error": "Unknown entity type"}), 400