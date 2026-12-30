# -*- coding: utf-8 -*-
"""
محرك ضريبة القيمة المضافة — إقرار ضريبي حسب الفترة (مخرجات / مدخلات / صافي)

المصادر:
  ضريبة المخرجات: مبيعات نقطة البيع + أوامر البيع المعتمدة (الأسعار شاملة الضريبة —
                  وهو المعتمد في تجزئة السعودية/مصر/الإمارات، ونفس اصطلاح إيصال POS).
  ضريبة المدخلات: أوامر الشراء المعتمدة/المستلمة — تُستخدم tax_amount الخاصة بالأمر إن
                  كانت مسجلة، وإلا تُستخرج من الإجمالي الشامل بنسبة الشركة.
غير مشمول بعد: المرتجعات، الإعفاءات، الآلية العكسية (reverse charge).
"""

from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta


# ============================================================
#   حساب الضريبة
# ============================================================

def vat_from_inclusive(gross: float, rate: float):
    """يفك إجمالياً شاملاً للضريبة إلى (وعاء ضريبي، ضريبة) بمئوّات مقرّبة للقرش."""
    gross = round(float(gross or 0), 2)
    rate = float(rate or 0)
    if rate <= 0 or gross <= 0:
        return gross, 0.0
    base = round(gross / (1 + rate / 100.0), 2)
    return base, round(gross - base, 2)


# ============================================================
#   الفترات
# ============================================================

def month_range(ref: date):
    start = ref.replace(day=1)
    if start.month == 12:
        end = start.replace(day=31)
    else:
        end = start.replace(month=start.month + 1, day=1) - timedelta(days=1)
    return start, end


def quarter_range(ref: date):
    q = (ref.month - 1) // 3
    start = date(ref.year, q * 3 + 1, 1)
    end_month = q * 3 + 3
    next_start = date(ref.year + 1, 1, 1) if end_month == 12 else date(ref.year, end_month + 1, 1)
    return start, next_start - timedelta(days=1)


def year_range(ref: date):
    return date(ref.year, 1, 1), date(ref.year, 12, 31)


def resolve_period(ref: date, period: str):
    """يعيد (من، إلى) لفترة: month (افتراضي) | quarter | year"""
    p = (period or "month").strip().lower()
    if p == "quarter":
        return quarter_range(ref)
    if p == "year":
        return year_range(ref)
    return month_range(ref)


