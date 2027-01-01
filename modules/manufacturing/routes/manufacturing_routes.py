from datetime import datetime

from flask import Blueprint, flash, g, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from extensions import db
from modules.items.models.items_model import Item
from modules.warehouses.models.warehouses_model import Warehouse
from modules.inventory.models.inventory_model import InventoryItem
from modules.inventory.models.stock_movement_model import StockMovement
from modules.manufacturing.models.manufacturing_model import Bom, BomLine, WorkOrder


manufacturing_bp = Blueprint(
    "manufacturing",
    __name__,
    url_prefix="/manufacturing",
    template_folder="../templates",
)


def _tenant_id():
    return getattr(g, "current_tenant_id", None) or getattr(current_user, "tenant_id", None)


def _next_reference(tenant_id):
    count = WorkOrder.query.filter_by(tenant_id=tenant_id).count()
    return f"MO-{tenant_id}-{count + 1:06d}"


@manufacturing_bp.route("/")
@login_required
def index():
    tenant_id = _tenant_id()
    boms = Bom.query.filter_by(tenant_id=tenant_id).order_by(Bom.id.desc()).all() if tenant_id else []
    work_orders = WorkOrder.query.filter_by(tenant_id=tenant_id).order_by(WorkOrder.id.desc()).all() if tenant_id else []
    items = Item.query.filter_by(tenant_id=tenant_id, status="active").order_by(Item.name).all() if tenant_id else []
    warehouses = Warehouse.query.filter_by(tenant_id=tenant_id, is_archived=False).all() if tenant_id else []
    return render_template(
        "manufacturing/index.html",
        boms=boms,
        work_orders=work_orders,
        items=items,
        warehouses=warehouses,
    )


@manufacturing_bp.route("/boms", methods=["POST"])
@login_required
def create_bom():
    tenant_id = _tenant_id()
    if not tenant_id:
        flash("لا توجد شركة محددة.", "error")
        return redirect(url_for("manufacturing.index"))
    product_id = request.form.get("product_item_id", type=int)
    name = (request.form.get("name") or "").strip()
    quantity = request.form.get("quantity", type=float) or 1.0
    component_ids = request.form.getlist("component_item_id")
    component_qtys = request.form.getlist("component_quantity")
    product = Item.query.filter_by(id=product_id, tenant_id=tenant_id).first()
    if not product or not name or quantity <= 0:
        flash("بيانات قائمة المواد غير صالحة.", "error")
        return redirect(url_for("manufacturing.index"))

    bom = Bom(
        tenant_id=tenant_id,
        product_item_id=product.id,
        name=name,
        quantity=quantity,
    )
    db.session.add(bom)
    db.session.flush()
    valid_lines = 0
    for component_id, component_qty in zip(component_ids, component_qtys):
        try:
            component_id = int(component_id)
            component_qty = float(component_qty)
        except (TypeError, ValueError):
            continue
        component = Item.query.filter_by(id=component_id, tenant_id=tenant_id).first()
        if component and component_qty > 0:
            db.session.add(BomLine(
                tenant_id=tenant_id,
                bom_id=bom.id,
                component_item_id=component.id,
                quantity=component_qty,
            ))
            valid_lines += 1
    if valid_lines == 0:
        db.session.rollback()
        flash("يجب إضافة مكوّن واحد على الأقل.", "error")
        return redirect(url_for("manufacturing.index"))
    db.session.commit()
    flash("تم إنشاء قائمة المواد.", "success")
    return redirect(url_for("manufacturing.index"))


