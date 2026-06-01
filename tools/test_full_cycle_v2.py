import sys, os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import time
from datetime import datetime

from app import create_app
from extensions import db

# ============================
#   MODELS
# ============================

from modules.items.models.items_model import Item, ItemUnit
from modules.customers.models.customers_model import Customer
from modules.suppliers.models.suppliers_model import Supplier
from modules.warehouses.models.warehouses_model import Warehouse

from modules.inventory.models.inventory_model import InventoryItem
from modules.inventory.models.stock_movement_model import StockMovement

from modules.purchase_orders.models.purchase_order_model import PurchaseOrder, PurchaseOrderItem

from modules.receiving.models.receiving_header import ReceivingHeader
from modules.receiving.models.receiving_line import ReceivingLine

from modules.sales_orders.models.sales_orders_model import SalesOrder, SalesOrderItem

# ============================
#   SERVICES
# ============================

from modules.purchase_orders.services import create_purchase_order

# 🔥 التعديل الصحيح
from modules.purchase_orders.services.workflow_service import (
    approve_purchase_order,
    cancel_purchase_order
)

from modules.purchase_orders.services.fullview_service import (
    get_purchase_order_fullview,
    get_purchase_order_extra,
    get_purchase_order_stats,
)

from modules.purchase_orders.services.report_service import (
    report_purchases,
    get_warehouse_purchase_data,
)

from modules.purchase_orders.services.analytics_service import (
    analyze_po,
    analyze_supplier,
    analyze_warehouse,
    analyze_category,
    global_kpis,
)

from modules.receiving.services.receiving_service import ReceivingService

from modules.sales_orders.services.sales_orders_service import create_sales_order
from modules.sales_orders.services.workflow_service import approve_sales_order, ship_sales_order

from modules.inventory.services.core.operations_coordinator import OperationsCoordinator

# ============================
#   USER MODEL (RBAC)
# ============================

from rbac.models.users import User


print("\n====================================================")
print("🔥 SUPER INTEGRATION TEST v2 — PURCHASING EDITION")
print("====================================================")

app = create_app()
app.app_context().push()

start_time = time.time()

# ============================================================
# 0) LOAD CURRENT USER
# ============================================================

current_user = User.query.filter_by(is_owner=True).first()
if not current_user:
    current_user = User.query.first()

print(f"✔ Current User Loaded: {current_user}")

# ============================================================
# HELPERS
# ============================================================

def _print_header(title):
    print("\n" + "=" * 30)
    print(title)
    print("=" * 30)

def _today_str():
    return datetime.utcnow().strftime("%Y-%m-%d")

def _assert(cond, msg):
    if not cond:
        raise AssertionError(msg)

# ============================================================
# 1) CLEAN TABLES
# ============================================================

_print_header("🧹 تنظيف كل الجداول الأساسية...")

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
    Supplier,
    Customer,
    Warehouse,
]

for model in tables:
    model.query.delete()

db.session.commit()
print("✔ تم تنظيف الجداول بالكامل")

# ============================================================
# 2) BASE DATA
# ============================================================

_print_header("📦 إنشاء بيانات أساسية...")

supplier = Supplier(name="Supplier A", tenant_id=1)
supplier_b = Supplier(name="Supplier B", tenant_id=1)

customer = Customer(name="Customer A", tenant_id=1)
warehouse = Warehouse(name="Main Warehouse", tenant_id=1)
warehouse_b = Warehouse(name="Secondary Warehouse", tenant_id=1)

item = Item(
    name="Test Item",
    normalized_name="Test Item",
    code="ITM-001",
    base_price=2000,
    cost_price=1500,
    tenant_id=1
)

item_b = Item(
    name="Category Item",
    normalized_name="Category Item",
    code="ITM-002",
    base_price=3000,
    cost_price=2200,
    tenant_id=1
)

db.session.add_all([supplier, supplier_b, customer, warehouse, warehouse_b, item, item_b])
db.session.flush()

