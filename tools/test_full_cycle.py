import sys, os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import time
from datetime import datetime

from app import create_app
from extensions import db

# Models
from modules.items.models.items_model import Item, ItemUnit
from modules.customers.models.customers_model import Customer
from modules.suppliers.models.suppliers_model import Supplier
from modules.warehouses.models.warehouses_model import Warehouse

from modules.inventory.models.inventory_model import InventoryItem
from modules.inventory.models.stock_movement_model import StockMovement

from modules.purchase_orders.models.purchase_order_model import PurchaseOrder, PurchaseOrderItem
from modules.receiving.models.receiving_header import ReceivingHeader
from modules.receiving.models.receiving_line import ReceivingLine
from modules.receiving.services.receiving_service import ReceivingService

from modules.sales_orders.models.sales_orders_model import SalesOrder, SalesOrderItem
from modules.sales_orders.services.sales_orders_service import create_sales_order
from modules.sales_orders.services.workflow_service import approve_sales_order, ship_sales_order

# محرك المخزون المباشر
from modules.inventory.services.core.operations_coordinator import OperationsCoordinator

print("\n====================================================")
print("🔥 SUPER INTEGRATION TEST — FULL CYCLE CERTIFICATION")
print("====================================================")

app = create_app()
app.app_context().push()

start_time = time.time()

# ============================================================
# 1) تنظيف الجداول
# ============================================================
print("\n🧹 تنظيف كل الجداول الأساسية...")

tables = [
    StockMovement,
    InventoryItem,
    ReceivingLine,
    ReceivingHeader,
    PurchaseOrderItem,
    PurchaseOrder,
    SalesOrderItem,
    SalesOrder,
    ItemUnit,
    Item,
]

for model in tables:
    model.query.delete()

db.session.commit()
print("✔ تم تنظيف الجداول بالكامل")

# ============================================================
# 2) إنشاء بيانات أساسية
# ============================================================
print("\n📦 إنشاء بيانات أساسية...")

supplier = Supplier(name="Supplier A", tenant_id=1)
customer = Customer(name="Customer A", tenant_id=1)
warehouse = Warehouse(name="Main Warehouse", tenant_id=1)

item = Item(
    name="Test Item",
    normalized_name="Test Item",
    code="ITM-001",
    base_price=2000,
    cost_price=1500,
    tenant_id=1
)

db.session.add_all([supplier, customer, warehouse, item])
db.session.flush()

unit = ItemUnit(item_id=item.id, name="قطعة", factor=1, is_base=True)
db.session.add(unit)
db.session.commit()

print(f"✔ IDs → Supplier={supplier.id}, Customer={customer.id}, Warehouse={warehouse.id}, Item={item.id}")

# ============================================================
# 3) PO1 — استلام كامل
# ============================================================
print("\n==============================")
print("📦 PO1 — استلام كامل")
print("==============================")

from modules.purchase_orders.services import create_purchase_order

po1_payload = {
    "order": {
        "supplier_id": supplier.id,
        "warehouse_id": warehouse.id,
        "order_date": datetime.utcnow().strftime("%Y-%m-%d"),
        "currency": "SYP",
        "exchange_rate": 1.0,
        "notes": "PO1 Full Receiving",
    },
    "items": [
        {"item_id": item.id, "quantity": 50, "unit_price": 1000, "unit": "قطعة"}
    ],
}

po1_id = create_purchase_order(po1_payload)
po1 = PurchaseOrder.query.get(po1_id)

po1.status = "approved"
db.session.commit()

# 🔥 التعديل 1 — إنشاء مستند الاستلام بشكل صحيح
recv1 = ReceivingService.create_receiving(
    supplier_id=po1.supplier_id,
    warehouse_id=po1.warehouse_id,
    po_id=po1.id,
    notes="PO1 Full Receiving"
)

# تجهيز السطور
lines = []
for i in po1.items:
    lines.append({
        "item_id": i.item_id,
        "quantity": i.quantity,
        "unit_price": i.unit_price,
        "unit": "قطعة"
    })

