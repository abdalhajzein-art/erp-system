from app import create_app
from extensions import db
from datetime import datetime

# ============================
#  استيراد الموديلات
# ============================
from models.items import Item
from models.suppliers import Supplier
from models.warehouses import Warehouse
from models.customers import Customer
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
print("🔄 1) تنظيف البيانات التشغيلية")
print("==============================")

tables_to_clean = [
    StockMovement,
    InventoryItem,
    PurchaseOrderItem,
    PurchaseOrder,
    SalesOrderItem,
    SalesOrder,
    StockTransfer
]

for model in tables_to_clean:
    deleted = model.query.delete()
    print(f"- حذف {deleted} سجل من جدول {model.__tablename__}")

db.session.commit()


print("\n==============================")
print("🧱 2) إنشاء بيانات أساسية")
print("==============================")

supplier = Supplier(name="المورد التجريبي")
warehouse_main = Warehouse(name="المستودع الرئيسي")
warehouse_sub = Warehouse(name="المستودع الفرعي")
customer = Customer(name="العميل التجريبي")
item = Item(name="الصنف التجريبي", sku="TEST-001", base_unit="قطعة")

db.session.add_all([supplier, warehouse_main, warehouse_sub, customer, item])
db.session.commit()

print("✔ تم إنشاء المورد والمستودعين والعميل والصنف")


print("\n==============================")
print("📦 3) إنشاء أمر شراء واستلام 20")
print("==============================")

po = PurchaseOrder(
    po_number="PO-TRANSFER-1",
    supplier_id=supplier.id,
    warehouse_id=warehouse_main.id,
    status="APPROVED",
    order_date=datetime.utcnow()
)
db.session.add(po)
db.session.commit()

po_item = PurchaseOrderItem(
    purchase_order_id=po.id,
    item_id=item.id,
    quantity=20,
    unit_price=5000,
    total_price=100000
)
db.session.add(po_item)
db.session.commit()

# تحديث المخزون
inv_main = InventoryItem.query.filter_by(item_id=item.id, warehouse_id=warehouse_main.id).first()
if not inv_main:
    inv_main = InventoryItem(item_id=item.id, warehouse_id=warehouse_main.id, on_hand=0, reserved=0, incoming=0)

inv_main.on_hand += 20
db.session.add(inv_main)

movement_in = StockMovement(
    item_id=item.id,
    warehouse_id=warehouse_main.id,
    movement_type="IN",
    quantity=20,
    reference_type="PO",
    reference_id=po.id,
    created_at=datetime.utcnow()
)
db.session.add(movement_in)
db.session.commit()

print("✔ تم استلام 20 في المستودع الرئيسي")


print("\n==============================")
print("🔁 4) تحويل 7 قطع إلى المستودع الفرعي")
print("==============================")

# إنشاء سجل التحويل
transfer = StockTransfer(
    item_id=item.id,
    from_warehouse_id=warehouse_main.id,
    to_warehouse_id=warehouse_sub.id,
    quantity=7,
    note="تحويل تجريبي",
    created_at=datetime.utcnow()
)
db.session.add(transfer)

# OUT من المستودع الرئيسي
inv_main.on_hand -= 7
db.session.add(inv_main)

movement_out = StockMovement(
    item_id=item.id,
    warehouse_id=warehouse_main.id,
    movement_type="OUT",
    quantity=-7,
    reference_type="TRANSFER",
    reference_id=transfer.id,
    created_at=datetime.utcnow()
)
db.session.add(movement_out)

# IN إلى المستودع الفرعي
inv_sub = InventoryItem.query.filter_by(item_id=item.id, warehouse_id=warehouse_sub.id).first()
if not inv_sub:
    inv_sub = InventoryItem(item_id=item.id, warehouse_id=warehouse_sub.id, on_hand=0, reserved=0, incoming=0)

inv_sub.on_hand += 7
db.session.add(inv_sub)

movement_in2 = StockMovement(
    item_id=item.id,
    warehouse_id=warehouse_sub.id,
    movement_type="IN",
    quantity=7,
    reference_type="TRANSFER",
    reference_id=transfer.id,
    created_at=datetime.utcnow()
)
db.session.add(movement_in2)

db.session.commit()

print("✔ تم تحويل 7 قطع إلى المستودع الفرعي")


print("\n==============================")
print("🧾 5) إنشاء أمر بيع من المستودع الفرعي")
print("==============================")

so = SalesOrder(
    customer_id=customer.id,
    warehouse_id=warehouse_sub.id,
    status="CONFIRMED",
    order_date=datetime.utcnow()
)
db.session.add(so)
db.session.commit()

so_item = SalesOrderItem(
    sales_order_id=so.id,
    item_id=item.id,
    quantity=3,
    unit_price=7000,
    total_price=21000
)
db.session.add(so_item)
db.session.commit()

print("✔ تم إنشاء أمر بيع بكمية 3")


print("\n==============================")
print("🔒 6) حجز 3 من المستودع الفرعي")
print("==============================")

inv_sub.reserved += 3
db.session.add(inv_sub)

movement_rsv = StockMovement(
    item_id=item.id,
    warehouse_id=warehouse_sub.id,
    movement_type="RSV",
    quantity=3,
    reference_type="SO",
    reference_id=so.id,
    created_at=datetime.utcnow()
)
db.session.add(movement_rsv)
db.session.commit()

print("✔ تم حجز 3")


print("\n==============================")
print("🚚 7) تسليم 3 من المستودع الفرعي")
print("==============================")

inv_sub.on_hand -= 3
inv_sub.reserved -= 3
db.session.add(inv_sub)

movement_com = StockMovement(
    item_id=item.id,
    warehouse_id=warehouse_sub.id,
    movement_type="COM",
    quantity=-3,
    reference_type="SO",
    reference_id=so.id,
    created_at=datetime.utcnow()
)
db.session.add(movement_com)
db.session.commit()

print("✔ تم تسليم 3")


print("\n==============================")
print("📊 8) النتائج النهائية")
print("==============================")

print("\n📦 المستودع الرئيسي:")
print(f"- on_hand = {inv_main.on_hand}")
print(f"- reserved = {inv_main.reserved}")

print("\n📦 المستودع الفرعي:")
print(f"- on_hand = {inv_sub.on_hand}")
print(f"- reserved = {inv_sub.reserved}")

print("\n🔍 حركات المخزون:")
for m in StockMovement.query.order_by(StockMovement.id).all():
    print(f"  • {m.id} | {m.movement_type} | {m.quantity} | {m.reference_type} #{m.reference_id}")

print("\n🎉 انتهى الاختبار بنجاح!\n")