@manufacturing_bp.route("/work-orders", methods=["POST"])
@login_required
def create_work_order():
    tenant_id = _tenant_id()
    bom_id = request.form.get("bom_id", type=int)
    warehouse_id = request.form.get("warehouse_id", type=int)
    quantity = request.form.get("quantity", type=float) or 0
    bom = Bom.query.filter_by(id=bom_id, tenant_id=tenant_id).first() if tenant_id else None
    warehouse = Warehouse.query.filter_by(id=warehouse_id, tenant_id=tenant_id).first() if tenant_id else None
    if not bom or not warehouse or quantity <= 0:
        flash("بيانات أمر الإنتاج غير صالحة.", "error")
        return redirect(url_for("manufacturing.index"))
    order = WorkOrder(
        tenant_id=tenant_id,
        bom_id=bom.id,
        warehouse_id=warehouse.id,
        quantity=quantity,
        reference=_next_reference(tenant_id),
        notes=(request.form.get("notes") or "").strip() or None,
    )
    db.session.add(order)
    db.session.commit()
    flash("تم إنشاء أمر الإنتاج.", "success")
    return redirect(url_for("manufacturing.index"))


@manufacturing_bp.route("/work-orders/<int:order_id>/complete", methods=["POST"])
@login_required
def complete_work_order(order_id):
    tenant_id = _tenant_id()
    order = WorkOrder.query.filter_by(id=order_id, tenant_id=tenant_id).first_or_404()
    if order.status == "completed":
        flash("أمر الإنتاج مكتمل بالفعل.", "success")
        return redirect(url_for("manufacturing.index"))

    bom = db.session.get(Bom, order.bom_id)
    if not bom:
        flash("قائمة المواد غير موجودة.", "error")
        return redirect(url_for("manufacturing.index"))
    multiplier = order.quantity / bom.quantity
    bom_lines = BomLine.query.filter_by(bom_id=bom.id, tenant_id=tenant_id).all()

    for line in bom_lines:
        required = line.quantity * multiplier * (1 + (line.scrap_percent or 0) / 100.0)
        inventory = InventoryItem.query.filter_by(
            tenant_id=tenant_id,
            item_id=line.component_item_id,
            warehouse_id=order.warehouse_id,
        ).first()
        before = float(inventory.on_hand or 0) if inventory else 0.0
        if before + 1e-9 < required:
            flash("لا يتوفر رصيد كافٍ لإكمال أمر الإنتاج.", "error")
            return redirect(url_for("manufacturing.index"))

    for line in bom_lines:
        required = line.quantity * multiplier * (1 + (line.scrap_percent or 0) / 100.0)
        inventory = InventoryItem.query.filter_by(
            tenant_id=tenant_id,
            item_id=line.component_item_id,
            warehouse_id=order.warehouse_id,
        ).first()
        before = float(inventory.on_hand or 0)
        inventory.on_hand = before - required
        db.session.add(StockMovement(
            tenant_id=tenant_id,
            item_id=line.component_item_id,
            warehouse_id=order.warehouse_id,
            movement_type="OUT",
            quantity=required,
            reference_type="manufacturing_work_order",
            reference_id=order.id,
            note=f"صرف مكوّنات لإنتاج {order.reference}",
            on_hand_before=before,
            on_hand_after=before - required,
        ))

    finished = InventoryItem.query.filter_by(
        tenant_id=tenant_id,
        item_id=bom.product_item_id,
        warehouse_id=order.warehouse_id,
    ).first()
    before_finished = float(finished.on_hand or 0) if finished else 0.0
    if finished:
        finished.on_hand = before_finished + order.quantity
    else:
        finished = InventoryItem(
            tenant_id=tenant_id,
            item_id=bom.product_item_id,
            warehouse_id=order.warehouse_id,
            on_hand=order.quantity,
        )
        db.session.add(finished)
    db.session.add(StockMovement(
        tenant_id=tenant_id,
        item_id=bom.product_item_id,
        warehouse_id=order.warehouse_id,
        movement_type="IN",
        quantity=order.quantity,
        reference_type="manufacturing_work_order",
        reference_id=order.id,
        note=f"استلام إنتاج تام من {order.reference}",
        on_hand_before=before_finished,
        on_hand_after=before_finished + order.quantity,
    ))
    order.status = "completed"
    order.completed_at = datetime.utcnow()
    db.session.commit()
    flash("تم إكمال أمر الإنتاج وتحديث المخزون.", "success")
    return redirect(url_for("manufacturing.index"))