# 🔥 التعديل 2 — إضافة السطور
ReceivingService.add_lines(recv1.id, lines)

# 🔥 التعديل 3 — تأكيد الاستلام
ReceivingService.confirm_receiving(recv1.id)

inv = InventoryItem.query.filter_by(item_id=item.id, warehouse_id=warehouse.id).first()
print(f"✔ بعد الاستلام الكامل: on_hand={inv.on_hand}, available={inv.available}")

# ============================================================
# 4) PO2 — استلام جزئي
# ============================================================
print("\n==============================")
print("📦 PO2 — استلام جزئي")
print("==============================")

po2_payload = {
    "order": {
        "supplier_id": supplier.id,
        "warehouse_id": warehouse.id,
        "order_date": datetime.utcnow().strftime("%Y-%m-%d"),
        "currency": "SYP",
        "exchange_rate": 1.0,
        "notes": "PO2 Partial Receiving",
    },
    "items": [
        {"item_id": item.id, "quantity": 40, "unit_price": 1000, "unit": "قطعة"}
    ],
}

po2_id = create_purchase_order(po2_payload)
po2 = PurchaseOrder.query.get(po2_id)
po2.status = "approved"
db.session.commit()

# دفعة 1
recv2 = ReceivingService.create_receiving(
    supplier_id=po2.supplier_id,
    warehouse_id=po2.warehouse_id,
    po_id=po2.id,
    notes="PO2 Partial Receiving - Batch 1"
)

ReceivingService.add_lines(recv2.id, [{
    "item_id": item.id,
    "quantity": 20,
    "unit_price": 1000,
    "unit": "قطعة"
}])

ReceivingService.confirm_receiving(recv2.id)

inv = InventoryItem.query.filter_by(item_id=item.id, warehouse_id=warehouse.id).first()
print(f"✔ بعد الاستلام الجزئي: on_hand={inv.on_hand}, incoming={inv.incoming}")

# دفعة 2
recv2b = ReceivingService.create_receiving(
    supplier_id=po2.supplier_id,
    warehouse_id=po2.warehouse_id,
    po_id=po2.id,
    notes="PO2 Partial Receiving - Batch 2"
)

ReceivingService.add_lines(recv2b.id, [{
    "item_id": item.id,
    "quantity": 20,
    "unit_price": 1000,
    "unit": "قطعة"
}])

ReceivingService.confirm_receiving(recv2b.id)

inv = InventoryItem.query.filter_by(item_id=item.id, warehouse_id=warehouse.id).first()
print(f"✔ بعد إكمال الاستلام: on_hand={inv.on_hand}, incoming={inv.incoming}")

# ============================================================
# 5) PO3 — استلام زائد (متوقع أن يفشل)
# ============================================================
print("\n==============================")
print("📦 PO3 — استلام زائد (متوقع أن يفشل)")
print("==============================")

po3_payload = {
    "order": {
        "supplier_id": supplier.id,
        "warehouse_id": warehouse.id,
        "order_date": datetime.utcnow().strftime("%Y-%m-%d"),
        "currency": "SYP",
        "exchange_rate": 1.0,
        "notes": "PO3 Over Receiving",
    },
    "items": [
        {"item_id": item.id, "quantity": 10, "unit_price": 1000, "unit": "قطعة"}
    ],
}

po3_id = create_purchase_order(po3_payload)
po3 = PurchaseOrder.query.get(po3_id)
po3.status = "approved"
db.session.commit()

recv3 = ReceivingService.create_receiving(
    supplier_id=po3.supplier_id,
    warehouse_id=po3.warehouse_id,
    po_id=po3.id,
    notes="PO3 Over Receiving"
)

try:
    ReceivingService.add_lines(recv3.id, [{
        "item_id": item.id,
        "quantity": 15,
        "unit_price": 1000,
        "unit": "قطعة"
    }])
    ReceivingService.confirm_receiving(recv3.id)
    print("❌ خطأ: النظام سمح باستلام زائد وهذا غير صحيح!")
