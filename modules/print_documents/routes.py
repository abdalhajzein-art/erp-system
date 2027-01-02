# -*- coding: utf-8 -*-
"""المرحلة 6 — مستندات الطباعة النظيفة (Clean Print Views).

مسارات مستقلة بلا هيكل التطبيق (`/print/…`) تُعرض بورق A4 عربي RTL وتُطبع أو
تُحفظ PDF من المتصفح (دعم عربي كامل بلا مكتبات PDF خارجية). كل مسار محمي
بالدخول والصلاحية، ويتحقق أن المستند يخص مستأجر الجلسة.

  /print/sales-order/<id>        أمر بيع (فاتورة)
  /print/purchase-order/<id>     أمر شراء
  /print/receiving/<id>          مستند استلام (GRN)
  /print/customer-statement/<id> كشف حساب عميل
  /print/supplier-statement/<id> كشف حساب مورد
  /print/accounting/<report>     ميزان المراجعة / قائمة الدخل / الميزانية
  /print/inventory               تقرير الأرصدة بالتكلفة
"""
from datetime import datetime

from flask import Blueprint, g, abort, render_template, request
from flask_login import current_user, login_required

from extensions import db
from rbac.middleware.access_control import permission_required

bp = Blueprint("print_docs", __name__, url_prefix="/print")

STATUS_LABELS = {
    "draft": "مسودة", "submitted": "مُرسل", "pending": "قيد المراجعة", "approved": "معتمد", "rejected": "مرفوض",
    "cancelled": "ملغى", "canceled": "ملغى", "shipped": "مشحون", "partially_shipped": "مشحون جزئيًا",
    "closed": "مغلق", "received": "مستلم", "partially_received": "مستلم جزئيًا", "confirmed": "مؤكد",
    "DRAFT": "مسودة", "SUBMITTED": "مُرسل", "APPROVED": "معتمد", "REJECTED": "مرفوض", "CANCELLED": "ملغى",
    "SHIPPED": "مشحون", "CLOSED": "مغلق", "RECEIVED": "مستلم",
}
ACCOUNTING_REPORTS = ("trial-balance", "income-statement", "balance-sheet")
ACCOUNTING_TITLES = {"trial-balance": "ميزان المراجعة", "income-statement": "قائمة الدخل", "balance-sheet": "الميزانية العمومية"}


def _tenant_id():
    tid = getattr(g, "current_tenant_id", None)
    if tid is None and current_user.is_authenticated and not current_user.is_system_owner:
        tid = getattr(current_user, "tenant_id", None)
    return int(tid) if tid is not None else None


def _owned(obj):
    """المستند يخص مستأجر الجلسة وإلا 404 (لا نكشف وجوده)."""
    if obj is None:
        abort(404)
    tid = _tenant_id()
    if tid is not None and getattr(obj, "tenant_id", None) not in (None, tid):
        abort(404)
    return obj


def _company():
    from modules.tenants.models.tenant_model import Tenant

    tid = _tenant_id()
    tenant = db.session.get(Tenant, tid) if tid is not None else None
    name = (tenant.display_name or tenant.legal_name) if tenant else "DNA ERP"
    meta_parts = []
    if tenant is not None:
        if getattr(tenant, "tax_id", None):
            meta_parts.append(f"الرقم الضريبي: {tenant.tax_id}")
        if getattr(tenant, "country", None):
            meta_parts.append(tenant.country)
    return name, " • ".join(meta_parts)


def _render(template, title, doc_meta, back_url, **ctx):
    company, company_meta = _company()
    return render_template(
        f"print/{template}", title=title, doc_meta=doc_meta, company=company, company_meta=company_meta,
        back_url=back_url or request.referrer or "/", printed_at=datetime.utcnow().strftime("%Y-%m-%d %H:%M"),
        labels=STATUS_LABELS, **ctx,
    )


# ============================================================
#   أوامر البيع والشراء والاستلام
# ============================================================

