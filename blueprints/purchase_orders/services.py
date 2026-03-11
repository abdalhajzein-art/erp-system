from datetime import datetime, timedelta
from extensions import db
from sqlalchemy import func

from models.purchase_orders import (
    PurchaseOrder,
    PurchaseOrderItem,
    PurchaseOrderFile,
    PurchaseOrderTimeline,
    ALLOWED_CURRENCIES,
)
from models.suppliers import Supplier
from models.warehouses import Warehouse
from models.items import Item

from services.financial_transactions import add_transaction
from services.inventory_coordinator import InventoryCoordinator


STATUS_DRAFT = "DRAFT"
STATUS_APPROVED = "APPROVED"
STATUS_RECEIVED = "RECEIVED"
STATUS_CANCELLED = "CANCELLED"

STATUS_LABELS = {
    STATUS_DRAFT: "مسودة",
    STATUS_APPROVED: "معتمد",
    STATUS_RECEIVED: "مستلم",
    STATUS_CANCELLED: "ملغي",
}

ARABIC_STATUS_MAP = {
    "مسودة": "DRAFT",
    "معتمد": "APPROVED",
    "مستلم": "RECEIVED",
    "ملغي": "CANCELLED",
}


def generate_po_number():
    last_order = PurchaseOrder.query.order_by(PurchaseOrder.id.desc()).first()
    next_id = (last_order.id + 1) if last_order else 1
    year = datetime.utcnow().year
    return f"PO-{year}-{str(next_id).zfill(5)}"


def calculate_due_date(order_date, payment_terms):
    if payment_terms == "NET30":
        return order_date + timedelta(days=30)
    if payment_terms == "NET60":
        return order_date + timedelta(days=60)
    return order_date


def recalc_totals(order: PurchaseOrder):
    total = 0
    total_tax = 0

    for item in order.items:
        line_subtotal = max((item.quantity * item.unit_price) - (item.discount or 0), 0)

        line_tax_rate = item.tax_rate if item.tax_rate not in (None, 0) else (order.tax_rate or 0)
        item.tax_amount = (line_subtotal * line_tax_rate) / 100.0
        item.total_price = line_subtotal + item.tax_amount

        total += line_subtotal
        total_tax += item.tax_amount

    total_after_discount = max(total - (order.discount or 0), 0)
    order.tax_amount = total_tax if total_tax > 0 else (total_after_discount * (order.tax_rate or 0) / 100.0)
    grand_total = total_after_discount + order.tax_amount

    order.total_amount = total
    order.grand_total = grand_total

    rate = order.exchange_rate or 1.0
    order.base_amount = grand_total * rate

    order.updated_at = datetime.utcnow()

    db.session.commit()


