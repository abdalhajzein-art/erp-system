from datetime import datetime
from extensions import db

# ============================
#   PURCHASE ORDERS
# ============================
from modules.purchase_orders.models.purchase_order_model import (
    PurchaseOrder,
    PurchaseOrderItem,
    PurchaseOrderFile,
    PurchaseOrderTimeline,
)
from modules.purchase_orders.models.purchase_return_model import (
    PurchaseReturnHeader,
    PurchaseReturnLine,
)

# ============================
#   MASTER DATA
# ============================
from modules.suppliers.models.suppliers_model import Supplier
from modules.items.models.items_model import Item
from modules.warehouses.models.warehouses_model import Warehouse

# ============================
#   RECEIVING
# ============================
from modules.receiving.models.receiving_header import ReceivingHeader
from modules.receiving.models.receiving_line import ReceivingLine

# ============================
#   SALES ORDERS + SHIPMENTS
# ============================
from modules.sales_orders.models.sales_orders_model import SalesOrderItem
from modules.shipments.models.shipments_model import ShipmentLine, ShipmentHeader


# ============================================================
#   DETAILS (Unified + JSON Safe)
# ============================================================

def get_purchase_order_details(order_id):
    order = PurchaseOrder.query.get_or_404(order_id)

    # ------------------------------------------------------------
    # Supplier
    # ------------------------------------------------------------
    supplier = None
    if order.supplier:
        supplier = {
            "id": order.supplier.id,
            "name": order.supplier.name,
            "company": getattr(order.supplier, "company", None),
            "phone": getattr(order.supplier, "phone", None),
            "sector": getattr(order.supplier, "sector", None),
        }

    # ------------------------------------------------------------
    # Warehouse
    # ------------------------------------------------------------
    warehouse = None
    if order.warehouse:
        warehouse = {
            "id": order.warehouse.id,
            "name": order.warehouse.name,
            "location": getattr(order.warehouse, "location", None),
        }

    # ------------------------------------------------------------
    # Receiving map per PO item (for received_qty / remaining_qty)
    # ------------------------------------------------------------
    lines = (
        ReceivingLine.query
        .join(ReceivingHeader, ReceivingLine.header_id == ReceivingHeader.id)
        .filter(ReceivingHeader.po_id == order_id)
        .all()
    )

    received_map = {}
    for ln in lines:
        pid = ln.po_item_id
        received_map[pid] = received_map.get(pid, 0.0) + float(ln.received_qty or 0)

    # ------------------------------------------------------------
    # Items
    # ------------------------------------------------------------
    items = []
    for it in order.items:
        ordered_qty = float(it.quantity or 0)
        received_qty = float(received_map.get(it.id, 0.0))
        remaining_qty = ordered_qty - received_qty

        items.append({
            "id": it.id,
            "item_id": it.item_id,
            "name": it.item.name if it.item else None,
            "unit_price": float(it.unit_price or 0),
            "quantity": ordered_qty,
            "total_price": float(it.total_price or 0),
            "received_qty": received_qty,
            "remaining_qty": remaining_qty,
        })

    # ------------------------------------------------------------
    # Files
    # ------------------------------------------------------------
    files = [
        {
            "id": f.id,
            "filename": f.filename,
            "url": f.url,
            "size": f.size,
            "uploaded_at": f.uploaded_at,
        }
        for f in PurchaseOrderFile.query.filter_by(purchase_order_id=order_id).all()
    ]

    # ------------------------------------------------------------
    # Timeline
    # ------------------------------------------------------------
    timeline = [
        {
            "id": t.id,
            "action": t.action,
            "note": t.note,
            "user_id": t.user_id,
            "before_status": t.before_status,
            "after_status": t.after_status,
            "created_at": t.created_at,
        }
        for t in PurchaseOrderTimeline.query.filter_by(purchase_order_id=order_id)
        .order_by(PurchaseOrderTimeline.created_at.asc())
        .all()
    ]

    # ------------------------------------------------------------
    # Receiving (Summary)
    # ------------------------------------------------------------
    total_ordered = sum(float(it.quantity or 0) for it in order.items)
    total_received = sum(float(received_map.get(it.id, 0.0)) for it in order.items)
    remaining_to_receive = total_ordered - total_received

    receiving = {
        "total_ordered": total_ordered,
        "total_received": total_received,
        "remaining_to_receive": remaining_to_receive,
        "status": (order.status or "").lower(),
        "progress": (total_received / total_ordered) if total_ordered > 0 else 0,
        "receivings": [],
    }

    # ------------------------------------------------------------
    # Order Data
    # ------------------------------------------------------------
    order_data = {
        "id": order.id,
        "po_number": order.po_number,
        "status": (order.status or "").lower(),
        "status_sub": order.status_sub,
        "approval_status": order.approval_status,
        "po_type": order.po_type,
        "order_date": order.order_date.strftime("%Y-%m-%d") if order.order_date else "",
        "expected_date": order.expected_date.strftime("%Y-%m-%d") if order.expected_date else "",
        "notes": order.notes,
        "internal_notes": order.internal_notes,
        "currency": order.currency,
        "exchange_rate": float(order.exchange_rate or 1),
        "payment_terms": order.payment_terms,
        "discount": float(order.discount or 0),
        "tax_rate": float(order.tax_rate or 0),
        "total_amount": float(order.total_amount or 0),
        "grand_total": float(order.grand_total or 0),
        "base_amount": float(order.base_amount or 0),
        "landed_cost_total": float(order.landed_cost_total or 0),
        "variance_total": float(order.variance_total or 0),
        "created_at": order.created_at,
        "updated_at": order.updated_at,
        "supplier": supplier,
        "warehouse": warehouse,
        "receiving": receiving,
        "remaining_to_receive": remaining_to_receive,
    }

    return {
        "order": order_data,
        "items": items,
        "files": files,
        "timeline": timeline,
        "receiving": receiving,
        "receiving_lines": [],
    }