@bp.get("/sales-order/<int:order_id>")
@login_required
@permission_required("sales_orders.view")
def sales_order(order_id):
    from modules.sales_orders.models.sales_orders_model import SalesOrder

    order = _owned(db.session.get(SalesOrder, order_id))
    return _render("sales_order.html", "أمر بيع", [f"رقم الأمر: #{order.id}", f"الحالة: {STATUS_LABELS.get(order.status, order.status)}"],
                   "/sales-orders/", order=order)


@bp.get("/purchase-order/<int:order_id>")
@login_required
@permission_required("purchase_orders.view")
def purchase_order(order_id):
    from modules.purchase_orders.models.purchase_order_model import PurchaseOrder

    order = _owned(db.session.get(PurchaseOrder, order_id))
    return _render("purchase_order.html", "أمر شراء", [f"رقم الأمر: {order.po_number}",
                                                        f"الحالة: {STATUS_LABELS.get(order.status, order.status)}"],
                   "/purchase-orders/", order=order)


@bp.get("/receiving/<int:receiving_id>")
@login_required
@permission_required("purchase_orders.view")
def receiving(receiving_id):
    from modules.purchase_orders.models.purchase_order_model import PurchaseOrder
    from modules.receiving.models.receiving_header import ReceivingHeader

    header = _owned(db.session.get(ReceivingHeader, receiving_id))
    po = db.session.get(PurchaseOrder, header.po_id)
    _owned(po)
    return _render("receiving.html", "مستند استلام", [f"رقم المستند: {header.grn_number or f'GRN-{header.id}'}"],
                   "/purchase-orders/", header=header, po=po)


# ============================================================
#   كشوف الحساب
# ============================================================

def _statement_stats(orders, open_statuses=("closed", "cancelled", "canceled")):
    total = sum(float(o.total_amount or 0) for o in orders)
    open_orders = [o for o in orders if (o.status or "").lower() not in open_statuses]
    return total, len(open_orders), sum(float(o.total_amount or 0) for o in open_orders)


@bp.get("/customer-statement/<int:customer_id>")
@login_required
@permission_required("customers.view")
def customer_statement(customer_id):
    from modules.customers.models.customers_model import Customer
    from modules.sales_orders.models.sales_orders_model import SalesOrder

    customer = _owned(db.session.get(Customer, customer_id))
    orders = (SalesOrder.query.filter(SalesOrder.customer_id == customer.id, SalesOrder.tenant_id == _tenant_id())
              .order_by(SalesOrder.order_date.desc(), SalesOrder.id.desc()).all())
    total_orders, open_count, open_total = _statement_stats(orders)
    return _render("customer_statement.html", "كشف حساب عميل", [f"العميل: {customer.name}", f"حتى تاريخ {datetime.utcnow():%Y-%m-%d}"],
                   f"/customers?open={customer.id}", customer=customer, orders=orders,
                   total_orders=total_orders, open_count=open_count, open_total=open_total)


@bp.get("/supplier-statement/<int:supplier_id>")
@login_required
@permission_required("suppliers.view")
def supplier_statement(supplier_id):
    from modules.purchase_orders.models.purchase_order_model import PurchaseOrder
    from modules.suppliers.models.suppliers_model import Supplier

    supplier = _owned(db.session.get(Supplier, supplier_id))
    orders = (PurchaseOrder.query.filter(PurchaseOrder.supplier_id == supplier.id, PurchaseOrder.tenant_id == _tenant_id())
              .order_by(PurchaseOrder.order_date.desc(), PurchaseOrder.id.desc()).all())
    total_orders = sum(float(o.grand_total or o.total_amount or 0) for o in orders)
    return _render("supplier_statement.html", "كشف حساب مورد", [f"المورد: {supplier.name}", f"حتى تاريخ {datetime.utcnow():%Y-%m-%d}"],
                   f"/suppliers?open={supplier.id}", supplier=supplier, orders=orders, total_orders=total_orders)


# ============================================================
#   التقارير
# ============================================================