def _parse_date(value, fallback: date):
    if not value:
        return fallback
    try:
        return datetime.strptime(str(value).strip()[:10], "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return fallback


def _parse_date_strict(value):
    try:
        return datetime.strptime(str(value).strip()[:10], "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return None


def _window(date_from: date, date_to: date):
    return (
        datetime.combine(date_from, time.min),
        datetime.combine(date_to + timedelta(days=1), time.min),
    )


# ============================================================
#   نماذج النتيجة
# ============================================================

@dataclass
class VatLine:
    source: str        # pos_sale | sales_order | purchase_order
    ref: str
    date: datetime
    gross: float
    taxable_base: float
    vat: float


@dataclass
class VatReturn:
    date_from: date
    date_to: date
    vat_rate: float
    output_lines: list = field(default_factory=list)
    input_lines: list = field(default_factory=list)

    @property
    def output_vat(self) -> float:
        return round(sum(l.vat for l in self.output_lines), 2)

    @property
    def input_vat(self) -> float:
        return round(sum(l.vat for l in self.input_lines), 2)

    @property
    def net_vat(self) -> float:
        """الصافي المستحق للهيئة (موجب = مستحق، سالب = رصيد لصالح الشركة)"""
        return round(self.output_vat - self.input_vat, 2)

    @property
    def sales_gross(self) -> float:
        return round(sum(l.gross for l in self.output_lines), 2)

    @property
    def purchases_gross(self) -> float:
        return round(sum(l.gross for l in self.input_lines), 2)

    def to_dict(self) -> dict:
        return {
            "date_from": self.date_from.isoformat(),
            "date_to": self.date_to.isoformat(),
            "vat_rate": self.vat_rate,
            "sales_gross": self.sales_gross,
            "output_vat": self.output_vat,
            "purchases_gross": self.purchases_gross,
            "input_vat": self.input_vat,
            "net_vat": self.net_vat,
            "output_count": len(self.output_lines),
            "input_count": len(self.input_lines),
        }


# ============================================================
#   المحرك
# ============================================================

def compute_vat_return(tenant_id, date_from: date, date_to: date,
                       vat_enabled: bool = True, vat_rate: float = 15.0) -> VatReturn:
    from modules.pos.models.pos_model import PosSale
    from modules.sales_orders.models.sales_orders_model import SalesOrder
    from modules.purchase_orders.models.purchase_order_model import PurchaseOrder

    rate = float(vat_rate or 0) if vat_enabled else 0.0
    start, end = _window(date_from, date_to)
    result = VatReturn(date_from=date_from, date_to=date_to, vat_rate=rate)

    # ---------- ضريبة المخرجات ----------
    pos_sales = PosSale.query.filter(
        PosSale.tenant_id == tenant_id,
        PosSale.created_at >= start,
        PosSale.created_at < end,
    ).order_by(PosSale.created_at.asc()).all()
    for s in pos_sales:
        gross = float(s.total or 0)
        base, vat = vat_from_inclusive(gross, rate)
        result.output_lines.append(VatLine("pos_sale", s.receipt_no, s.created_at, gross, base, vat))

    so_live = ("approved", "partial", "shipped")
    orders = SalesOrder.query.filter(
        SalesOrder.tenant_id == tenant_id,
        SalesOrder.status.in_(so_live),
        SalesOrder.order_date >= start,
        SalesOrder.order_date < end,
    ).order_by(SalesOrder.order_date.asc()).all()
    for o in orders:
        gross = float(o.total_amount or 0)
        base, vat = vat_from_inclusive(gross, rate)
        result.output_lines.append(VatLine("sales_order", f"SO-{o.id}", o.order_date, gross, base, vat))

    # ---------- ضريبة المدخلات ----------
    po_live = ("approved", "partial", "received")
    orders = PurchaseOrder.query.filter(
        PurchaseOrder.tenant_id == tenant_id,
        PurchaseOrder.status.in_(po_live),
        PurchaseOrder.order_date >= start,
        PurchaseOrder.order_date < end,
    ).order_by(PurchaseOrder.order_date.asc()).all()
    for o in orders:
        gross = float(o.grand_total or o.total_amount or 0)
        captured = float(o.tax_amount or 0)
        if captured > 0:
            # الضريبة مسجلة فعلياً على أمر الشراء — نستخدمها كما هي
            base, vat = round(gross - captured, 2), round(captured, 2)
        else:
            base, vat = vat_from_inclusive(gross, rate)
        result.input_lines.append(VatLine("purchase_order", o.po_number, o.order_date, gross, base, vat))

    return result


def vat_return_csv(report: VatReturn) -> str:
    """تصدير الإقرار CSV (UTF-8 BOM ليعمل مع Excel بالعربية)"""
    import csv
    import io

    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["النوع", "المرجع", "التاريخ", "الإجمالي الشامل", "الوعاء الضريبي", "الضريبة"])
    for line in report.output_lines:
        w.writerow(["مخرجات", line.ref, line.date.strftime("%Y-%m-%d"),
                    f"{line.gross:.2f}", f"{line.taxable_base:.2f}", f"{line.vat:.2f}"])
    for line in report.input_lines:
        w.writerow(["مدخلات", line.ref, line.date.strftime("%Y-%m-%d"),
                    f"{line.gross:.2f}", f"{line.taxable_base:.2f}", f"{line.vat:.2f}"])
    w.writerow([])
    w.writerow(["الإجمالي", "ضريبة المخرجات", "", "", "", f"{report.output_vat:.2f}"])
    w.writerow(["الإجمالي", "ضريبة المدخلات", "", "", "", f"{report.input_vat:.2f}"])
    w.writerow(["الإجمالي", "الصافي المستحق", "", "", "", f"{report.net_vat:.2f}"])
    return "\ufeff" + buf.getvalue()
