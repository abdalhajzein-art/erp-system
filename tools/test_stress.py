

import sys as _sys
import os as _os
# تمكين التشغيل من داخل مجلد scripts/ أو tools/ (الجذر هو أب المجلد الحالي)
_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))

import random
import time
from datetime import datetime
from app import create_app
from extensions import db

# Models
from modules.items.models.items_model import Item
from models.suppliers import Supplier
from models.warehouses import Warehouse
from modules.customers.models.customers_model import Customer
from models.inventory import InventoryItem
from models.stock_movement import StockMovement
from models.purchase_orders import PurchaseOrder, PurchaseOrderItem
from models.sales_orders import SalesOrder, SalesOrderItem
from models.stock_transfer import StockTransfer


# ============================
#  تشغيل التطبيق
# ============================
app = create_app()
app.app_context().push()


print("\n==============================")
print("🔥 STRESS TEST — ERP LOAD TEST")
print("==============================")

start_time = time.time()


# ============================
#  1) تنظيف البيانات
# ============================
print("\n🧹 تنظيف البيانات...")

tables = [
    StockMovement,
    InventoryItem,
    PurchaseOrderItem,
    PurchaseOrder,
    SalesOrderItem,
    SalesOrder,
    StockTransfer
]

for model in tables:
    model.query.delete()

db.session.commit()
print("✔ تم تنظيف جميع الجداول")


# ============================
#  2) إنشاء بيانات أساسية
# ============================
print("\n📦 إنشاء بيانات أساسية...")

supplier = Supplier(name="مورد رئيسي")
warehouse_main = Warehouse(name="المستودع الرئيسي")
warehouse_sub = Warehouse(name="المستودع الفرعي")
customer = Customer(name="عميل تجريبي")
item = Item(name="صنف ضغط", sku="STRESS-001", base_unit="قطعة")

db.session.add_all([supplier, warehouse_main, warehouse_sub, customer, item])
db.session.commit()

print("✔ تم إنشاء المورد والمستودعين والعميل والصنف")


# ============================
#  3) إنشاء 1000 أمر شراء
# ============================
print("\n🧾 إنشاء 1000 أمر شراء...")

for i in range(1000):
    qty = random.randint(5, 50)

    # إنشاء PO
    po = PurchaseOrder(
        po_number=f"PO-STRESS-{i}",
        supplier_id=supplier.id,
        warehouse_id=warehouse_main.id,
        status="APPROVED",
        order_date=datetime.utcnow()
    )
    db.session.add(po)
    db.session.flush()  # للحصول على po.id

    # إنشاء PO Item
    po_item = PurchaseOrderItem(
        purchase_order_id=po.id,
        item_id=item.id,
        quantity=qty,
        unit_price=1000,
        total_price=qty * 1000
    )
    db.session.add(po_item)

    # استلام المخزون
    inv = InventoryItem.query.filter_by(
        item_id=item.id,
        warehouse_id=warehouse_main.id
    ).first()

    if not inv:
        inv = InventoryItem(
            item_id=item.id,
            warehouse_id=warehouse_main.id,
            on_hand=0,      # 🔥 مهم جداً
            reserved=0,
            incoming=0
        )
        db.session.add(inv)

    inv.apply_in(qty, "PO", po.id)

db.session.commit()
print("✔ تم إنشاء واستلام 1000 PO")


# ============================
#  4) تحويل 1000 عملية بين المستودعين
# ============================
print("\n🔁 تنفيذ 1000 عملية تحويل...")

inv_main = InventoryItem.query.filter_by(
    item_id=item.id,
    warehouse_id=warehouse_main.id
).first()

for i in range(1000):
    qty = random.randint(1, 10)

    if inv_main.on_hand >= qty:
        inv_main.apply_transfer(warehouse_sub.id, qty)

db.session.commit()
print("✔ تم تنفيذ 1000 عملية تحويل")


# ============================
#  5) إنشاء 1000 أمر بيع
# ============================
print("\n🧾 إنشاء 1000 أمر بيع...")

for i in range(1000):
    qty = random.randint(1, 5)

    # إنشاء SO
    so = SalesOrder(
        customer_id=customer.id,
        warehouse_id=warehouse_sub.id,
        status="CONFIRMED",
        order_date=datetime.utcnow()
    )
    db.session.add(so)
    db.session.flush()  # للحصول على so.id

    # إنشاء SO Item
    so_item = SalesOrderItem(
        sales_order_id=so.id,
        item_id=item.id,
        quantity=qty,
        unit_price=2000,
        total_price=qty * 2000
    )
    db.session.add(so_item)

    # مخزون المستودع الفرعي
    inv_sub = InventoryItem.query.filter_by(
        item_id=item.id,
        warehouse_id=warehouse_sub.id
    ).first()

    if not inv_sub:
        inv_sub = InventoryItem(
            item_id=item.id,
            warehouse_id=warehouse_sub.id,
            on_hand=0,      # 🔥 مهم جداً
            reserved=0,
            incoming=0
        )
        db.session.add(inv_sub)

    if inv_sub.available >= qty:
        inv_sub.apply_rsv(qty, "SO", so.id)
        inv_sub.apply_com(qty, "SO", so.id)

db.session.commit()
print("✔ تم إنشاء وتنفيذ 1000 SO")


# ============================
#  6) النتائج النهائية
# ============================
print("\n==============================")
print("📊 النتائج النهائية")
print("==============================")

inv_main = InventoryItem.query.filter_by(
    item_id=item.id,
    warehouse_id=warehouse_main.id
).first()
inv_sub = InventoryItem.query.filter_by(
    item_id=item.id,
    warehouse_id=warehouse_sub.id
).first()

print(f"\n📦 المستودع الرئيسي:")
print(f"- on_hand = {inv_main.on_hand}")
print(f"- reserved = {inv_main.reserved}")

print(f"\n📦 المستودع الفرعي:")
print(f"- on_hand = {inv_sub.on_hand}")
print(f"- reserved = {inv_sub.reserved}")

print("\n🔢 إجمالي حركات المخزون:", StockMovement.query.count())
print("🔁 إجمالي التحويلات:", StockTransfer.query.count())
print("🧾 إجمالي أوامر الشراء:", PurchaseOrder.query.count())
print("🧾 إجمالي أوامر البيع:", SalesOrder.query.count())

elapsed = time.time() - start_time
print(f"\n⏱ الوقت المستغرق: {elapsed:.2f} ثانية")

print("\n🎉 STRESS TEST COMPLETED SUCCESSFULLY!\n")