def list_purchase_orders(filters=None):
    q = filters.get("q", "").strip() if filters else ""
    q_like = f"%{q}%" if q else None

    matching_suppliers = []
    if q:
        matching_suppliers = Supplier.query.filter(
            (Supplier.name.ilike(q_like)) |
            (Supplier.company.ilike(q_like)) |
            (Supplier.phone.ilike(q_like)) |
            (Supplier.tax_number.ilike(q_like))
        ).all()

    matching_warehouses = []
    if q:
        matching_warehouses = Warehouse.query.filter(
            Warehouse.name.ilike(q_like)
        ).all()

    matching_items_orders = []
    if q:
        matching_items_orders = (
            PurchaseOrderItem.query
            .join(PurchaseOrderItem.item)
            .filter(Item.name.ilike(q_like))
            .with_entities(PurchaseOrderItem.purchase_order_id)
            .all()
        )
        matching_items_orders = [row[0] for row in matching_items_orders]

    direct_po_query = PurchaseOrder.query

    if q:
        if q in ARABIC_STATUS_MAP:
            direct_po_query = direct_po_query.filter_by(status=ARABIC_STATUS_MAP[q])
        else:
            direct_po_query = direct_po_query.filter(
                (PurchaseOrder.po_number.ilike(q_like)) |
                (PurchaseOrder.notes.ilike(q_like)) |
                (PurchaseOrder.status.ilike(q_like)) |
                (PurchaseOrder.id.cast(db.String).ilike(q_like))
            )

    if filters:
        if filters.get("supplier"):
            direct_po_query = direct_po_query.filter_by(supplier_id=filters["supplier"])

        if filters.get("warehouse"):
            direct_po_query = direct_po_query.filter_by(warehouse_id=filters["warehouse"])

        if filters.get("status"):
            direct_po_query = direct_po_query.filter_by(status=filters["status"])

        if filters.get("date_from"):
            date_from = datetime.strptime(filters["date_from"], "%Y-%m-%d")
            direct_po_query = direct_po_query.filter(PurchaseOrder.order_date >= date_from)

        if filters.get("date_to"):
            date_to = datetime.strptime(filters["date_to"], "%Y-%m-%d") + timedelta(days=1)
            direct_po_query = direct_po_query.filter(PurchaseOrder.order_date < date_to)

        if filters.get("total_min"):
            direct_po_query = direct_po_query.filter(PurchaseOrder.grand_total >= float(filters["total_min"]))

        if filters.get("total_max"):
            direct_po_query = direct_po_query.filter(PurchaseOrder.grand_total <= float(filters["total_max"]))

    direct_po_results = direct_po_query.all()

    all_po_ids = set()

    for s in matching_suppliers:
        orders = PurchaseOrder.query.filter_by(supplier_id=s.id).all()
        for o in orders:
            all_po_ids.add(o.id)

    for w in matching_warehouses:
        orders = PurchaseOrder.query.filter_by(warehouse_id=w.id).all()
        for o in orders:
            all_po_ids.add(o.id)

    for po_id in matching_items_orders:
        all_po_ids.add(po_id)

    for o in direct_po_results:
        all_po_ids.add(o.id)

    all_purchase_orders = []
    if all_po_ids:
        all_purchase_orders = PurchaseOrder.query.filter(PurchaseOrder.id.in_(all_po_ids)).all()

    def serialize_po(o: PurchaseOrder):
        return {
            "id": o.id,
            "po_number": o.po_number,
            "po_type": getattr(o, "po_type", None),
            "supplier_name": o.supplier.name if o.supplier else None,
            "warehouse_name": o.warehouse.name if o.warehouse else None,
            "status": o.status,
            "status_label": STATUS_LABELS.get(o.status, o.status),
            "grand_total": float(o.grand_total or 0),
            "currency": o.currency,
            "date": o.order_date.strftime("%Y-%m-%d") if o.order_date else None,
        }

    suppliers_result = []
    for s in matching_suppliers:
        orders = PurchaseOrder.query.filter_by(supplier_id=s.id).all()
        suppliers_result.append({
            "id": s.id,
            "name": s.name,
            "company": s.company,
            "phone": s.phone,
            "orders": [serialize_po(o) for o in orders]
        })

    suppliers_result.sort(key=lambda x: len(x["orders"]), reverse=True)

    supplier_po_ids = {o["id"] for s in suppliers_result for o in s["orders"]}

    independent_pos = [
        serialize_po(o)
        for o in all_purchase_orders
        if o.id not in supplier_po_ids
    ]

    items_result = []
    if q:
        matching_items = Item.query.filter(
            Item.name.ilike(q_like)
        ).all()

        for it in matching_items:
            items_result.append({
                "id": it.id,
                "name": it.name or it.code or it.sku or "صنف بدون اسم",
                "code": it.code,
                "sku": getattr(it, "sku", None),
                "base_unit": getattr(it, "base_unit", None),
                "type": getattr(it, "type", None),
                "behavior": getattr(it, "behavior", None),
                "price": float(getattr(it, "base_price", 0) or 0),
            })

    warehouses_result = []
    for w in matching_warehouses:
        warehouses_result.append({
            "id": w.id,
            "name": w.name,
            "location": w.location
        })

    po_warehouses = []
    for o in all_purchase_orders:
        if o.warehouse:
            po_warehouses.append({
                "id": o.warehouse.id,
                "name": o.warehouse.name,
                "location": o.warehouse.location
            })

    po_warehouses_unique = {w["id"]: w for w in po_warehouses}.values()

    final_warehouses = warehouses_result if q else list(po_warehouses_unique)

    intent = None
    if q:
        has_suppliers = len(suppliers_result) > 0
        has_pos = len(all_purchase_orders) > 0
        has_items = len(items_result) > 0
        has_warehouses = len(warehouses_result) > 0

        if has_suppliers and not has_pos and not has_items and not has_warehouses:
            intent = "supplier"
        elif has_pos and not has_suppliers and not has_items and not has_warehouses:
            intent = "po"
        elif has_items and not has_suppliers and not has_pos and not has_warehouses:
            intent = "item"
        elif has_warehouses and not has_suppliers and not has_pos and not has_items:
            intent = "warehouse"
        else:
            intent = "mixed"

    stats = {
        "supplier_count": len(suppliers_result),
        "po_count": len(independent_pos) + sum(len(s["orders"]) for s in suppliers_result),
        "item_count": len(items_result),
        "warehouse_count": len(final_warehouses),
    }

    return {
        "suppliers": suppliers_result,
        "purchase_orders": independent_pos,
        "items": items_result,
        "warehouses": final_warehouses,
        "units": [],
        "intent": intent,
        "stats": stats,
    }


