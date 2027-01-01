from datetime import datetime
from flask import Blueprint, jsonify, render_template, request

from extensions import db
from modules.tenants.models.tenant_model import Tenant
from modules.items.models.items_model import Item
from modules.warehouses.models.warehouses_model import Warehouse
from modules.inventory.models.inventory_model import InventoryItem
from modules.inventory.models.stock_movement_model import StockMovement
from modules.pos.models.pos_model import PosSale


ecommerce_bp = Blueprint(
    "ecommerce",
    __name__,
    url_prefix="/store",
    template_folder="../templates",
)


def _next_receipt_no(tenant_id):
    last = PosSale.query.filter_by(tenant_id=tenant_id).order_by(PosSale.id.desc()).first()
    return f"WEB-{tenant_id}-{((last.id if last else 0) + 1):06d}"


@ecommerce_bp.get("/<int:tenant_id>")
def catalog(tenant_id):
    tenant = db.session.get(Tenant, tenant_id)
    if not tenant or not tenant.is_active():
        return "المتجر غير متاح.", 404
    items = (
        Item.query.filter_by(tenant_id=tenant_id, status="active")
        .order_by(Item.name.asc())
        .all()
    )
    return render_template("ecommerce/catalog.html", tenant=tenant, items=items)


@ecommerce_bp.post("/<int:tenant_id>/checkout")
def checkout(tenant_id):
    tenant = db.session.get(Tenant, tenant_id)
    if not tenant or not tenant.is_active():
        return jsonify(error="store_unavailable"), 404
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(error="invalid_json"), 400
    raw_lines = payload.get("items")
    if not isinstance(raw_lines, list) or not raw_lines:
        return jsonify(error="cart_required"), 400

    warehouse = (
        Warehouse.query.filter_by(tenant_id=tenant_id, is_archived=False)
        .order_by(Warehouse.id.asc())
        .first()
    )
    if not warehouse:
        return jsonify(error="warehouse_required"), 400

    verified = []
    subtotal = 0.0
    for line in raw_lines:
        if not isinstance(line, dict):
            continue
        try:
            item_id = int(line.get("id"))
            qty = float(line.get("qty") or 0)
        except (TypeError, ValueError):
            continue
        if qty <= 0:
            continue
        item = Item.query.filter_by(id=item_id, tenant_id=tenant_id, status="active").first()
        if not item:
            continue
        inventory = InventoryItem.query.filter_by(
            tenant_id=tenant_id,
            item_id=item.id,
            warehouse_id=warehouse.id,
        ).first()
        available = float(inventory.on_hand or 0) if inventory else 0.0
        if available + 1e-9 < qty:
            return jsonify(error="insufficient_stock", item_id=item.id), 409
        price = float(item.base_price or 0)
        line_total = round(price * qty, 2)
        subtotal += line_total
        verified.append({
            "id": item.id,
            "code": item.code,
            "name": item.name,
            "qty": qty,
            "price": price,
            "total": line_total,
        })
    if not verified:
        return jsonify(error="cart_required"), 400

    total = round(subtotal, 2)
    sale = PosSale(
        tenant_id=tenant_id,
        receipt_no=_next_receipt_no(tenant_id),
        warehouse_id=warehouse.id,
        cashier_id=None,
        payment_method=str(payload.get("payment_method") or "cash"),
        subtotal=total,
        discount=0.0,
        total=total,
        paid=total if payload.get("payment_method") in {"cash", "transfer"} else 0.0,
        change_due=0.0,
        items_json=verified,
    )
    db.session.add(sale)
    db.session.flush()

    for line in verified:
        inventory = InventoryItem.query.filter_by(
            tenant_id=tenant_id,
            item_id=line["id"],
            warehouse_id=warehouse.id,
        ).first()
        before = float(inventory.on_hand or 0)
        inventory.on_hand = before - line["qty"]
        db.session.add(StockMovement(
            tenant_id=tenant_id,
            item_id=line["id"],
            warehouse_id=warehouse.id,
            movement_type="OUT",
            quantity=line["qty"],
            reference_type="ecommerce_sale",
            reference_id=sale.id,
            note=f"صرف من طلب متجر {sale.receipt_no}",
            on_hand_before=before,
            on_hand_after=before - line["qty"],
        ))
    db.session.commit()
    return jsonify(
        ok=True,
        receipt_no=sale.receipt_no,
        sale_id=sale.id,
        total=sale.total,
    ), 201