except Exception as e:
    print(f"✔ النظام منع الاستلام الزائد كما يجب: {e}")
 
# ============================================================
# 6) SO1 — شحن كامل
# ============================================================
print("\n==============================")
print("🚚 SO1 — شحن كامل")
print("==============================")

so1_payload = {
    "order": {
        "customer_id": customer.id,
        "warehouse_id": warehouse.id,
        "order_date": datetime.utcnow().strftime("%Y-%m-%d")
    },
    "items": [
        {"item_id": item.id, "quantity": 30, "unit_price": 2000}
    ],
}

so1_id = create_sales_order(so1_payload)
approve_sales_order(so1_id)
ship_sales_order(so1_id)

inv = InventoryItem.query.filter_by(item_id=item.id, warehouse_id=warehouse.id).first()
print(f"✔ بعد الشحن الكامل: on_hand={inv.on_hand}, reserved={inv.reserved}, available={inv.available}")

# ============================================================
# 7) SO2 — شحن جزئي
# ============================================================
print("\n==============================")
print("🚚 SO2 — شحن جزئي")
print("==============================")

so2_payload = {
    "order": {
        "customer_id": customer.id,
        "warehouse_id": warehouse.id,
        "order_date": datetime.utcnow().strftime("%Y-%m-%d")
    },
    "items": [
        {"item_id": item.id, "quantity": 20, "unit_price": 2000}
    ],
}

so2_id = create_sales_order(so2_payload)
approve_sales_order(so2_id)

# شحنة 1: 7
ship_sales_order(so2_id, [
    {"item_id": item.id, "quantity": 7, "unit_price": 2000}
])

inv = InventoryItem.query.filter_by(item_id=item.id, warehouse_id=warehouse.id).first()
print(f"✔ بعد الشحن الجزئي: on_hand={inv.on_hand}, reserved={inv.reserved}")

# شحنة 2: إكمال الشحن
ship_sales_order(so2_id)

inv = InventoryItem.query.filter_by(item_id=item.id, warehouse_id=warehouse.id).first()
print(f"✔ بعد إكمال الشحن: on_hand={inv.on_hand}, reserved={inv.reserved}")

# ============================================================
# 9) PO4 — استلام متعدد الدُفعات (Batch Receiving)
# ============================================================
print("\n==============================")
print("📦 PO4 — استلام متعدد الدُفعات")
print("==============================")

po4_payload = {
    "order": {
        "supplier_id": supplier.id,
        "warehouse_id": warehouse.id,
        "order_date": datetime.utcnow().strftime("%Y-%m-%d"),
        "currency": "SYP",
        "exchange_rate": 1.0,
        "notes": "PO4 Batch Receiving",
    },
    "items": [
        {"item_id": item.id, "quantity": 30, "unit_price": 1000, "unit": "قطعة"}
    ],
}

po4_id = create_purchase_order(po4_payload)
po4 = PurchaseOrder.query.get(po4_id)
po4.status = "approved"
db.session.commit()

# دفعة 1: 10
recv4_1 = ReceivingService.create_receiving(
    supplier_id=po4.supplier_id,
    warehouse_id=po4.warehouse_id,
    po_id=po4.id,
    notes="PO4 Batch 1"
)

ReceivingService.add_lines(recv4_1.id, [{
    "item_id": item.id,
    "quantity": 10,
    "unit_price": 1000,
    "unit": "قطعة"
}])

ReceivingService.confirm_receiving(recv4_1.id)

# دفعة 2: 10
recv4_2 = ReceivingService.create_receiving(
    supplier_id=po4.supplier_id,
    warehouse_id=po4.warehouse_id,
    po_id=po4.id,
    notes="PO4 Batch 2"
)

ReceivingService.add_lines(recv4_2.id, [{
    "item_id": item.id,
    "quantity": 10,
    "unit_price": 1000,
    "unit": "قطعة"
}])

ReceivingService.confirm_receiving(recv4_2.id)