def get_purchase_order(order_id):
    return PurchaseOrder.query.get_or_404(order_id)


def create_purchase_order(data):
    date_str = data.get("date")
    order_date = datetime.strptime(date_str, "%Y-%m-%d") if date_str else datetime.utcnow()

    expected_date_str = data.get("expected_date")
    expected_date = datetime.strptime(expected_date_str, "%Y-%m-%d") if expected_date_str else None

    currency = data.get("currency", "SYP")
    if currency not in ALLOWED_CURRENCIES:
        currency = "SYP"

    payment_terms = data.get("payment_terms", "CASH")

    po_type = data.get("po_type", "STANDARD")
    exchange_rate = float(data.get("exchange_rate") or 1.0)

    order = PurchaseOrder(
        po_number=generate_po_number(),
        po_type=po_type,
        supplier_id=data.get("supplier_id"),
        warehouse_id=data.get("warehouse_id"),
        order_date=order_date,
        expected_date=expected_date,
        status=data.get("status") or STATUS_DRAFT,
        currency=currency,
        exchange_rate=exchange_rate,
        discount=float(data.get("discount") or 0),
        tax_rate=float(data.get("tax_rate") or 15),
        payment_terms=payment_terms,
        due_date=calculate_due_date(order_date, payment_terms),
        notes=data.get("notes"),
        internal_notes=data.get("internal_notes"),
        budget_line_id=data.get("budget_line_id"),
        contract_id=data.get("contract_id"),
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )

    db.session.add(order)
    db.session.commit()

    items_payload = data.get("items") or []
    line_number = 1
    for it in items_payload:
        name = it.get("name")
        qty = float(it.get("qty") or 0)
        price = float(it.get("price") or 0)

        if not name or qty <= 0 or price < 0:
            continue

        item_id = it.get("item_id")
        description = it.get("description") or name
        unit = it.get("unit")

        discount = float(it.get("discount") or 0)
        line_subtotal = max((qty * price) - discount, 0)
        tax_rate = float(it.get("tax_rate") or 0)
        tax_amount = (line_subtotal * tax_rate) / 100.0
        total_price = line_subtotal + tax_amount

        po_item = PurchaseOrderItem(
            purchase_order_id=order.id,
            item_id=item_id,
            line_number=line_number,
            unit=unit,
            quantity=qty,
            unit_price=price,
            discount=discount,
            tax_rate=tax_rate,
            tax_amount=tax_amount,
            total_price=total_price,
            description=description,
        )
        db.session.add(po_item)
        line_number += 1

    db.session.commit()
    recalc_totals(order)

    return order.id