# ============================================================
#   EXTRA
# ============================================================

def get_purchase_order_extra(order_id):
    order = PurchaseOrder.query.get_or_404(order_id)

    # إعادة حساب received من ReceivingLine
    lines = (
        ReceivingLine.query
        .join(ReceivingHeader, ReceivingLine.header_id == ReceivingHeader.id)
        .filter(ReceivingHeader.po_id == order_id)
        .all()
    )
    received_sum = sum(float(ln.received_qty or 0) for ln in lines)
    ordered_sum = sum(float(it.quantity or 0) for it in order.items)
    remaining_to_receive = ordered_sum - received_sum

    return {
        "received_sum": float(received_sum),
        "remaining_to_receive": float(remaining_to_receive),
        "items_count": len(order.items or []),
        "total_amount": float(order.total_amount or 0),
        "grand_total": float(order.grand_total or 0),
        "variance_total": float(order.variance_total or 0),
    }


# ============================================================
#   STATS
# ============================================================

def get_purchase_order_stats(order_id):
    order = PurchaseOrder.query.get_or_404(order_id)

    # received per item
    lines = (
        ReceivingLine.query
        .join(ReceivingHeader, ReceivingLine.header_id == ReceivingHeader.id)
        .filter(ReceivingHeader.po_id == order_id)
        .all()
    )
    received_map = {}
    for ln in lines:
        pid = ln.po_item_id
        received_map[pid] = received_map.get(pid, 0.0) + float(ln.received_qty or 0)

    total_items = len(order.items or [])
    total_qty = sum(float(it.quantity or 0) for it in order.items)
    total_received = sum(float(received_map.get(it.id, 0.0)) for it in order.items)
    total_remaining = total_qty - total_received

    return {
        "total_items": total_items,
        "total_qty": float(total_qty),
        "total_received": float(total_received),
        "total_remaining": float(total_remaining),
        "total_amount": float(order.total_amount or 0),
        "grand_total": float(order.grand_total or 0),
        "variance_total": float(order.variance_total or 0),
    }