# دفعة 3: 10
recv4_3 = ReceivingService.create_receiving(
    supplier_id=po4.supplier_id,
    warehouse_id=po4.warehouse_id,
    po_id=po4.id,
    notes="PO4 Batch 3"
)

ReceivingService.add_lines(recv4_3.id, [{
    "item_id": item.id,
    "quantity": 10,
    "unit_price": 1000,
    "unit": "قطعة"
}])

ReceivingService.confirm_receiving(recv4_3.id)

inv = InventoryItem.query.filter_by(item_id=item.id, warehouse_id=warehouse.id).first()
print(f"✔ بعد الاستلام المتعدد: on_hand={inv.on_hand}, incoming={inv.incoming}")

# ============================================================
# 10) SO3 — شحن متعدد الدُفعات (Batch Shipping)
# ============================================================
print("\n==============================")
print("🚚 SO3 — شحن متعدد الدُفعات")
print("==============================")

so3_payload = {
    "order": {
        "customer_id": customer.id,
        "warehouse_id": warehouse.id,
        "order_date": datetime.utcnow().strftime("%Y-%m-%d")
    },
    "items": [
        {"item_id": item.id, "quantity": 15, "unit_price": 2000}
    ],
}

so3_id = create_sales_order(so3_payload)
approve_sales_order(so3_id)

# شحنة 1: 5
ship_sales_order(so3_id, [
    {"item_id": item.id, "quantity": 5, "unit_price": 2000}
])

# شحنة 2: 5
ship_sales_order(so3_id, [
    {"item_id": item.id, "quantity": 5, "unit_price": 2000}
])

# شحنة 3: 5
ship_sales_order(so3_id, [
    {"item_id": item.id, "quantity": 5, "unit_price": 2000}
])

inv = InventoryItem.query.filter_by(item_id=item.id, warehouse_id=warehouse.id).first()
print(f"✔ بعد الشحن المتعدد: on_hand={inv.on_hand}, reserved={inv.reserved}")

# ============================================================
# 11) SO4 — إلغاء الحجز (URS)
# ============================================================
print("\n==============================")
print("🔁 SO4 — إلغاء الحجز (URS)")
print("==============================")

so4_payload = {
    "order": {
        "customer_id": customer.id,
        "warehouse_id": warehouse.id,
        "order_date": datetime.utcnow().strftime("%Y-%m-%d")
    },
    "items": [
        {"item_id": item.id, "quantity": 10, "unit_price": 2000}
    ],
}

so4_id = create_sales_order(so4_payload)
approve_sales_order(so4_id)

inv_before_urs = InventoryItem.query.filter_by(item_id=item.id, warehouse_id=warehouse.id).first()
print(f"قبل URS: reserved={inv_before_urs.reserved}, available={inv_before_urs.available}")

OperationsCoordinator.apply_urs(
    item_id=item.id,
    warehouse_id=warehouse.id,
    qty=10,
    ref_type="SO",
    ref_id=so4_id,
)

inv_after_urs = InventoryItem.query.filter_by(item_id=item.id, warehouse_id=warehouse.id).first()
print(f"✔ بعد URS: reserved={inv_after_urs.reserved}, available={inv_after_urs.available}")

# ============================================================
# 12) SO5 — شحن بدون حجز (متوقع أن يفشل)
# ============================================================
print("\n==============================")
print("🚫 SO5 — شحن بدون حجز (متوقع أن يفشل)")
print("==============================")

so5_payload = {
    "order": {
        "customer_id": customer.id,
        "warehouse_id": warehouse.id,
        "order_date": datetime.utcnow().strftime("%Y-%m-%d")
    },
    "items": [
        {"item_id": item.id, "quantity": 5, "unit_price": 2000}
    ],
}

so5_id = create_sales_order(so5_payload)

result = ship_sales_order(so5_id)
if not result:
    print("✔ النظام منع الشحن بدون حجز كما يجب")
else:
    print("❌ خطأ: النظام سمح بالشحن بدون حجز!")