unit = ItemUnit(item_id=item.id, name="قطعة", factor=1, is_base=True)
unit_b = ItemUnit(item_id=item_b.id, name="قطعة", factor=1, is_base=True)
db.session.add_all([unit, unit_b])
db.session.commit()

print(f"✔ IDs → Supplier={supplier.id}, SupplierB={supplier_b.id}, Customer={customer.id}, Warehouse={warehouse.id}, Item={item.id}, ItemB={item_b.id}")

# ============================================================
# 3) PO LIFECYCLE + MULTI-LEVEL APPROVAL
# ============================================================

_print_header("📜 اختبار دورة حياة أمر الشراء + الموافقات")

po_payload = {
    "order": {
        "supplier_id": supplier.id,
        "warehouse_id": warehouse.id,
        "order_date": _today_str(),
        "currency": "SYP",
        "exchange_rate": 1.0,
        "notes": "PO Lifecycle Test",
        "required_approval_level": 2,
    },
    "items": [
        {"item_id": item.id, "quantity": 20, "unit_price": 1000, "unit": "قطعة"},
    ],
}

po_id = create_purchase_order(po_payload)
po = PurchaseOrder.query.get(po_id)

print(f"✔ تم إنشاء PO (id={po.id}) بحالة ابتدائية: status={po.status}, status_sub={po.status_sub}")

print("➡ اعتماد المستوى 1...")
approve_purchase_order(po.id)
db.session.refresh(po)
print(f"✔ بعد المستوى 1: status={po.status}, status_sub={po.status_sub}, approval_level={po.approval_level}, approval_status={po.approval_status}")

print("➡ اعتماد المستوى 2...")
approve_purchase_order(po.id)
db.session.refresh(po)
print(f"✔ بعد المستوى 2: status={po.status}, status_sub={po.status_sub}, approval_level={po.approval_level}, approval_status={po.approval_status}")

# ============================================================
# 4) PO REJECTION
# ============================================================

_print_header("🧪 اختبار رفض أمر شراء")

po_reject_payload = {
    "order": {
        "supplier_id": supplier.id,
        "warehouse_id": warehouse.id,
        "order_date": _today_str(),
        "currency": "SYP",
        "exchange_rate": 1.0,
        "notes": "PO Rejection Test",
    },
    "items": [
        {"item_id": item.id, "quantity": 10, "unit_price": 900, "unit": "قطعة"},
    ],
}

po_reject_id = create_purchase_order(po_reject_payload)
po_r = PurchaseOrder.query.get(po_reject_id)

print(f"✔ تم إنشاء PO للرفض (id={po_r.id}) بحالة: {po_r.status}")

print("➡ إلغاء / رفض PO...")
cancel_purchase_order(po_reject_id)
db.session.refresh(po_r)

print(f"✔ بعد الرفض: status={po_r.status}, status_sub={po_r.status_sub}, approval_status={po_r.approval_status}")

# ============================================================
# 5) RECEIVING — PARTIAL + FULL
# ============================================================

_print_header("📦 اختبار الاستلام + تغيّر الحالة")

recv_po_payload = {
    "order": {
        "supplier_id": supplier_b.id,
        "warehouse_id": warehouse.id,
        "order_date": _today_str(),
        "currency": "SYP",
        "exchange_rate": 1.0,
        "notes": "PO Receiving Performance Test",
    },
    "items": [
        {"item_id": item.id, "quantity": 30, "unit_price": 1100, "unit": "قطعة"},
    ],
}

recv_po_id = create_purchase_order(recv_po_payload)
recv_po = PurchaseOrder.query.get(recv_po_id)

approve_purchase_order(recv_po.id)
db.session.refresh(recv_po)

print(f"✔ PO للاستلام (id={recv_po.id}) بحالة: {recv_po.status}")

print("\n➡ استلام جزئي (10 من 30)...")

recv_header_1 = ReceivingService.create_receiving(
    supplier_id=recv_po.supplier_id,
    warehouse_id=recv_po.warehouse_id,
    po_id=recv_po.id,
)