def update_purchase_order(order_id, data):
    order = PurchaseOrder.query.get_or_404(order_id)

    if order.status == STATUS_RECEIVED:
        return False

    date_str = data.get("date")
    order_date = datetime.strptime(date_str, "%Y-%m-%d") if date_str else order.order_date

    expected_date_str = data.get("expected_date")
    expected_date = (
        datetime.strptime(expected_date_str, "%Y-%m-%d")
        if expected_date_str
        else order.expected_date
    )

    currency = data.get("currency", order.currency)
    if currency not in ALLOWED_CURRENCIES:
        currency = order.currency

    payment_terms = data.get("payment_terms", order.payment_terms)
    exchange_rate = float(data.get("exchange_rate") or order.exchange_rate or 1.0)

    order.po_type = data.get("po_type", order.po_type)
    order.supplier_id = data.get("supplier_id")
    order.warehouse_id = data.get("warehouse_id")
    order.order_date = order_date
    order.expected_date = expected_date
    order.currency = currency
    order.exchange_rate = exchange_rate
    order.discount = float(data.get("discount") or order.discount)
    order.tax_rate = float(data.get("tax_rate") or order.tax_rate)
    order.payment_terms = payment_terms
    order.due_date = calculate_due_date(order_date, payment_terms)
    order.notes = data.get("notes")
    order.internal_notes = data.get("internal_notes")
    order.status = data.get("status", order.status)
    order.budget_line_id = data.get("budget_line_id", order.budget_line_id)
    order.contract_id = data.get("contract_id", order.contract_id)
    order.updated_at = datetime.utcnow()

    db.session.commit()
    recalc_totals(order)
    return True


def delete_purchase_order(order_id):
    order = PurchaseOrder.query.get_or_404(order_id)

    if order.status == STATUS_RECEIVED:
        return False

    db.session.delete(order)
    db.session.commit()
    return True


def add_item_to_order(order_id, data):
    order = PurchaseOrder.query.get_or_404(order_id)

    if order.status == STATUS_RECEIVED:
        return False

    quantity = float(data.get("quantity") or 0)
    unit_price = float(data.get("unit_price") or 0)
    discount = float(data.get("discount") or 0)
    unit = data.get("unit")
    tax_rate = float(data.get("tax_rate") or 0)
    description = data.get("description")

    line_subtotal = max((quantity * unit_price) - discount, 0)
    tax_amount = (line_subtotal * tax_rate) / 100.0
    total_price = line_subtotal + tax_amount

    last_item = (
        PurchaseOrderItem.query
        .filter_by(purchase_order_id=order_id)
        .order_by(PurchaseOrderItem.line_number.desc())
        .first()
    )
    next_line_number = (last_item.line_number + 1) if last_item and last_item.line_number else 1

    item = PurchaseOrderItem(
        purchase_order_id=order_id,
        item_id=data.get("item_id"),
        line_number=next_line_number,
        unit=unit,
        quantity=quantity,
        unit_price=unit_price,
        discount=discount,
        tax_rate=tax_rate,
        tax_amount=tax_amount,
        total_price=total_price,
        description=description,
    )

    db.session.add(item)
    db.session.commit()
    recalc_totals(order)
    return True


def update_order_item(item_id, data):
    item = PurchaseOrderItem.query.get_or_404(item_id)
    order = item.purchase_order

    if order.status == STATUS_RECEIVED:
        return False

    quantity = float(data.get("quantity") or item.quantity)
    unit_price = float(data.get("unit_price") or item.unit_price)
    discount = float(data.get("discount") or item.discount)
    unit = data.get("unit", item.unit)
    tax_rate = float(data.get("tax_rate") or item.tax_rate or 0)
    description = data.get("description", item.description)

    line_subtotal = max((quantity * unit_price) - discount, 0)
    tax_amount = (line_subtotal * tax_rate) / 100.0
    total_price = line_subtotal + tax_amount

    item.quantity = quantity
    item.unit_price = unit_price
    item.discount = discount
    item.unit = unit
    item.tax_rate = tax_rate
    item.tax_amount = tax_amount
    item.total_price = total_price
    item.description = description

    db.session.commit()
    recalc_totals(order)
    return True