# ============================================================
# 13) تحويل مستودعات (Warehouse Transfer)
# ============================================================
print("\n==============================")
print("🏭 تحويل مستودعات — Warehouse Transfer")
print("==============================")

warehouse_b = Warehouse(name="Secondary Warehouse", tenant_id=1)
db.session.add(warehouse_b)
db.session.commit()

OperationsCoordinator.apply_out(
    item_id=item.id,
    warehouse_id=warehouse.id,
    qty=10,
    ref_type="TRANSFER",
    ref_id=1,
)

OperationsCoordinator.apply_in(
    item_id=item.id,
    warehouse_id=warehouse_b.id,
    qty=10,
    ref_type="TRANSFER",
    ref_id=1,
)

inv_a = InventoryItem.query.filter_by(item_id=item.id, warehouse_id=warehouse.id).first()
inv_b = InventoryItem.query.filter_by(item_id=item.id, warehouse_id=warehouse_b.id).first()
print(f"✔ بعد التحويل: Main on_hand={inv_a.on_hand}, Secondary on_hand={inv_b.on_hand}")

# ============================================================
# 14) Stress Test بسيط للمخزون
# ============================================================
print("\n==============================")
print("🧪 Stress Test — حركات IN/OUT متكررة")
print("==============================")

for i in range(10):
    OperationsCoordinator.apply_in(
        item_id=item.id,
        warehouse_id=warehouse.id,
        qty=1,
        ref_type="STRESS_IN",
        ref_id=i,
    )
    OperationsCoordinator.apply_out(
        item_id=item.id,
        warehouse_id=warehouse.id,
        qty=1,
        ref_type="STRESS_OUT",
        ref_id=i,
    )

inv_stress = InventoryItem.query.filter_by(item_id=item.id, warehouse_id=warehouse.id).first()
print(f"✔ بعد Stress Test: on_hand={inv_stress.on_hand}, reserved={inv_stress.reserved}, available={inv_stress.available}")

# ============================================================
# 15) Adjustment Test
# ============================================================
print("\n==============================")
print("🔧 Adjustment Test")
print("==============================")

OperationsCoordinator.execute("adjustment", {
    "item_id": item.id,
    "warehouse_id": warehouse.id,
    "qty": 5,
    "ref_type": "ADJ",
    "ref_id": 1,
    "note": "Adjustment +5"
})

OperationsCoordinator.execute("adjustment", {
    "item_id": item.id,
    "warehouse_id": warehouse.id,
    "qty": -3,
    "ref_type": "ADJ",
    "ref_id": 2,
    "note": "Adjustment -3"
})

inv_adj = InventoryItem.query.filter_by(item_id=item.id, warehouse_id=warehouse.id).first()
print(f"✔ بعد Adjustment: on_hand={inv_adj.on_hand}, reserved={inv_adj.reserved}, available={inv_adj.available}")

# ============================================================
# 16) Correction Test
# ============================================================
print("\n==============================")
print("🎯 Correction Test")
print("==============================")

inv_before = InventoryItem.query.filter_by(item_id=item.id, warehouse_id=warehouse.id).first()
current_qty = inv_before.on_hand

OperationsCoordinator.execute("correction", {
    "item_id": item.id,
    "warehouse_id": warehouse.id,
    "current_qty": current_qty,
    "target_qty": current_qty + 10,
    "ref_type": "COR",
    "ref_id": 1,
    "note": "Correction to higher"
})

inv_mid = InventoryItem.query.filter_by(item_id=item.id, warehouse_id=warehouse.id).first()

OperationsCoordinator.execute("correction", {
    "item_id": item.id,
    "warehouse_id": warehouse.id,
    "current_qty": inv_mid.on_hand,
    "target_qty": inv_mid.on_hand - 7,
    "ref_type": "COR",
    "ref_id": 2,
    "note": "Correction to lower"
})

inv_cor = InventoryItem.query.filter_by(item_id=item.id, warehouse_id=warehouse.id).first()
print(f"✔ بعد Correction: on_hand={inv_cor.on_hand}, reserved={inv_cor.reserved}, available={inv_cor.available}")