@bp.get("/accounting/<report>")
@login_required
@permission_required("accounting.reports")
def accounting_report(report):
    if report not in ACCOUNTING_REPORTS:
        abort(404)
    from modules.accounting.services.accounting_service import balance_sheet, income_statement, trial_balance

    tid = _tenant_id()
    start, end, as_of = request.args.get("start_date") or None, request.args.get("end_date") or None, request.args.get("as_of") or None
    meta = [f"الفترة: {start or 'البداية'} — {end or 'اليوم'}"] if report != "balance-sheet" else [f"حتى تاريخ {as_of or datetime.utcnow():%Y-%m-%d}"]
    if report == "trial-balance":
        data = trial_balance(tid, start, end)
        return _render("accounting_report.html", ACCOUNTING_TITLES[report], meta, "/accounting/trial-balance",
                       report=report, rows=data["rows"], total_debit=data["total_debit"],
                       total_credit=data["total_credit"], balanced=data["balanced"])
    if report == "income-statement":
        data = income_statement(tid, start, end)
        return _render("accounting_report.html", ACCOUNTING_TITLES[report], meta, "/accounting/income-statement",
                       report=report, revenues=data["revenues"], expenses=data["expenses"],
                       total_revenue=data["total_revenue"], total_expense=data["total_expense"], net_profit=data["net_profit"])
    data = balance_sheet(tid, as_of)
    assets, liabilities, equity = data.get("assets", []), data.get("liabilities", []), data.get("equity", [])
    totals = {"assets": sum(float(r.get("amount") or 0) for r in assets),
              "liabilities_equity": sum(float(r.get("amount") or 0) for r in liabilities + equity)}
    return _render("accounting_report.html", ACCOUNTING_TITLES[report], meta, "/accounting/balance-sheet",
                   report=report, sections={"الأصول": assets, "الالتزامات": liabilities, "حقوق الملكية": equity}, totals=totals)


@bp.get("/inventory")
@login_required
@permission_required("inventory.view")
def inventory():
    from modules.inventory.services.inventory_service import get_inventory_report
    from modules.warehouses.models.warehouses_model import Warehouse

    filters = {}
    if request.args.get("warehouse_id"):
        filters["warehouse_id"] = int(request.args["warehouse_id"])
    rows, total_value = get_inventory_report(filters)
    warehouse = db.session.get(Warehouse, filters["warehouse_id"]) if filters.get("warehouse_id") else None
    return _render("inventory.html", "تقرير الأرصدة بالتكلفة", ["التقييم: متوسط التكلفة المتحرك"],
                   "/inventory/report", rows=rows, total_value=total_value, warehouse=warehouse)


# ============================================================
#   تقارير عامة قابلة للطباعة (تحل محل مسارات PDF الميتة)
# ============================================================

def _money(value):
    return f"{float(value or 0):,.2f}"


def _table(title, summary, headers, rows, back_url, num_cols=(), note=None):
    doc_meta = [f"{label}: {value}" for label, value in summary[:2]]
    return _render("report_table.html", title, doc_meta, back_url,
                   summary=summary, headers=headers, rows=rows, num_cols=set(num_cols), note=note)


def _date_meta(args):
    meta = []
    if args.get("date_from") or args.get("start_date"):
        meta.append(["من تاريخ", args.get("date_from") or args.get("start_date")])
    if args.get("date_to") or args.get("end_date"):
        meta.append(["إلى تاريخ", args.get("date_to") or args.get("end_date")])
    return meta


@bp.get("/sales-report")
@login_required
@permission_required("sales_orders.view")
def sales_report():
    from modules.sales_orders.services.sales_orders_service import report_sales

    filters = {k: request.args.get(k) or None for k in ("customer_id", "warehouse_id", "date_from", "date_to")}
    report, total = report_sales(filters)
    summary = [["عدد الطلبات", len(report)], ["إجمالي المبيعات", _money(total)]] + _date_meta(request.args)
    headers = ["رقم الأمر", "العميل", "المستودع", "الحالة", "الإجمالي", "التاريخ"]
    rows = [
        [r["id"], r.get("customer_name") or "—", r.get("warehouse_name") or "—",
         STATUS_LABELS.get(r.get("status"), r.get("status") or "—"), _money(r.get("total_amount")),
         r["order_date"].strftime("%Y-%m-%d") if r.get("order_date") else "—"]
        for r in report
    ]
    return _table("تقرير المبيعات", summary, headers, rows, "/sales-orders/report", num_cols=(4,))


