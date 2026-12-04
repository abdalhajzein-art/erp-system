from datetime import datetime
from extensions import db

from modules.purchase_orders.models.purchase_order_model import PurchaseOrder
from modules.receiving.models.receiving_header import ReceivingHeader


# ============================================================
#   GLOBAL PURCHASE ORDERS REPORT
# ============================================================

def report_purchases(filters=None):
    """
    تقرير عالمي لأوامر الشراء:
    - يدعم workflow الجديد
    - يدعم financial fields
    - يدعم receiving performance
    - بدون analytics_service (تمت إزالته)
    """

    q = PurchaseOrder.query

    # --------------------------------------------------------
    # Filters
    # --------------------------------------------------------
    if filters:
        if filters.get("supplier_id"):
            q = q.filter_by(supplier_id=filters["supplier_id"])

        if filters.get("warehouse_id"):
            q = q.filter_by(warehouse_id=filters["warehouse_id"])

        if filters.get("status"):
            q = q.filter(PurchaseOrder.status == filters["status"])

        if filters.get("approval_status"):
            q = q.filter(PurchaseOrder.approval_status == filters["approval_status"])

        if filters.get("date_from"):
            df = datetime.strptime(filters["date_from"], "%Y-%m-%d")
            q = q.filter(PurchaseOrder.order_date >= df)

        if filters.get("date_to"):
            dt = datetime.strptime(filters["date_to"], "%Y-%m-%d")
            q = q.filter(PurchaseOrder.order_date <= dt)

    pos = q.order_by(PurchaseOrder.id.desc()).all()

    results = []

    for o in pos:

        # Receiving Summary
        receiving_headers = o.receiving_headers or []
        total_received_qty = sum(h.total_received_qty() for h in receiving_headers)
        total_received_value = sum(float(h.total_received_value or 0) for h in receiving_headers)
        total_variance = sum(float(h.variance_total or 0) for h in receiving_headers)

        # Lead Time / Delay
        lead_times = [h.lead_time_days for h in receiving_headers if h.lead_time_days is not None]
        delays = [h.delay_days for h in receiving_headers if h.delay_days is not None]

        avg_lead_time = sum(lead_times) / len(lead_times) if lead_times else None
        avg_delay = sum(delays) / len(delays) if delays else None

        # ----------------------------------------------------
        # Final Row
        # ----------------------------------------------------
        results.append({
            "id": o.id,
            "po_number": o.po_number,

            # Workflow
            "status": o.status,
            "status_sub": o.status_sub,
            "approval_status": o.approval_status,
            "approval_level": o.approval_level,
            "required_approval_level": o.required_approval_level,
            "revision_number": o.revision_number,

            # Financials
            "grand_total": float(o.grand_total or 0),
            "currency": o.currency,
            "base_amount": float(o.base_amount or 0),

            # Dates
            "order_date": o.order_date.strftime("%Y-%m-%d") if o.order_date else None,
            "expected_date": o.expected_date.strftime("%Y-%m-%d") if o.expected_date else None,

            # Supplier / Warehouse
            "supplier": o.supplier.name if o.supplier else None,
            "warehouse": o.warehouse.name if o.warehouse else None,

            # Receiving
            "total_received_qty": float(total_received_qty),
            "total_received_value": float(total_received_value),
            "total_variance": float(total_variance),
            "receiving_sessions": len(receiving_headers),

            # Performance
            "avg_lead_time_days": avg_lead_time,
            "avg_delay_days": avg_delay,
        })

    # الإجمالي الكلي للفلاتر المطبقة — المسار يفكّ (report, total)
    total = sum(float(r["grand_total"] or 0) for r in results)

    return results, total


# ============================================================
#   WAREHOUSE PURCHASE DATA (GLOBAL)
# ============================================================

def get_warehouse_purchase_data(warehouse_id):
    """
    تقرير عالمي لأوامر الشراء الخاصة بمستودع معيّن
    """

    pos = PurchaseOrder.query.filter_by(warehouse_id=warehouse_id).all()

    results = []

    for o in pos:
        receiving_headers = o.receiving_headers or []
        total_received_qty = sum(h.total_received_qty() for h in receiving_headers)

        results.append({
            "id": o.id,
            "po_number": o.po_number,
            "status": o.status,
            "status_sub": o.status_sub,
            "approval_status": o.approval_status,
            "approval_level": o.approval_level,
            "required_approval_level": o.required_approval_level,
            "grand_total": float(o.grand_total or 0),
            "order_date": o.order_date.strftime("%Y-%m-%d") if o.order_date else None,
            "supplier": o.supplier.name if o.supplier else None,
            "total_received_qty": float(total_received_qty),
        })

    return results
    
def export_purchases_to_excel(*args, **kwargs):
    """
    Placeholder — الدالة الأصلية غير موجودة بعد الريفاكتور.
    """
    return None    