# ============================================================
# 17) Cycle Count Test
# ============================================================
print("\n==============================")
print("📦 Cycle Count Test")
print("==============================")

inv_before_cc = InventoryItem.query.filter_by(item_id=item.id, warehouse_id=warehouse.id).first()
actual_count = inv_before_cc.on_hand + 3

OperationsCoordinator.execute("cycle_count", {
    "item_id": item.id,
    "warehouse_id": warehouse.id,
    "current_qty": inv_before_cc.on_hand,
    "target_qty": actual_count,
    "ref_type": "CC",
    "ref_id": 1,
    "note": "Cycle Count Adjustment"
})

inv_cc = InventoryItem.query.filter_by(item_id=item.id, warehouse_id=warehouse.id).first()
print(f"✔ بعد Cycle Count: on_hand={inv_cc.on_hand}, reserved={inv_cc.reserved}, available={inv_cc.available}")

# ============================================================
# 18) Reversal Test
# ============================================================
print("\n==============================")
print("🔁 Reversal Test")
print("==============================")

last_reversible = StockMovement.query.filter(
    StockMovement.movement_type.in_(["IN", "OUT", "TR_IN", "TR_OUT"])
).order_by(StockMovement.id.desc()).first()

if last_reversible:
    OperationsCoordinator.execute("reversal", {
        "movement_id": last_reversible.id,
        "reason": "Reversal Test"
    })

    inv_rev = InventoryItem.query.filter_by(item_id=item.id, warehouse_id=warehouse.id).first()
    print(f"✔ بعد Reversal: on_hand={inv_rev.on_hand}, reserved={inv_rev.reserved}, available={inv_rev.available}")
else:
    print("⚠️ لا توجد حركة قابلة للعكس لإجراء الاختبار.")

# ============================================================
# 19) Mixed Stress Test
# ============================================================
print("\n==============================")
print("🧪 Stress Test — عمليات مختلطة")
print("==============================")

import random

for i in range(20):
    op = random.choice(["adjustment", "correction"])
    inv_now = InventoryItem.query.filter_by(item_id=item.id, warehouse_id=warehouse.id).first()

    if op == "adjustment":
        qty = random.choice([1, -1, 2, -2])
        OperationsCoordinator.execute("adjustment", {
            "item_id": item.id,
            "warehouse_id": warehouse.id,
            "qty": qty,
            "ref_type": "STRESS_ADJ",
            "ref_id": i,
        })

    else:
        target = max(0, inv_now.on_hand + random.choice([-3, -1, 0, 1, 3]))
        OperationsCoordinator.execute("correction", {
            "item_id": item.id,
            "warehouse_id": warehouse.id,
            "current_qty": inv_now.on_hand,
            "target_qty": target,
            "ref_type": "STRESS_COR",
            "ref_id": i,
            "note": f"Auto correction during stress test #{i}"
        })

inv_stress2 = InventoryItem.query.filter_by(item_id=item.id, warehouse_id=warehouse.id).first()
print(f"✔ بعد Stress Test الجديد: on_hand={inv_stress2.on_hand}, reserved={inv_stress2.reserved}, available={inv_stress2.available}")

# ============================================================
# 20) الملخص النهائي
# ============================================================
print("\n==============================")
print("📊 الملخص النهائي")
print("==============================")

print("🔢 إجمالي الحركات:", StockMovement.query.count())
print("🧾 إجمالي PO:", PurchaseOrder.query.count())
print("🧾 إجمالي SO:", SalesOrder.query.count())

inv = InventoryItem.query.filter_by(item_id=item.id, warehouse_id=warehouse.id).first()
print(f"\n📦 المخزون النهائي: on_hand={inv.on_hand}, reserved={inv.reserved}, available={inv.available}")

elapsed = time.time() - start_time
print(f"\n⏱ الوقت المستغرق: {elapsed:.2f} ثانية")

print("\n🎉 SUPER INTEGRATION TEST COMPLETED SUCCESSFULLY!\n")       