@bp.get("/items-report")
@login_required
@permission_required("items.view")
def items_report():
    from modules.items.services.report.report_service import get_items_report

    filters = {k: request.args.get(k) or None for k in ("type", "behavior", "status")}
    report = get_items_report(filters)
    summary = [
        ["عدد الأصناف", len(report)],
        ["عدد الأنواع", len({r.get("type") for r in report if r.get("type")})],
        ["عدد السلوكيات", len({r.get("behavior") for r in report if r.get("behavior")})],
    ]
    headers = ["الاسم", "الكود", "النوع", "السلوك", "الوحدة", "سعر البيع", "سعر التكلفة", "الحالة"]
    rows = [
        [r.get("name"), r.get("code") or "—", r.get("type") or "—", r.get("behavior") or "—",
         r.get("base_unit") or "—", _money(r.get("base_price")), _money(r.get("cost_price")), r.get("status") or "—"]
        for r in report
    ]
    return _table("تقرير الأصناف", summary, headers, rows, "/items", num_cols=(5, 6))


@bp.get("/expenses-report")
@login_required
@permission_required("expenses.view")
def expenses_report():
    from modules.expenses.services.services import list_expenses_report

    kwargs = {k: request.args.get(k) or None for k in ("start_date", "end_date", "category", "supplier_id")}
    expenses, total = list_expenses_report(**kwargs)
    summary = [["إجمالي المصاريف", _money(total)], ["عدد العمليات", len(expenses)]] + _date_meta(request.args)
    if kwargs["category"]:
        summary.append(["التصنيف", kwargs["category"]])
    headers = ["التاريخ", "التصنيف", "المورد", "المبلغ", "ملاحظات"]
    rows = [
        [e.date.strftime("%Y-%m-%d") if e.date else "—", e.category or "—",
         (e.supplier.name if getattr(e, "supplier", None) else "—"), _money(e.amount), e.notes or ""]
        for e in expenses
    ]
    return _table("تقرير المصاريف", summary, headers, rows, "/expenses", num_cols=(3,))


@bp.get("/suppliers-report")
@login_required
@permission_required("suppliers.view")
def suppliers_report():
    from modules.suppliers.services.suppliers_service import list_suppliers

    term = request.args.get("name") or request.args.get("company") or request.args.get("phone") or request.args.get("q")
    report = list_suppliers({"q": term} if term else {})
    summary = [["عدد الموردين", len(report)]]
    if term:
        summary.append(["بحث", term])
    headers = ["#", "اسم المورد", "الشركة", "الهاتف", "البريد", "العنوان", "الرقم الضريبي", "الحالة"]
    rows = [
        [s.get("id"), s.get("name") or "—", s.get("company_name") or "—", s.get("phone") or "—",
         s.get("email") or "—", s.get("address") or "—", s.get("registration") or "—", s.get("status") or "—"]
        for s in report
    ]
    return _table("تقرير الموردين", summary, headers, rows, "/suppliers/report")


@bp.get("/purchases-report")
@login_required
@permission_required("purchase_orders.view")
def purchases_report():
    from modules.purchase_orders.services.report_service import report_purchases

    filters = {k: request.args.get(k) or None for k in ("supplier_id", "warehouse_id", "status", "approval_status", "date_from", "date_to")}
    report, total = report_purchases(filters)
    summary = [["عدد أوامر الشراء", len(report)], ["إجمالي قيمة الأوامر", _money(total)]] + _date_meta(request.args)
    headers = ["رقم الأمر", "المورد", "المستودع", "التاريخ", "الحالة", "الإجمالي", "المستلم (كمية)", "المستلم (قيمة)"]
    rows = [
        [r.get("po_number") or r.get("id"), r.get("supplier") or "—", r.get("warehouse") or "—", r.get("order_date") or "—",
         STATUS_LABELS.get(r.get("status"), r.get("status") or "—"), _money(r.get("grand_total")),
         _money(r.get("total_received_qty")), _money(r.get("total_received_value"))]
        for r in report
    ]
    return _table("تقرير أوامر الشراء", summary, headers, rows, "/purchase-orders/report", num_cols=(5, 6, 7))
