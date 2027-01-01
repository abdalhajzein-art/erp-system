from app import app
from extensions import db
from models.suppliers import Supplier
from models.warehouses import Warehouse
from modules.items.models.items_model import Item
from models.purchase_orders import (
    PurchaseOrder,
    PurchaseOrderItem,
    PurchaseOrderTimeline,
    PurchaseOrderFile
)
from datetime import datetime, timedelta
import random


def generate_po_number(idx):
    return f"PO-{datetime.now().strftime('%Y%m%d')}-{idx:04d}"


with app.app_context():

    # ============================================================
    # 1) موردين
    # ============================================================
    s1 = Supplier(name="مورد تجريبي 1", phone="099999001")
    s2 = Supplier(name="مورد تجريبي 2", phone="099999002")

    # ============================================================
    # 2) مستودعات
    # ============================================================
    w1 = Warehouse(name="المستودع الرئيسي")
    w2 = Warehouse(name="مستودع الفرع")

    # ============================================================
    # 3) أصناف
    # ============================================================
    i1 = Item(name="صنف تجريبي 1", code="TST-1", sku="SKU-1", base_unit="قطعة")
    i2 = Item(name="صنف تجريبي 2", code="TST-2", sku="SKU-2", base_unit="علبة")
    i3 = Item(name="صنف تجريبي 3", code="TST-3", sku="SKU-3", base_unit="كرتونة")

    db.session.add_all([s1, s2, w1, w2, i1, i2, i3])
    db.session.commit()

    # ============================================================
    # 4) إنشاء 5 أوامر شراء كاملة
    # ============================================================
    for idx in range(1, 6):

        supplier = s1 if idx % 2 == 0 else s2
        warehouse = w1 if idx % 2 == 0 else w2

        po = PurchaseOrder(
            po_number=generate_po_number(idx),
            po_type="STANDARD",
            supplier_id=supplier.id,
            warehouse_id=warehouse.id,
            status="DRAFT",
            order_date=datetime.utcnow(),
            expected_date=datetime.utcnow() + timedelta(days=3),
            currency="SYP",
            exchange_rate=1.0,
            discount=0,
            tax_rate=15,
            payment_terms="CASH",
            notes=f"ملاحظات أمر شراء رقم {idx}",
            internal_notes=f"ملاحظات داخلية {idx}",
        )

        db.session.add(po)
        db.session.commit()

        # ============================================================
        # 5) إضافة أصناف لكل PO
        # ============================================================
        items = [i1, i2, i3]
        total_before_tax = 0
        total_tax = 0

        for line, item in enumerate(items, start=1):

            qty = random.randint(1, 5)
            price = random.randint(500, 2000)
            discount = random.randint(0, 200)
            tax_rate = random.choice([0, 5, 10, 15])

            subtotal = max(qty * price - discount, 0)
            tax_amount = subtotal * (tax_rate / 100)
            total_price = subtotal + tax_amount

            total_before_tax += subtotal
            total_tax += tax_amount

            po_item = PurchaseOrderItem(
                purchase_order_id=po.id,
                item_id=item.id,
                line_number=line,
                unit=item.base_unit,
                quantity=qty,
                unit_price=price,
                discount=discount,
                tax_rate=tax_rate,
                tax_amount=tax_amount,
                total_price=total_price,
                description=f"وصف {item.name}",
            )

            db.session.add(po_item)

        # ============================================================
        # 6) تحديث totals في PO
        # ============================================================
        po.total_amount = total_before_tax
        po.tax_amount = total_tax
        po.grand_total = total_before_tax + total_tax
        po.base_amount = po.grand_total * po.exchange_rate

        db.session.commit()

        # ============================================================
        # 7) إضافة Timeline
        # ============================================================
        tl = PurchaseOrderTimeline(
            purchase_order_id=po.id,
            action="CREATED",
            note="تم إنشاء أمر الشراء تلقائيًا لأغراض الاختبار"
        )
        db.session.add(tl)

        # ============================================================
        # 8) إضافة ملف وهمي
        # ============================================================
        f = PurchaseOrderFile(
            purchase_order_id=po.id,
            filename=f"test_file_{idx}.pdf",
            size=12345,
            url=f"/uploads/test_file_{idx}.pdf"
        )
        db.session.add(f)

        db.session.commit()

    print("🔥 تم توليد بيانات اختبار كاملة لقسم المشتريات!")
    print("جاهز لاختبار زر التعديل لكل كيان 🎯")