# ============================================================
#   FULLVIEW — PURCHASE ORDER (Aggregated legacy)
#   (تبقى للتوافق مع أي استخدام قديم)
# ============================================================

def get_purchase_order_fullview(order_id):
    details = get_purchase_order_details(order_id)
    extra = get_purchase_order_extra(order_id)
    stats = get_purchase_order_stats(order_id)

    return {
        "order_id": order_id,
        "details": details,
        "extra": extra,
        "stats": stats,
        "receiving": details["receiving"],
        "files": details["files"],
        "timeline": details["timeline"],
    }


# ============================================================
#   FULLVIEW — ITEM (Inside Purchase Orders)
# ============================================================

def get_item_fullview_purchases(item_id):
    item = Item.query.get_or_404(item_id)

    # كل أسطر أوامر الشراء لهذا الصنف
    lines = (
        PurchaseOrderItem.query
        .join(PurchaseOrder, PurchaseOrderItem.purchase_order_id == PurchaseOrder.id)
        .filter(PurchaseOrderItem.item_id == item_id)
        .order_by(PurchaseOrder.order_date.desc().nullslast())
        .all()
    )

    po_ids = {ln.purchase_order_id for ln in lines}
    pos = (
        PurchaseOrder.query
        .filter(PurchaseOrder.id.in_(po_ids))
        .order_by(PurchaseOrder.order_date.desc().nullslast())
        .all()
    )

    # إحصائيات أساسية
    purchases_count = len(pos)
    total_quantity = sum(float(ln.quantity or 0) for ln in lines)
    total_amount = sum(float(ln.total_price or 0) for ln in lines)

    prices = [float(ln.unit_price or 0) for ln in lines if (ln.unit_price or 0) > 0]
    avg_price = (sum(prices) / len(prices)) if prices else 0
    max_price = max(prices) if prices else 0
    min_price = min(prices) if prices else 0

    suppliers_ids = {po.supplier_id for po in pos if po.supplier_id}
    warehouses_ids = {po.warehouse_id for po in pos if po.warehouse_id}

    # overview
    overview = {
        "id": item.id,
        "name": item.name,
        "code": getattr(item, "code", None),
        "base_price": float(getattr(item, "base_price", 0) or 0),
        "cost_price": float(getattr(item, "cost_price", 0) or 0),
        "type": getattr(item, "type", None),
        "behavior": getattr(item, "behavior", None),
        "status": getattr(item, "status", None),

        "purchases_count": purchases_count,
        "total_quantity": float(total_quantity),
        "total_amount": float(total_amount),
        "avg_price": float(avg_price),
        "max_price": float(max_price),
        "min_price": float(min_price),
        "suppliers_count": len(suppliers_ids),
        "warehouses_count": len(warehouses_ids),
    }

    # stats
    stats = overview.copy()

    # آخر أوامر الشراء
    last_orders = []
    for ln in lines[:20]:
        po = next((p for p in pos if p.id == ln.purchase_order_id), None)
        if not po:
            continue
        last_orders.append({
            "po_id": po.id,
            "order_date": po.order_date.strftime("%Y-%m-%d") if po.order_date else None,
            "unit_price": float(ln.unit_price or 0),
            "quantity": float(ln.quantity or 0),
            "total_price": float(ln.total_price or 0),
            "supplier_name": po.supplier.name if po.supplier else None,
            "warehouse_name": po.warehouse.name if po.warehouse else None,
        })

    # الموردين
    suppliers_map = {}
    for ln in lines:
        po = next((p for p in pos if p.id == ln.purchase_order_id), None)
        if not po or not po.supplier:
            continue
        sid = po.supplier.id
        if sid not in suppliers_map:
            suppliers_map[sid] = {
                "supplier_id": sid,
                "supplier_name": po.supplier.name,
                "orders_count": 0,
                "last_unit_price": None,
                "last_order_date": None,
            }
        entry = suppliers_map[sid]
        entry["orders_count"] += 1
        if not entry["last_order_date"] or (po.order_date and po.order_date > entry["last_order_date"]):
            entry["last_order_date"] = po.order_date
            entry["last_unit_price"] = float(ln.unit_price or 0)

    suppliers_rel = [
        {
            "supplier_id": v["supplier_id"],
            "supplier_name": v["supplier_name"],
            "orders_count": v["orders_count"],
            "last_unit_price": v["last_unit_price"],
            "last_order_date": v["last_order_date"].strftime("%Y-%m-%d") if v["last_order_date"] else None,
        }
        for v in suppliers_map.values()
    ]

    # المستودعات
    warehouses_map = {}
    for ln in lines:
        po = next((p for p in pos if p.id == ln.purchase_order_id), None)
        if not po or not po.warehouse:
            continue
        wid = po.warehouse.id
        if wid not in warehouses_map:
            warehouses_map[wid] = {
                "warehouse_id": wid,
                "warehouse_name": po.warehouse.name,
                "total_quantity": 0.0,
                "total_amount": 0.0,
            }
        entry = warehouses_map[wid]
        entry["total_quantity"] += float(ln.quantity or 0)
        entry["total_amount"] += float(ln.total_price or 0)

    warehouses_rel = [
        {
            "warehouse_id": v["warehouse_id"],
            "warehouse_name": v["warehouse_name"],
            "total_quantity": float(v["total_quantity"]),
            "total_amount": float(v["total_amount"]),
        }
        for v in warehouses_map.values()
    ]

    # prices history
    prices_history = [
        {
            "po_id": ln.purchase_order_id,
            "order_date": next(
                (p.order_date.strftime("%Y-%m-%d") for p in pos if p.id == ln.purchase_order_id and p.order_date),
                None
            ),
            "unit_price": float(ln.unit_price or 0),
            "quantity": float(ln.quantity or 0),
            "total_price": float(ln.total_price or 0),
        }
        for ln in lines
    ]

    # advanced
    total_orders = purchases_count
    avg_po_value = (total_amount / total_orders) if total_orders else 0

    advanced = {
        "avg_po_value": float(avg_po_value),
        "total_orders": int(total_orders),
    }

    relations = {
        "last_orders": last_orders,
        "suppliers": suppliers_rel,
        "warehouses": warehouses_rel,
    }

    return {
        "overview": overview,
        "stats": stats,
        "relations": relations,
        "prices": prices_history,
        "advanced": advanced,
    }


