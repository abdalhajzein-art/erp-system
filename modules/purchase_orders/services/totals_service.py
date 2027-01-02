from datetime import datetime
from extensions import db

from modules.purchase_orders.models.purchase_order_model import (
    PurchaseOrder,
    PurchaseOrderItem,
)


# ------------------------------------------------------------
#  GENERATE PO NUMBER
# ------------------------------------------------------------

def generate_po_number():
    """
    توليد رقم أمر شراء بشكل متسلسل عالميًا:
    PO-2026-00001

    عمود po_number فريد عالميًا (unique) لكن استعلام ORM يُفلتر على مستأجر الجلسة،
    فكان كل مستأجر بلا أوامر يولّد الرقم نفسه PO-<السنة>-00001 ويفشل إنشاء ثاني
    أمر شراء في المنصة بقيد UNIQUE (المرحلة 6). يُقرأ آخر تسلسل فعلي لسنة العمل
    من كل الشركات عبر SQL مباشر (قراءة أرقام فقط، بلا بيانات أعمال).
    """
    from sqlalchemy import text

    year = datetime.utcnow().year
    prefix = f"PO-{year}-"
    numbers = db.session.execute(
        text("SELECT po_number FROM purchase_orders WHERE po_number LIKE :pattern"),
        {"pattern": f"{prefix}%"},
    ).scalars().all()

    last_seq = 0
    for number in numbers:
        try:
            last_seq = max(last_seq, int(str(number)[len(prefix):]))
        except ValueError:
            continue
    return f"{prefix}{str(last_seq + 1).zfill(5)}"


# ------------------------------------------------------------
#  HELPERS — DISCOUNT / TAX / ROUNDING
# ------------------------------------------------------------

def _apply_discount(amount: float, discount: float, discount_type: str | None) -> float:
    """
    discount_type:
      - "PERCENT" → نسبة مئوية
      - "VALUE"   → قيمة مباشرة
      - None      → لا شيء
    """
    amount = float(amount or 0)
    discount = float(discount or 0)

    if discount <= 0:
        return amount

    if not discount_type or discount_type.upper() not in ("PERCENT", "VALUE"):
        # fallback: نفس السلوك القديم (قيمة مباشرة)
        return max(amount - discount, 0)

    if discount_type.upper() == "PERCENT":
        return max(amount - (amount * discount / 100.0), 0)

    # VALUE
    return max(amount - discount, 0)


def _round_amount(amount: float, rule: str | None) -> float:
    """
    rule:
      - None / "NONE"        → بدون تقريب
      - "NEAREST_1"          → لأقرب 1
      - "NEAREST_0_05"       → لأقرب 0.05
    """
    import math

    amount = float(amount or 0)
    if not rule or rule.upper() == "NONE":
        return amount

    rule = rule.upper()

    if rule == "NEAREST_1":
        return round(amount)

    if rule == "NEAREST_0_05":
        return round(amount / 0.05) * 0.05

    # fallback
    return amount


# ------------------------------------------------------------
#  RECALCULATE TOTALS
# ------------------------------------------------------------

def recalc_totals(order: PurchaseOrder):
    """
    حساب:
    - subtotal (مجموع سطور قبل خصم الطلب)
    - tax per line
    - total per line
    - order total (بعد خصم الطلب)
    - order tax
    - grand total
    - base amount (exchange rate)
    - landed_cost_total / variance_total (مبدئيًا = 0 أو من السطور)
    """

    total_subtotal = 0.0
    total_tax_lines = 0.0
    landed_cost_total = 0.0
    variance_total = 0.0

    # المرحلة 6: تُقرأ البنود من قاعدة البيانات بعد flush بدل مجموعة order.items
    # المُحمّلة مسبقًا (قد تكون قديمة بعد إضافة/حذف بند بالمعرّف مباشرةً)
    db.session.flush()
    po_items = (
        PurchaseOrderItem.query
        .filter(PurchaseOrderItem.purchase_order_id == order.id)
        .all()
    )

    # --------------------------------------------------------
    #   سطور أمر الشراء
    # --------------------------------------------------------
    for item in po_items:
        qty = float(item.quantity or 0)
        price = float(item.unit_price or 0)
        discount = float(item.discount or 0)
        tax_rate = float(item.tax_rate or 0)

        # 1) Subtotal قبل خصم السطر
        line_gross = max(qty * price, 0)

        # 2) خصم السطر (يدعم discount_type على مستوى السطر)
        line_after_line_discount = _apply_discount(
            amount=line_gross,
            discount=discount,
            discount_type=item.discount_type,
        )

        # 3) الضريبة على مستوى السطر
        #    (نفس السلوك القديم: tax_rate % من المبلغ بعد الخصم)
        line_tax = (line_after_line_discount * tax_rate) / 100.0 if tax_rate > 0 else 0.0

        # 4) المجموع النهائي للسطر
        line_total = line_after_line_discount + line_tax

        # تخزين في السطر
        item.tax_amount = line_tax
        item.total_price = line_total

        # تجميع
        total_subtotal += line_after_line_discount
        total_tax_lines += line_tax

        # Costing / Variance (اختياري)
        if item.landed_cost:
            landed_cost_total += float(item.landed_cost or 0)
        if item.price_variance:
            variance_total += float(item.price_variance or 0)

    # --------------------------------------------------------
    #   خصم على مستوى الطلب
    # --------------------------------------------------------
    order_level_discount = float(order.discount or 0)
    total_after_order_discount = _apply_discount(
        amount=total_subtotal,
        discount=order_level_discount,
        discount_type=order.discount_type,
    )

    # --------------------------------------------------------
    #   الضريبة على مستوى الطلب
    # --------------------------------------------------------
    if total_tax_lines > 0:
        # إذا في ضريبة محسوبة على مستوى السطور → نستخدمها
        order.tax_amount = total_tax_lines
    else:
        # fallback: نفس السلوك القديم
        order_tax_rate = float(order.tax_rate or 0)
        order.tax_amount = (total_after_order_discount * order_tax_rate) / 100.0 if order_tax_rate > 0 else 0.0

    # --------------------------------------------------------
    #   المجموع النهائي
    # --------------------------------------------------------
    grand_total_raw = total_after_order_discount + float(order.tax_amount or 0)

    # تطبيق قاعدة التقريب إن وجدت
    grand_total = _round_amount(grand_total_raw, order.rounding_rule)

    order.total_amount = total_subtotal
    order.grand_total = grand_total

    # --------------------------------------------------------
    #   العملة الأساسية
    # --------------------------------------------------------
    rate = float(order.exchange_rate or 1.0)
    order.base_amount = grand_total * rate

    # --------------------------------------------------------
    #   Landed cost / Variance على مستوى الطلب
    # --------------------------------------------------------
    order.landed_cost_total = landed_cost_total
    order.variance_total = variance_total

    # Update timestamp
    order.updated_at = datetime.utcnow()

    db.session.commit()