def delete_order_item(item_id):
    item = PurchaseOrderItem.query.get_or_404(item_id)
    order = item.purchase_order

    if order.status == STATUS_RECEIVED:
        return False

    db.session.delete(item)
    db.session.commit()
    recalc_totals(order)
    return True


def change_status(order_id, new_status):
    order = PurchaseOrder.query.get_or_404(order_id)
    order.status = new_status
    order.updated_at = datetime.utcnow()

    timeline = PurchaseOrderTimeline(
        purchase_order_id=order_id,
        action=f"تغيير الحالة إلى {new_status}",
        note=None
    )
    db.session.add(timeline)

    db.session.commit()
    return True


def approve_order(order_id):
    order = get_purchase_order(order_id)
    if order.status != STATUS_DRAFT:
        return False
    return change_status(order_id, STATUS_APPROVED)


def receive_order(order_id):
    order = get_purchase_order(order_id)

    if order.status != STATUS_APPROVED:
        return False

    if len(order.items) == 0:
        return False

    recalc_totals(order)
    order = get_purchase_order(order_id)

    inv = InventoryCoordinator()

    for item in order.items:
        inv.receive_po_item(order, item)

    change_status(order_id, STATUS_RECEIVED)

    add_transaction(
        operation_type="شراء",
        amount=-order.grand_total,
        reference_type="أمر شراء",
        reference_id=order.id,
        note=f"استلام أمر شراء {order.po_number}"
    )

    return True


def cancel_order(order_id):
    order = get_purchase_order(order_id)
    if order.status == STATUS_RECEIVED:
        return False
    return change_status(order_id, STATUS_CANCELLED)


def report_purchases(filters=None):
    query = PurchaseOrder.query

    if filters:
        if filters.get("supplier_id"):
            query = query.filter_by(supplier_id=filters["supplier_id"])

        if filters.get("warehouse_id"):
            query = query.filter_by(warehouse_id=filters["warehouse_id"])

        if filters.get("status"):
            query = query.filter_by(status=filters["status"])

        if filters.get("date_from"):
            date_from = datetime.strptime(filters["date_from"], "%Y-%m-%d")
            query = query.filter(PurchaseOrder.order_date >= date_from)

        if filters.get("date_to"):
            date_to = datetime.strptime(filters["date_to"], "%Y-%m-%d") + timedelta(days=1)
            query = query.filter(PurchaseOrder.order_date < date_to)

    orders = query.order_by(PurchaseOrder.order_date.desc()).all()

    results = []
    stats = {
        "total_orders": 0,
        "total_amount": 0,
        "total_tax": 0,
        "total_grand": 0,
        "draft": 0,
        "approved": 0,
        "received": 0,
        "cancelled": 0,
    }

    for o in orders:
        stats["total_orders"] += 1
        stats["total_amount"] += float(o.total_amount or 0)
        stats["total_tax"] += float(o.tax_amount or 0)
        stats["total_grand"] += float(o.grand_total or 0)
        stats[o.status.lower()] += 1

        results.append({
            "id": o.id,
            "po_number": o.po_number,
            "supplier_name": o.supplier.name,
            "warehouse_name": o.warehouse.name,
            "status": o.status,
            "status_label": STATUS_LABELS[o.status],
            "grand_total": float(o.grand_total),
            "currency": o.currency,
            "date": o.order_date.strftime("%Y-%m-%d"),
        })

    return results, stats