# ============================================================
#   FULLVIEW — SUPPLIER (FINAL VERSION FOR SMART CARD)
# ============================================================

def get_supplier_fullview_purchases(supplier_id):
    supplier = Supplier.query.get_or_404(supplier_id)

    pos = (
        PurchaseOrder.query
        .filter(PurchaseOrder.supplier_id == supplier_id)
        .order_by(PurchaseOrder.order_date.desc().nullslast())
        .all()
    )

    po_ids = [po.id for po in pos]
    lines = (
        PurchaseOrderItem.query
        .filter(PurchaseOrderItem.purchase_order_id.in_(po_ids))
        .all()
    )

    # -----------------------------
    #   STATISTICS
    # -----------------------------
    total_orders = len(pos)
    total_amount = sum(float(po.total_amount or 0) for po in pos)
    total_items_qty = sum(float(ln.quantity or 0) for ln in lines)

    prices = [float(ln.unit_price or 0) for ln in lines if (ln.unit_price or 0) > 0]
    avg_price = (sum(prices) / len(prices)) if prices else 0
    max_price = max(prices) if prices else 0
    min_price = min(prices) if prices else 0

    # -----------------------------
    #   ITEMS SUMMARY
    # -----------------------------
    items_map = {}
    for ln in lines:
        if not ln.item:
            continue
        iid = ln.item.id
        if iid not in items_map:
            items_map[iid] = {
                "item_id": iid,
                "name": ln.item.name,
                "total_qty": 0.0,
                "total_amount": 0.0,
                "orders_count": 0,
            }
        entry = items_map[iid]
        entry["total_qty"] += float(ln.quantity or 0)
        entry["total_amount"] += float(ln.total_price or 0)
        entry["orders_count"] += 1

    top_items = [
        {
            "item_id": v["item_id"],
            "name": v["name"],
            "total_qty": float(v["total_qty"]),
            "total_amount": float(v["total_amount"]),
            "orders_count": v["orders_count"],
        }
        for v in items_map.values()
    ]

    # -----------------------------
    #   WAREHOUSE SUMMARY
    # -----------------------------
    warehouses_map = {}
    for po in pos:
        if not po.warehouse:
            continue
        wid = po.warehouse.id
        if wid not in warehouses_map:
            warehouses_map[wid] = {
                "warehouse_id": wid,
                "warehouse_name": po.warehouse.name,
                "po_count": 0,
                "total_amount": 0.0,
            }
        entry = warehouses_map[wid]
        entry["po_count"] += 1
        entry["total_amount"] += float(po.total_amount or 0)

    warehouses_rel = [
        {
            "warehouse_id": v["warehouse_id"],
            "warehouse_name": v["warehouse_name"],
            "po_count": v["po_count"],
            "total_amount": float(v["total_amount"]),
        }
        for v in warehouses_map.values()
    ]

    # -----------------------------
    #   LAST ORDERS (RELATIONS)
    # -----------------------------
    last_orders = [
        {
            "po_id": po.id,
            "order_date": po.order_date.strftime("%Y-%m-%d") if po.order_date else None,
            "total_amount": float(po.total_amount or 0),
            "warehouse_name": po.warehouse.name if po.warehouse else None,
        }
        for po in pos[:20]
    ]

    # -----------------------------
    #   SMART CARD ORDERS (NEW)
    # -----------------------------
    orders = [
        {
            "po_number": po.id,
            "order_date": po.order_date.strftime("%Y-%m-%d") if po.order_date else None,
            "total_amount": float(po.total_amount or 0),
            "warehouse_name": po.warehouse.name if po.warehouse else None,
        }
        for po in pos
    ]

    # -----------------------------
    #   OVERVIEW
    # -----------------------------
    overview = {
        "id": supplier.id,
        "name": supplier.name,
        "company": getattr(supplier, "company", None),
        "phone": getattr(supplier, "phone", None),
        "sector": getattr(supplier, "sector", None),

        "total_orders": total_orders,
        "total_amount": float(total_amount),
        "total_items_qty": float(total_items_qty),
        "avg_price": float(avg_price),
        "max_price": float(max_price),
        "min_price": float(min_price),
    }

    stats = {
        "total_orders": total_orders,
        "total_amount": float(total_amount),
        "total_items_qty": float(total_items_qty),
        "avg_price": float(avg_price),
        "max_price": float(max_price),
        "min_price": float(min_price),
        "items_count": len(items_map),
        "warehouses_count": len(warehouses_map),
    }

    advanced = {
        "avg_po_value": float((total_amount / total_orders) if total_orders else 0),
        "total_orders": int(total_orders),
    }

    relations = {
        "last_orders": last_orders,
        "top_items": top_items,
        "warehouses": warehouses_rel,
    }

    return {
        "id": overview["id"],
        "name": overview["name"],
        "company": overview["company"],
        "phone": overview["phone"],
        "sector": overview["sector"],
        "orders": orders,
        "overview": overview,
        "stats": stats,
        "relations": relations,
        "advanced": advanced,
    }