ReceivingService.confirm_receiving(
    recv_header_1.id,
    [{"po_item_id": recv_po.items[0].id, "item_id": item.id, "received_qty": 10, "unit_price": 1100}],
)

db.session.refresh(recv_po)
print(f"✔ بعد الاستلام الجزئي: status={recv_po.status}, status_sub={recv_po.status_sub}")

print("\n➡ استلام باقي الكمية (20 من 30)...")

recv_header_2 = ReceivingService.create_receiving(
    supplier_id=recv_po.supplier_id,
    warehouse_id=recv_po.warehouse_id,
    po_id=recv_po.id,
)

ReceivingService.confirm_receiving(
    recv_header_2.id,
    [{"po_item_id": recv_po.items[0].id, "item_id": item.id, "received_qty": 20, "unit_price": 1100}],
)

db.session.refresh(recv_po)
print(f"✔ بعد الاستلام الكامل: status={recv_po.status}, status_sub={recv_po.status_sub}")

# ============================================================
# 6) OVER RECEIVING
# ============================================================

_print_header("🚫 اختبار الاستلام الزائد")

over_po_payload = {
    "order": {
        "supplier_id": supplier.id,
        "warehouse_id": warehouse.id,
        "order_date": _today_str(),
        "currency": "SYP",
        "exchange_rate": 1.0,
        "notes": "PO Over Receiving Test",
    },
    "items": [
        {"item_id": item.id, "quantity": 5, "unit_price": 1000, "unit": "قطعة"},
    ],
}

over_po_id = create_purchase_order(over_po_payload)
over_po = PurchaseOrder.query.get(over_po_id)

approve_purchase_order(over_po.id)
db.session.refresh(over_po)

recv_over = ReceivingService.create_receiving(
    supplier_id=over_po.supplier_id,
    warehouse_id=over_po.warehouse_id,
    po_id=over_po.id,
)

try:
    ReceivingService.confirm_receiving(
        recv_over.id,
        [{"po_item_id": over_po.items[0].id, "item_id": item.id, "received_qty": 10, "unit_price": 1000}],
    )
    print("❌ النظام سمح باستلام زائد!")
except Exception as e:
    print(f"✔ النظام منع الاستلام الزائد كما يجب: {e}")

# ============================================================
# 7) ANALYTICS
# ============================================================

_print_header("📊 Supplier Analytics")
print(analyze_supplier(supplier.id))

_print_header("📊 Warehouse Analytics")
print(analyze_warehouse(warehouse.id))

_print_header("📊 Category Analytics")
print(analyze_category(None))

_print_header("📊 PO Analytics")
print(analyze_po(recv_po))

# ============================================================
# 8) GLOBAL KPIs
# ============================================================

_print_header("🌍 Global KPIs")
print(global_kpis())

# ============================================================
# 9) FULLVIEW / EXTRA / STATS
# ============================================================

_print_header("🔍 Fullview / Extra / Stats")
print(get_purchase_order_fullview(recv_po.id))
print(get_purchase_order_extra(recv_po.id))
print(get_purchase_order_stats(recv_po.id))

# ============================================================
# 10) REPORTS
# ============================================================

_print_header("📑 تقارير المشتريات")
print(str(report_purchases({}))[:200])
print(str(get_warehouse_purchase_data(warehouse.id))[:200])

# ============================================================
# 11) SUMMARY
# ============================================================

_print_header("📊 الملخص النهائي")

print("🔢 إجمالي الحركات:", StockMovement.query.count())
print("🧾 إجمالي PO:", PurchaseOrder.query.count())
print("🧾 إجمالي SO:", SalesOrder.query.count())

for inv in InventoryItem.query.all():
    print(f"📦 item={inv.item_id}, wh={inv.warehouse_id}, on_hand={inv.on_hand}, reserved={inv.reserved}, available={inv.available}")

elapsed = time.time() - start_time
print(f"\n⏱ الوقت المستغرق: {elapsed:.2f} ثانية")
print("\n🎉 SUPER INTEGRATION TEST v2 — PURCHASING EDITION COMPLETED SUCCESSFULLY!\n")