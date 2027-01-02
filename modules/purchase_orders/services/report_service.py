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

    # المرحلة 6: تحميل المورد/المستودع ومستندات الاستلام وبنودها مسبقًا (3 استعلامات
    # إضافية ثابتة) بدل استعلام لكل أمر شراء ولكل مستند استلام (N+1)
    from sqlalchemy.orm import joinedload, selectinload

    q = PurchaseOrder.query.options(
        joinedload(PurchaseOrder.supplier),
        joinedload(PurchaseOrder.warehouse),
        selectinload(PurchaseOrder.receiving_headers).options(
            joinedload(ReceivingHeader.lines),
            joinedload(ReceivingHeader.supplier),
            joinedload(ReceivingHeader.warehouse),
        ),
    )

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
    
def export_purchases_to_excel(filters=None):
    """المرحلة 6: تصدير تقرير أوامر الشراء إلى Excel (openpyxl) — كان مسارًا ميتًا يرجع None."""
    from modules.reports.services.excel_export import build_document_workbook

    report, total = report_purchases(filters)

    meta = [
        ["عدد أوامر الشراء", len(report)],
        ["إجمالي قيمة الأوامر", round(total, 2)],
    ]
    for key, label in (("supplier_id", "المورد"), ("warehouse_id", "المستودع"), ("status", "الحالة"),
                       ("approval_status", "حالة الاعتماد"), ("date_from", "من تاريخ"), ("date_to", "إلى تاريخ")):
        if (filters or {}).get(key):
            meta.append([label, filters[key]])

    headers = [
        "رقم الأمر", "المورد", "المستودع", "تاريخ الأمر", "التاريخ المتوقع", "الحالة",
        "حالة الاعتماد", "الإجمالي", "العملة", "المستلم (كمية)", "المستلم (قيمة)", "فرق",
        "جلسات الاستلام", "متوسط أيام التوريد", "متوسط التأخير (أيام)",
    ]

    def _num(value):
        return round(float(value), 2) if value is not None else None

    rows = [
        [
            r["po_number"], r["supplier"] or "—", r["warehouse"] or "—", r["order_date"], r["expected_date"],
            r["status"] or "—", r["approval_status"] or "—", _num(r["grand_total"]), r["currency"] or "",
            _num(r["total_received_qty"]), _num(r["total_received_value"]), _num(r["total_variance"]),
            r["receiving_sessions"], _num(r["avg_lead_time_days"]), _num(r["avg_delay_days"]),
        ]
        for r in report
    ]

    return build_document_workbook(
        "تقرير أوامر الشراء",
        meta_rows=meta,
        headers=headers,
        rows=rows,
        totals=[["الإجمالي", round(total, 2)]],
        sheet_title="Purchases Report",
        note="صادر عن نظام DNA ERP",
    )    

# ============================================================
#   تصدير أمر شراء مفرد إلى Excel
# ============================================================

def export_purchase_order_excel(order_id):
    """المرحلة 6: مصنف Excel لأمر شراء واحد (كان الزر يفتح مسارًا غير موجود)."""
    from modules.items.models.items_model import Item
    from modules.reports.services.excel_export import build_document_workbook

    po = PurchaseOrder.query.get_or_404(order_id)
    items = po.items or []
    item_ids = [it.item_id for it in items if it.item_id]
    names = {}
    if item_ids:
        names = {i.id: i for i in Item.query.filter(Item.id.in_(item_ids)).all()}

    def _line_name(it):
        item = names.get(it.item_id)
        return (item.name if item else None) or it.description or f"صنف #{it.item_id}"

    def _line_code(it):
        item = names.get(it.item_id)
        return (item.code if item else None) or "—"

    meta = [
        ["رقم الأمر", po.po_number],
        ["المورد", po.supplier.name if po.supplier else "—"],
        ["المستودع", po.warehouse.name if po.warehouse else "—"],
        ["تاريخ الأمر", po.order_date.strftime("%Y-%m-%d") if po.order_date else "—"],
        ["الحالة", po.status or "—"],
        ["العملة", po.currency or ""],
    ]
    headers = ["#", "الصنف", "الكود", "الوحدة", "الكمية", "سعر الوحدة", "الضريبة %", "الضريبة", "الإجمالي"]
    rows = [
        [idx, _line_name(it), _line_code(it), it.unit or "—", float(it.quantity or 0), float(it.unit_price or 0),
         float(it.tax_rate or 0), float(it.tax_amount or 0), float(it.total_price or 0)]
        for idx, it in enumerate(items, start=1)
    ]
    totals = [
        ["المجموع قبل الضريبة", round(float(po.total_amount or 0), 2)],
        ["الضريبة", round(float(po.tax_amount or 0), 2)],
        ["الإجمالي", round(float(po.grand_total or po.total_amount or 0), 2)],
    ]
    return build_document_workbook("أمر شراء", meta_rows=meta, headers=headers, rows=rows, totals=totals,
                                  sheet_title="Purchase Order")