# ============================================================
#   FULLVIEW — WAREHOUSE (Inside Purchase Orders)
# ============================================================

def get_warehouse_fullview_purchases(warehouse_id):
    warehouse = Warehouse.query.get_or_404(warehouse_id)

    pos = (
        PurchaseOrder.query
        .filter(PurchaseOrder.warehouse_id == warehouse_id)
        .order_by(PurchaseOrder.order_date.desc().nullslast())
        .all()
    )

    po_ids = [po.id for po in pos]
    lines = (
        PurchaseOrderItem.query
        .filter(PurchaseOrderItem.purchase_order_id.in_(po_ids))
        .all()
    )

    total_orders = len(pos)
    total_amount = sum(float(po.total_amount or 0) for po in pos)
    total_items_qty = sum(float(ln.quantity or 0) for ln in lines)

    # الموردين
    suppliers_map = {}
    for po in pos:
        if not po.supplier:
            continue

        sid = po.supplier.id

        if sid not in suppliers_map:
            suppliers_map[sid] = {
                "supplier_id": sid,
                "supplier_name": po.supplier.name,
                "po_count": 0,
                "total_amount": 0.0,
                "last_date": None,
            }

        entry = suppliers_map[sid]

        entry["po_count"] += 1
        entry["total_amount"] += float(po.total_amount or 0)

        if not entry["last_date"] or (po.order_date and po.order_date > entry["last_date"]):
            entry["last_date"] = po.order_date

    top_suppliers = [
        {
            "supplier_id": v["supplier_id"],
            "supplier_name": v["supplier_name"],
            "po_count": v["po_count"],
            "total_amount": float(v["total_amount"]),
            "last_date": v["last_date"].strftime("%Y-%m-%d") if v["last_date"] else None,
        }
        for v in suppliers_map.values()
    ]

    # الأصناف
    items_map = {}
    for ln in lines:
        if not ln.item:
            continue

        iid = ln.item.id

        if iid not in items_map:
            items_map[iid] = {
                "item_id": iid,
                "name": ln.item.name,
                "total_qty": 0.0,
                "total_amount": 0.0,
                "po_count": 0,
            }

        entry = items_map[iid]

        entry["total_qty"] += float(ln.quantity or 0)
        entry["total_amount"] += float(ln.total_price or 0)
        entry["po_count"] += 1

    top_items = [
        {
            "item_id": v["item_id"],
            "name": v["name"],
            "total_qty": float(v["total_qty"]),
            "total_amount": float(v["total_amount"]),
            "po_count": v["po_count"],
        }
        for v in items_map.values()
    ]

    # آخر أوامر الشراء
    last_orders = [
        {
            "po_id": po.id,
            "order_date": po.order_date.strftime("%Y-%m-%d") if po.order_date else None,
            "total_amount": float(po.total_amount or 0),
            "supplier_name": po.supplier.name if po.supplier else None,
        }
        for po in pos[:20]
    ]

    overview = {
        "id": warehouse.id,
        "name": warehouse.name,
        "location": getattr(warehouse, "location", None),

        "total_orders": total_orders,
        "total_amount": float(total_amount),
        "total_items_qty": float(total_items_qty),
        "suppliers_count": len(suppliers_map),
        "items_count": len(items_map),
    }

    stats = {
        "total_orders": total_orders,
        "total_amount": float(total_amount),
        "total_items_qty": float(total_items_qty),
        "total_qty": float(total_items_qty),
        "suppliers_count": len(suppliers_map),
        "items_count": len(items_map),
    }

    advanced = {
        "avg_po_value": float((total_amount / total_orders) if total_orders else 0),
        "total_orders": int(total_orders),
    }

    relations = {
        "last_orders": last_orders,
        "top_suppliers": top_suppliers,
        "top_items": top_items,
    }

    return {
        "overview": overview,
        "stats": stats,
        "relations": relations,
        "advanced": advanced,
    }