def get_order_files(order_id):
    return PurchaseOrderFile.query.filter_by(purchase_order_id=order_id).all()


def get_order_timeline(order_id):
    return PurchaseOrderTimeline.query.filter_by(purchase_order_id=order_id).order_by(
        PurchaseOrderTimeline.created_at.desc()
    ).all()


from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill


def export_purchase_order_to_excel(order_id):
    order = PurchaseOrder.query.get_or_404(order_id)

    wb = Workbook()
    sheet = wb.active
    sheet.title = "Purchase Order"

    sheet.merge_cells("A1:D1")
    sheet["A1"] = f"أمر شراء {order.po_number}"
    sheet["A1"].font = Font(size=16, bold=True)
    sheet["A1"].alignment = Alignment(horizontal="center")

    row = 3

    info = [
        ("رقم الطلب", order.po_number),
        ("نوع الطلب", getattr(order, "po_type", None)),
        ("الحالة", STATUS_LABELS[order.status]),
        ("تاريخ الطلب", order.order_date.strftime("%Y-%m-%d")),
        ("المورد", order.supplier.name),
        ("المستودع", order.warehouse.name),
        ("الإجمالي قبل الضريبة", order.total_amount),
        ("الضريبة", order.tax_amount),
        ("الإجمالي النهائي", order.grand_total),
        ("العملة", order.currency),
    ]

    for label, value in info:
        sheet[f"A{row}"] = label
        sheet[f"B{row}"] = value
        row += 1

    row += 2

    headers = ["الصنف", "الوحدة", "الكمية", "السعر", "الخصم", "ضريبة", "الإجمالي"]
    for col, h in enumerate(headers, start=1):
        cell = sheet.cell(row=row, column=col, value=h)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="0A2342")
        cell.alignment = Alignment(horizontal="center")

    row += 1

    for item in order.items:
        sheet.cell(row=row, column=1, value=item.item.name if item.item else item.description)
        sheet.cell(row=row, column=2, value=item.unit)
        sheet.cell(row=row, column=3, value=item.quantity)
        sheet.cell(row=row, column=4, value=item.unit_price)
        sheet.cell(row=row, column=5, value=item.discount)
        sheet.cell(row=row, column=6, value=item.tax_amount)
        sheet.cell(row=row, column=7, value=item.total_price)
        row += 1

    return wb


def get_warehouse_purchase_data(warehouse_id):
    warehouse = Warehouse.query.get(warehouse_id)
    if not warehouse:
        return None, []

    pos = (
        PurchaseOrder.query
        .filter_by(warehouse_id=warehouse_id)
        .order_by(PurchaseOrder.created_at.desc())
        .all()
    )

    return warehouse, pos


