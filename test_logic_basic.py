from datetime import datetime
from app import create_app
from extensions import db

from models.items import Item
from models.warehouses import Warehouse
from models.inventory import InventoryItem
from models.stock_movement import StockMovement
from models.stock_transfer import StockTransfer

print("\n==============================")
print("🧪 BASIC LOGIC TEST — INVENTORY")
print("==============================")

app = create_app()
app.app_context().push()

# 1) تنظيف الجداول المتعلقة
print("\n🧹 تنظيف البيانات القديمة...")
for model in [StockMovement, StockTransfer, InventoryItem, Item, Warehouse]:
    model.query.delete()
db.session.commit()
print("✔ تم التنظيف")

# 2) إنشاء صنف ومستودعين
print("\n📦 إنشاء صنف ومستودعين...")
item = Item(name="Logic Test Item", sku="LOGIC-001", base_unit="قطعة", base_price=1000)
wh_main = Warehouse(name="WH-LOGIC-MAIN")
wh_sub = Warehouse(name="WH-LOGIC-SUB")

db.session.add_all([item, wh_main, wh_sub])
db.session.commit()
print(f"✔ Item ID = {item.id}, WH_MAIN ID = {wh_main.id}, WH_SUB ID = {wh_sub.id}")

# 3) إنشاء سجل مخزون للمستودع الرئيسي
print("\n📊 إنشاء سجل مخزون للمستودع الرئيسي...")
inv_main = InventoryItem(
    item_id=item.id,
    warehouse_id=wh_main.id,
    on_hand=0,
    reserved=0,
    incoming=0
)
db.session.add(inv_main)
db.session.commit()
print(f"✔ InventoryItem MAIN ID = {inv_main.id}")

# 4) استلام 100 قطعة (apply_in)
print("\n➕ استلام 100 قطعة في المستودع الرئيسي...")
inv_main.apply_in(100, "TEST_PO", 1)
db.session.commit()
print(f"✔ on_hand بعد الاستلام = {inv_main.on_hand} (المفروض 100)")

# 5) تحويل 30 قطعة للمستودع الفرعي
print("\n🔁 تحويل 30 قطعة إلى المستودع الفرعي...")
transfer = inv_main.apply_transfer(wh_sub.id, 30)
db.session.commit()
print(f"✔ تم إنشاء تحويل ID = {transfer.id}")

# تحديث الكيانات من جديد من قاعدة البيانات
inv_main = InventoryItem.query.filter_by(item_id=item.id, warehouse_id=wh_main.id).first()
inv_sub = InventoryItem.query.filter_by(item_id=item.id, warehouse_id=wh_sub.id).first()

print(f"📦 المستودع الرئيسي — on_hand = {inv_main.on_hand} (المفروض 70)")
print(f"📦 المستودع الفرعي — on_hand = {inv_sub.on_hand} (المفروض 30)")

# 6) حجز 10 قطع من المستودع الفرعي ثم تسليمها
print("\n🧾 حجز 10 قطع ثم تسليمها من المستودع الفرعي...")
inv_sub.apply_rsv(10, "TEST_SO", 1)
inv_sub.apply_com(10, "TEST_SO", 1)
db.session.commit()

inv_sub = InventoryItem.query.filter_by(item_id=item.id, warehouse_id=wh_sub.id).first()
print(f"📦 المستودع الفرعي بعد البيع — on_hand = {inv_sub.on_hand} (المفروض 20)")
print(f"📦 المستودع الفرعي بعد البيع — reserved = {inv_sub.reserved} (المفروض 0)")

# 7) إحصائيات الحركات
movements_count = StockMovement.query.count()
transfers_count = StockTransfer.query.count()

print("\n==============================")
print("📊 النتائج النهائية")
print("==============================")
print(f"🔢 إجمالي حركات المخزون: {movements_count} (المفروض 4 أو أكثر حسب التفاصيل)")
print(f"🔁 إجمالي التحويلات: {transfers_count} (المفروض 1)")
print("\n🎉 BASIC LOGIC TEST COMPLETED!\n")