def get_purchase_order_shipments(order_id):
    """
    جلب الشحنات المرتبطة بأمر الشراء عبر الربط:
    PO → PO Items → Item IDs → SalesOrderItems → ShipmentLines → ShipmentHeader
    """

    # 1) جلب كل أصناف الـ PO
    po_items = PurchaseOrderItem.query.filter_by(purchase_order_id=order_id).all()
    item_ids = [it.item_id for it in po_items]

    if not item_ids:
        return []

    # 2) جلب كل سطور أوامر البيع التي تحتوي هذه الأصناف
    so_items = (
        SalesOrderItem.query
        .filter(SalesOrderItem.item_id.in_(item_ids))
        .all()
    )

    so_item_ids = [si.id for si in so_items]
    if not so_item_ids:
        return []

    # 3) جلب سطور الشحن المرتبطة بهذه السطور
    lines = (
        ShipmentLine.query
        .join(ShipmentHeader, ShipmentLine.header_id == ShipmentHeader.id)
        .filter(ShipmentLine.sales_order_item_id.in_(so_item_ids))
        .order_by(ShipmentLine.created_at.asc())
        .all()
    )

    shipments = []
    for ln in lines:
        hdr = ln.header
        item = ln.item

        shipments.append({
            "shipment_id": hdr.id,
            "sales_order_id": hdr.sales_order_id,
            "item_id": ln.item_id,
            "item_name": item.name if item else None,
            "quantity": float(ln.quantity or 0),
            "created_at": ln.created_at.strftime("%Y-%m-%d %H:%M"),
        })

    return shipments
    