def get_purchase_order_details(order_id):
    order = PurchaseOrder.query.get_or_404(order_id)

    items = []
    for it in order.items:
        items.append({
            "id": it.id,
            "item_id": it.item_id,
            "name": it.item.name if it.item else it.description,
            "description": it.description,
            "unit": it.unit,
            "quantity": float(it.quantity or 0),
            "unit_price": float(it.unit_price or 0),
            "discount": float(it.discount or 0),
            "tax_rate": float(it.tax_rate or 0),
            "tax_amount": float(it.tax_amount or 0),
            "total_price": float(it.total_price or 0),
        })

    files = [
        {
            "id": f.id,
            "name": f.filename,
            "url": f.url,
            "size": f.size,
            "uploaded_at": f.uploaded_at,
            "uploader": getattr(f, "uploaded_by", None),
        }
        for f in get_order_files(order_id)
    ]

    timeline = [
        {
            "id": t.id,
            "action": t.action,
            "note": t.note,
            "created_at": t.created_at,
        }
        for t in get_order_timeline(order_id)
    ]

    order_data = {
        "id": order.id,
        "po_number": order.po_number,
        "po_type": getattr(order, "po_type", None),
        "status": order.status,
        "status_label": STATUS_LABELS.get(order.status, order.status),
        "order_date": order.order_date.strftime("%Y-%m-%d") if order.order_date else "",
        "expected_date": order.expected_date.strftime("%Y-%m-%d") if order.expected_date else "",
        "due_date": order.due_date.strftime("%Y-%m-%d") if order.due_date else "",
        "currency": order.currency,
        "exchange_rate": float(order.exchange_rate or 1),
        "discount": float(order.discount or 0),
        "tax_rate": float(order.tax_rate or 0),
        "tax_amount": float(order.tax_amount or 0),
        "total_amount": float(order.total_amount or 0),
        "grand_total": float(order.grand_total or 0),
        "payment_terms": order.payment_terms,
        "notes": order.notes,
        "internal_notes": order.internal_notes,
        "supplier": {
            "id": order.supplier.id if order.supplier else None,
            "name": order.supplier.name if order.supplier else None,
            "company": order.supplier.company if order.supplier else None,
        } if order.supplier else None,
        "warehouse": {
            "id": order.warehouse.id if order.warehouse else None,
            "name": order.warehouse.name if order.warehouse else None,
            "location": order.warehouse.location if order.warehouse else None,
        } if order.warehouse else None,
    }

    return {
        "order": order_data,
        "items": items,
        "files": files,
        "timeline": timeline,
    }


def get_purchase_order_extra(order_id):
    order = PurchaseOrder.query.get_or_404(order_id)

    return {
        "invoice_number": getattr(order, "invoice_number", None),
        "payment_status": getattr(order, "payment_status", None),
        "payment_date": getattr(order, "payment_date", None),
        "approved_by": getattr(order, "approved_by", None),
        "received_by": getattr(order, "received_by", None),
        "received_date": getattr(order, "received_date", None),
    }


def get_purchase_order_stats(order_id):
    order = PurchaseOrder.query.get_or_404(order_id)
    items = list(order.items or [])

    items_count = len(items)
    total_qty = sum(float(it.quantity or 0) for it in items)
    total_line_amount = sum(float(it.total_price or 0) for it in items)
    total_discount = sum(float(it.discount or 0) for it in items)

    unit_prices = [float(it.unit_price or 0) for it in items if (it.unit_price or 0) > 0]
    avg_unit_price = (sum(unit_prices) / len(unit_prices)) if unit_prices else 0
    max_unit_price = max(unit_prices) if unit_prices else 0
    min_unit_price = min(unit_prices) if unit_prices else 0

    files_count = len(get_order_files(order_id))
    timeline_count = len(get_order_timeline(order_id))

    return {
        "items_count": int(items_count),
        "total_quantity": float(total_qty),
        "total_line_amount": float(total_line_amount),
        "total_discount": float(total_discount),
        "avg_unit_price": float(avg_unit_price),
        "max_unit_price": float(max_unit_price),
        "min_unit_price": float(min_unit_price),
        "files_count": int(files_count),
        "timeline_count": int(timeline_count),
    }


def get_purchase_order_relations(order_id):
    base = get_purchase_order_details(order_id)

    return {
        "supplier": base["order"]["supplier"],
        "warehouse": base["order"]["warehouse"],
        "items": base["items"],
        "files": base["files"],
        "timeline": base["timeline"],
    }


def get_purchase_order_advanced(order_id):
    order = PurchaseOrder.query.get_or_404(order_id)
    items = list(order.items or [])

    total_qty = sum(float(it.quantity or 0) for it in items)
    top_item = None
    if items:
        top_item_obj = max(items, key=lambda it: float(it.quantity or 0))
        top_item = {
            "item_id": top_item_obj.item_id,
            "name": top_item_obj.item.name if top_item_obj.item else top_item_obj.description,
            "quantity": float(top_item_obj.quantity or 0),
        }

    unit_prices = [float(it.unit_price or 0) for it in items if (it.unit_price or 0) > 0]
    avg_unit_price = (sum(unit_prices) / len(unit_prices)) if unit_prices else 0
    max_unit_price = max(unit_prices) if unit_prices else 0
    min_unit_price = min(unit_prices) if unit_prices else 0

    supplier_stats = None
    if order.supplier_id:
        prev_orders_q = (
            PurchaseOrder.query
            .filter(PurchaseOrder.supplier_id == order.supplier_id)
            .filter(PurchaseOrder.id != order.id)
            .order_by(PurchaseOrder.order_date.desc())
        )
        prev_orders = prev_orders_q.limit(3).all()
        prev_count = prev_orders_q.count()
        prev_total = (
            db.session.query(func.sum(PurchaseOrder.grand_total))
            .filter(PurchaseOrder.supplier_id == order.supplier_id)
            .filter(PurchaseOrder.id != order.id)
            .scalar()
        ) or 0

        supplier_stats = {
            "previous_orders_count": int(prev_count),
            "previous_orders_total": float(prev_total),
            "previous_orders_avg": float(prev_total / prev_count) if prev_count > 0 else 0,
            "last_orders": [
                {
                    "id": o.id,
                    "po_number": o.po_number,
                    "date": o.order_date.strftime("%Y-%m-%d") if o.order_date else "",
                    "grand_total": float(o.grand_total or 0),
                }
                for o in prev_orders
            ],
        }

    warehouse_stats = None
    if order.warehouse_id:
        prev_wh_q = (
            PurchaseOrder.query
            .filter(PurchaseOrder.warehouse_id == order.warehouse_id)
            .filter(PurchaseOrder.id != order.id)
            .order_by(PurchaseOrder.order_date.desc())
        )
        prev_wh_orders = prev_wh_q.limit(3).all()
        prev_wh_count = prev_wh_q.count()
        prev_wh_total = (
            db.session.query(func.sum(PurchaseOrder.grand_total))
            .filter(PurchaseOrder.warehouse_id == order.warehouse_id)
            .filter(PurchaseOrder.id != order.id)
            .scalar()
        ) or 0

        warehouse_stats = {
            "previous_orders_count": int(prev_wh_count),
            "previous_orders_total": float(prev_wh_total),
            "previous_orders_avg": float(prev_wh_total / prev_wh_count) if prev_wh_count > 0 else 0,
            "last_orders": [
                {
                    "id": o.id,
                    "po_number": o.po_number,
                    "date": o.order_date.strftime("%Y-%m-%d") if o.order_date else "",
                    "grand_total": float(o.grand_total or 0),
                }
                for o in prev_wh_orders
            ],
        }

    today = datetime.utcnow().date()
    order_date = order.order_date.date() if order.order_date else None
    due_date = order.due_date.date() if order.due_date else None

    is_overdue = False
    days_until_due = None
    days_since_order = None

    if order_date:
        days_since_order = (today - order_date).days

    if due_date:
        days_until_due = (due_date - today).days
        is_overdue = days_until_due < 0

    return {
        "quantities": {
            "total_quantity": float(total_qty),
            "top_item": top_item,
        },
        "prices": {
            "avg_unit_price": float(avg_unit_price),
            "max_unit_price": float(max_unit_price),
            "min_unit_price": float(min_unit_price),
        },
        "supplier_history": supplier_stats,
        "warehouse_history": warehouse_stats,
        "time_analysis": {
            "order_date": order_date,
            "due_date": due_date,
            "days_since_order": days_since_order,
            "days_until_due": days_until_due,
            "is_overdue": is_overdue,
        },
    }


def get_purchase_order_fullview(order_id):
    base = get_purchase_order_details(order_id)
    extra = get_purchase_order_extra(order_id)
    stats = get_purchase_order_stats(order_id)
    relations = get_purchase_order_relations(order_id)
    advanced = get_purchase_order_advanced(order_id)

    return {
        "order_id": order_id,
        "overview": base["order"],
        "extra": extra,
        "stats": stats,
        "relations": relations,
        "advanced": advanced,
    }