# ============================================================
#   FULLVIEW — PURCHASE ORDER (NEW MAIN ENTRY)
#   المطلوب من purchase_orders_service
# ============================================================

def get_purchase_order_full(order_id):
    """
    FullView رئيسي شامل:
    - order + supplier + warehouse
    - items كما هي (بدون تعديل)
    - receiving summary + headers + lines
    - return headers + lines (مضافة بأمان)
    - files + timeline
    - extra + stats
    - shipments (جديد)
    """

    # الأساسيات
    details = get_purchase_order_details(order_id)
    extra = get_purchase_order_extra(order_id)
    stats = get_purchase_order_stats(order_id)

    order = PurchaseOrder.query.get_or_404(order_id)

    # ============================
    #   RECEIVING HEADERS
    # ============================
    headers = (
        ReceivingHeader.query
        .filter_by(po_id=order_id)
        .order_by(ReceivingHeader.created_at.asc())
        .all()
    )

    receiving_headers = []
    for h in headers:
        receiving_headers.append({
            "id": h.id,
            "grn_number": h.grn_number,
            "revision_number": h.revision_number,
            "status": h.status,
            "inspection_status": h.inspection_status,
            "quality_status": h.quality_status,
            "total_received_qty": float(h.total_received_qty() or 0),
            "total_received_value": float(h.total_received_value or 0),
            "variance_total": float(h.variance_total or 0),
            "lead_time_days": float(h.lead_time_days or 0) if h.lead_time_days is not None else None,
            "delay_days": float(h.delay_days or 0) if h.delay_days is not None else None,
            "created_at": h.created_at,
            "received_at": h.received_at,
        })

    # ============================
    #   RECEIVING LINES — FINAL
    # ============================
    lines = (
        ReceivingLine.query
        .join(ReceivingHeader, ReceivingLine.header_id == ReceivingHeader.id)
        .filter(ReceivingHeader.po_id == order_id)
        .order_by(ReceivingLine.created_at.asc())
        .all()
    )

    receiving_lines = []
    for ln in lines:

        # السعر الأصلي من الـ PO
        po_price = (
            float(ln.po_unit_price)
            if ln.po_unit_price is not None
            else float(ln.po_item.unit_price if ln.po_item else 0)
        )

        # السعر الفعلي عند الاستلام
        actual_price = float(ln.unit_price or 0)

        # حساب الفروقات
        variance_amount = actual_price - po_price
        variance_percent = (variance_amount / po_price * 100) if po_price else 0

        receiving_lines.append({
            "id": ln.id,
            "header_id": ln.header_id,
            "po_item_id": ln.po_item_id,
            "item_id": ln.item_id,
            "item_name": ln.item.name if ln.item else None,
            "item_code": getattr(ln.item, "code", None) if ln.item else None,

            "received_qty": float(ln.received_qty or 0),
            "accepted_qty": float(ln.accepted_qty or 0) if ln.accepted_qty is not None else None,
            "rejected_qty": float(ln.rejected_qty or 0) if ln.rejected_qty is not None else None,
            "damaged_qty": float(ln.damaged_qty or 0) if ln.damaged_qty is not None else None,
            "returned_qty": float(ln.returned_qty or 0) if ln.returned_qty is not None else None,

            "unit": ln.unit,
            "base_unit": ln.base_unit,
            "conversion_factor": ln.conversion_factor,
            "base_received_qty": float(ln.base_received_qty or 0) if ln.base_received_qty is not None else None,

            "unit_price": actual_price,
            "po_unit_price": po_price,

            "variance_amount": variance_amount,
            "variance_percent": variance_percent,

            "landed_cost": float(ln.landed_cost or 0) if ln.landed_cost is not None else None,
            "allocated_cost": float(ln.allocated_cost or 0) if ln.allocated_cost is not None else None,
            "total_cost": float(ln.total_cost or 0) if ln.total_cost is not None else None,

            "currency": ln.currency,
            "exchange_rate": float(ln.exchange_rate or 0) if ln.exchange_rate is not None else None,

            "note": ln.note,
            "received_at": ln.received_at,
            "inspected_at": ln.inspected_at,
            "created_at": ln.created_at,
        })

    # دمج receiving_lines في details
    details["receiving_lines"] = receiving_lines

    # ============================
    #   دمج التواريخ داخل order
    # ============================
    details["order"]["submitted_at"] = order.submitted_at
    details["order"]["approved_at"] = order.approved_at
    details["order"]["rejected_at"] = order.rejected_at
    details["order"]["closed_at"] = order.closed_at
    details["order"]["reopened_at"] = order.reopened_at
    details["order"]["rejection_reason"] = order.rejection_reason
    details["order"]["close_reason"] = order.close_reason

    # ============================
    #   RETURN HEADERS + LINES
    # ============================
    return_headers = PurchaseReturnHeader.query.filter_by(po_id=order_id).all()

    return_headers_data = []
    return_lines_data = []

    for h in return_headers:
        header_dict = {
            "id": h.id,
            "status": h.status,
            "reason": h.reason,
            "notes": h.notes,
            "created_at": h.created_at,
            "confirmed_at": h.confirmed_at,
            "created_by_name": h.created_by.name if h.created_by else "-",
            "confirmed_by_name": h.confirmed_by.name if h.confirmed_by else "-",
        }

        lines_list = []
        for l in h.lines:
            line_dict = {
                "id": l.id,
                "header_id": h.id,
                "po_item_id": l.po_item_id,
                "item_id": l.item_id,
                "item_name": l.item.name if l.item else None,
                "returned_qty": float(l.returned_qty or 0),
                "unit_price": float(l.unit_price or 0),
            }

            lines_list.append(line_dict)
            return_lines_data.append(line_dict)

        header_dict["lines"] = lines_list
        return_headers_data.append(header_dict)

    # ============================
    #   SHIPMENTS (جديد)
    # ============================
    shipments = get_purchase_order_shipments(order_id)

    # ============================
    #   RETURN FINAL
    # ============================
    return {
        "order_id": order_id,
        "order": details["order"],
        "items": details["items"],
        "files": details["files"],
        "timeline": details["timeline"],
        "receiving": details["receiving"],
        "receiving_headers": receiving_headers,
        "receiving_lines": receiving_lines,

        "return_headers": return_headers_data,
        "return_lines": return_lines_data,

        "extra": extra,
        "stats": stats,

        # 🔥 الشحنات المرتبطة
        "shipments": shipments,
    }