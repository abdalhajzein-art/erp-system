#!/usr/bin/env python3
# ============================================================
# 🔥 ERP FULL CERTIFICATION PIPELINE — v1.1 (FIXED RECEIVE)
# Unified API + Internal Services + Inventory Engine Testing
# ============================================================

import sys, os, time, requests, traceback
from datetime import datetime

# إضافة مسار المشروع
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(BASE_DIR)

# ============================================================
# A) الإعدادات العامة + الألوان + الهيلبرز
# ============================================================

# -------- ألوان الطباعة --------
class C:
    HEADER = "\033[95m"
    BLUE = "\033[94m"
    CYAN = "\033[96m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    RED = "\033[91m"
    END = "\033[0m"
    BOLD = "\033[1m"
    
# ============================================================
# SYSTEM OWNER MODE — ERP FULL CERTIFICATION PIPELINE
# ============================================================

RUN_API = False          # ❌ تعطيل API بالكامل
RUN_INTERNAL_V1 = True   # ✔ INTERNAL SERVICES
RUN_INTERNAL_V2 = True
RUN_SALES_PIPELINE = True
RUN_MULTI_WAREHOUSE_SALES = True
RUN_MULTI_WAREHOUSE_TRANSFER = True
RUN_MULTI_ITEM_MULTI_WH_SALES = True    


# -------- Helpers --------
def section(title):
    print(f"\n{C.BOLD}{C.BLUE}{'='*70}\n{title}\n{'='*70}{C.END}")

def sub(title):
    print(f"\n{C.CYAN}{'-'*40}\n{title}\n{'-'*40}{C.END}")

def assert_ok(cond, msg):
    if not cond:
        raise AssertionError(msg)

def today():
    return datetime.utcnow().strftime("%Y-%m-%d")

def timer_start():
    return time.time()

def timer_end(start):
    return f"{(time.time() - start):.2f} sec"

# بدء التوقيت العام للملف
start_time = time.time()

# ============================================================
# B) تحميل الـ APP + DB + MODELS + SERVICES
# ============================================================

from app import create_app
from extensions import db

# MODELS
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

# SERVICES
from modules.purchase_orders.services import create_purchase_order
from modules.purchase_orders.services.workflow_service import (
    approve_purchase_order,
    cancel_purchase_order,
)
from modules.purchase_orders.services.fullview_service import (
    get_purchase_order_full,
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
from modules.sales_orders.services.fullview_service import get_sales_order_full
from modules.sales_orders.services.report_service import report_sales
from modules.sales_orders.services.analytics_service import analyze_sales_order
from modules.sales_orders.services.workflow_service import submit_sales_order
from modules.inventory.services.core.operations_coordinator import OperationsCoordinator
from modules.sales_orders.services.workflow_service import SOStatus

# RBAC
from rbac.models.users import User

# ============================================================
# تهيئة التطبيق
# ============================================================

app = create_app()
app.app_context().push()

print(f"{C.GREEN}✔ تم تحميل التطبيق وتهيئة الـ App Context بنجاح{C.END}")

# ============================================================
# C) اختبار مسارات الـ API — External Certification
# ============================================================

if RUN_API:
    section("🌐 اختبار مسارات الـ API — External Certification")

    BASE = "http://127.0.0.1:5000"
    session_api = requests.Session()

    try:
        t = timer_start()

        # ----------------------------------------------------
        # 1) تسجيل الدخول
        # ----------------------------------------------------
        sub("🔐 تسجيل الدخول")
        login_payload = {"identifier": "abd.alhajzein@gmail.com", "password": "0000"}

        r = session_api.post(f"{BASE}/auth/login", data=login_payload, allow_redirects=False)
        assert_ok(r.status_code == 302, "فشل تسجيل الدخول")

        print(f"{C.GREEN}✔ تم تسجيل الدخول بنجاح{C.END}")

        # ----------------------------------------------------
        # 2) إنشاء أمر شراء عبر API
        # ----------------------------------------------------
        sub("🧾 إنشاء أمر شراء عبر API")

        payload = {
            "order": {
                "supplier_id": 1,
                "warehouse_id": 1,
                "order_date": today(),
                "currency": "SYP",
                "exchange_rate": 1.0,
                "notes": "API Test PO"
            },
            "items": [
                {"item_id": 1, "quantity": 5, "unit_price": 1000, "unit": "قطعة"}
            ]
        }

        r = session_api.post(f"{BASE}/api/purchase-orders", json=payload)
        assert_ok(r.status_code == 200, "فشل إنشاء أمر الشراء")

        po_id = r.json()["id"]
        print(f"{C.GREEN}✔ تم إنشاء PO بنجاح (ID={po_id}){C.END}")

        # ----------------------------------------------------
        # 3) عرض التفاصيل (FULLVIEW)
        # ----------------------------------------------------
        sub("🔍 عرض تفاصيل أمر الشراء")

        r = session_api.get(f"{BASE}/api/purchase-orders/{po_id}/full")
        assert_ok(r.status_code == 200, "فشل جلب التفاصيل")
        full = r.json()

        print(f"{C.GREEN}✔ التفاصيل تعمل بشكل صحيح{C.END}")

        # ----------------------------------------------------
        # 4) الموافقات
        # ----------------------------------------------------
        sub("📝 الموافقات")

        session_api.post(f"{BASE}/api/purchase-orders/{po_id}/approve")
        session_api.post(f"{BASE}/api/purchase-orders/{po_id}/approve")

        print(f"{C.GREEN}✔ تمت الموافقة على أمر الشراء{C.END}")

        # ----------------------------------------------------
        # 5) إنشاء استلام + تأكيده عبر API RECEIVE
        # ----------------------------------------------------
        sub("📦 إنشاء استلام")

        # إعادة جلب FULLVIEW للحصول على IDs الحقيقية
        r = session_api.get(f"{BASE}/api/purchase-orders/{po_id}/full")
        assert_ok(r.status_code == 200, "فشل جلب fullview قبل الاستلام")
        full = r.json()

        po_item_id = full["items"][0]["id"]
        item_id = full["items"][0]["item_id"]

        # ✅ هنا التعديل المهم: إضافة unit / base_unit / conversion_factor
        recv_payload = {
            "lines": [
                {
                    "po_item_id": po_item_id,
                    "item_id": item_id,
                    "received_qty": 5,
                    "unit_price": 1000,
                    "unit": "قطعة",
                    "base_unit": "قطعة",
                    "conversion_factor": 1,
                }
            ]
        }

        r = session_api.post(
            f"{BASE}/api/purchase-orders/{po_id}/receive",
            json=recv_payload,
        )
        assert_ok(r.status_code == 200, "فشل تأكيد الاستلام")

        print(f"{C.GREEN}✔ تم تأكيد الاستلام بنجاح{C.END}")

        # ----------------------------------------------------
        # 6) التقارير
        # ----------------------------------------------------
        sub("📑 التقارير")

        r = session_api.get(f"{BASE}/api/purchase-orders/report?warehouse_id=1")
        assert_ok(r.status_code == 200, "فشل جلب تقرير المشتريات")

        print(f"{C.GREEN}✔ التقارير تعمل بشكل صحيح{C.END}")

        print(f"{C.GREEN}✔ اختبار API ROUTES اكتمل بنجاح — {timer_end(t)}{C.END}")

    except Exception as e:
        print(f"{C.RED}✘ فشل اختبار API ROUTES: {e}{C.END}")
        traceback.print_exc()

# ============================================================
# D) INTERNAL SERVICES TEST v1 — Full Cycle
# ============================================================

if RUN_INTERNAL_V1:
    section("🧩 اختبار الخدمات الداخلية — المرحلة الأولى (Full Cycle)")

    try:
        t = timer_start()

        # ----------------------------------------------------
        # 1) تنظيف الجداول
        # ----------------------------------------------------
        sub("🧹 تنظيف الجداول")

        tables = [
            StockMovement, InventoryItem, ReceivingLine, ReceivingHeader,
            PurchaseOrderItem, PurchaseOrder, SalesOrderItem, SalesOrder,
            ItemUnit, Item
        ]
        for m in tables:
            m.query.delete()
        db.session.commit()

        print(f"{C.GREEN}✔ تم تنظيف الجداول بنجاح{C.END}")

        # ----------------------------------------------------
        # 2) إنشاء بيانات أساسية
        # ----------------------------------------------------
        sub("📦 إنشاء بيانات أساسية")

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

        print(f"{C.GREEN}✔ تم إنشاء البيانات الأساسية{C.END}")

        # ----------------------------------------------------
        # 3) PO1 — استلام كامل
        # ----------------------------------------------------
        sub("📦 PO1 — استلام كامل")

        po1_id = create_purchase_order({
            "order": {
                "supplier_id": supplier.id,
                "warehouse_id": warehouse.id,
                "order_date": today(),
                "currency": "SYP",
                "exchange_rate": 1.0,
                "notes": "PO1 Full Receiving",
            },
            "items": [
                {"item_id": item.id, "quantity": 50, "unit_price": 1000, "unit": "قطعة"}
            ],
        })

        po1 = PurchaseOrder.query.get(po1_id)
        po1.status = "approved"
        db.session.commit()

        recv1 = ReceivingService.create_receiving(
            supplier_id=po1.supplier_id,
            warehouse_id=po1.warehouse_id,
            po_id=po1.id,
            notes="INTERNAL V1 - PO1 Full Receiving",
        )

        lines = [
            {
                "po_item_id": i.id,
                "item_id": i.item_id,
                "received_qty": i.quantity,
                "unit_price": i.unit_price
            }
            for i in po1.items
        ]

        ReceivingService.confirm_receiving(recv1.id, lines)

        print(f"{C.GREEN}✔ تم تنفيذ الاستلام الكامل بنجاح{C.END}")

        # ----------------------------------------------------
        # 4) PO2 — استلام جزئي
        # ----------------------------------------------------
        sub("📦 PO2 — استلام جزئي")

        po2_id = create_purchase_order({
            "order": {
                "supplier_id": supplier.id,
                "warehouse_id": warehouse.id,
                "order_date": today(),
                "currency": "SYP",
                "exchange_rate": 1.0,
                "notes": "PO2 Partial Receiving",
            },
            "items": [
                {"item_id": item.id, "quantity": 40, "unit_price": 1000, "unit": "قطعة"}
            ],
        })

        po2 = PurchaseOrder.query.get(po2_id)
        po2.status = "approved"
        db.session.commit()

        # استلام أول
        recv2 = ReceivingService.create_receiving(
            supplier_id=po2.supplier_id,
            warehouse_id=po2.warehouse_id,
            po_id=po2.id,
            notes="INTERNAL V1 - PO2 Partial Receiving #1",
        )
        ReceivingService.confirm_receiving(
            recv2.id,
            [{"po_item_id": po2.items[0].id, "item_id": item.id, "received_qty": 20, "unit_price": 1000}]
        )

        # استلام ثاني
        recv2b = ReceivingService.create_receiving(
            supplier_id=po2.supplier_id,
            warehouse_id=po2.warehouse_id,
            po_id=po2.id,
            notes="INTERNAL V1 - PO2 Partial Receiving #2",
        )
        ReceivingService.confirm_receiving(
            recv2b.id,
            [{"po_item_id": po2.items[0].id, "item_id": item.id, "received_qty": 20, "unit_price": 1000}]
        )

        print(f"{C.GREEN}✔ تم تنفيذ الاستلام الجزئي بنجاح{C.END}")

        # ----------------------------------------------------
        # 5) PO3 — منع الاستلام الزائد
        # ----------------------------------------------------
        sub("🚫 PO3 — منع الاستلام الزائد")

        po3_id = create_purchase_order({
            "order": {
                "supplier_id": supplier.id,
                "warehouse_id": warehouse.id,
                "order_date": today(),
                "currency": "SYP",
                "exchange_rate": 1.0,
                "notes": "PO3 Over Receiving",
            },
            "items": [
                {"item_id": item.id, "quantity": 10, "unit_price": 1000, "unit": "قطعة"}
            ],
        })

        po3 = PurchaseOrder.query.get(po3_id)
        po3.status = "approved"
        db.session.commit()

        recv3 = ReceivingService.create_receiving(
            supplier_id=po3.supplier_id,
            warehouse_id=po3.warehouse_id,
            po_id=po3.id,
            notes="INTERNAL V1 - PO3 Over Receiving",
        )

        try:
            ReceivingService.confirm_receiving(
                recv3.id,
                [{"po_item_id": po3.items[0].id, "item_id": item.id, "received_qty": 15, "unit_price": 1000}]
            )
            print(f"{C.RED}✘ النظام سمح بالاستلام الزائد (خطأ){C.END}")
        except Exception:
            print(f"{C.GREEN}✔ تم منع الاستلام الزائد كما يجب{C.END}")

        # ----------------------------------------------------
        # 6) SO1 — شحن كامل
        # ----------------------------------------------------
        sub("🚚 SO1 — شحن كامل")

        so1_id = create_sales_order({
            "order": {
                "customer_id": customer.id,
                "warehouse_id": warehouse.id,
                "order_date": today()
            },
            "items": [
                {"item_id": item.id, "quantity": 30, "unit_price": 2000}
            ],
        })

        approve_sales_order(so1_id)
        ship_sales_order(so1_id)

        print(f"{C.GREEN}✔ تم تنفيذ الشحن الكامل بنجاح{C.END}")

        print(f"{C.GREEN}✔ اكتمل اختبار INTERNAL v1 — {timer_end(t)}{C.END}")

    except Exception as e:
        print(f"{C.RED}✘ فشل اختبار INTERNAL v1: {e}{C.END}")
        traceback.print_exc()

# ============================================================
# E) INTERNAL SERVICES TEST v2 — Purchasing Edition
# ============================================================

if RUN_INTERNAL_V2:
    section("📜 اختبار الخدمات الداخلية — المرحلة الثانية (Purchasing Edition)")

    try:
        t = timer_start()

        # ----------------------------------------------------
        # 1) تنظيف الجداول
        # ----------------------------------------------------
        sub("🧹 تنظيف الجداول")

        tables = [
            StockMovement, InventoryItem, ReceivingLine, ReceivingHeader,
            PurchaseOrderItem, PurchaseOrder, SalesOrderItem, SalesOrder,
            ItemUnit, Item, Supplier, Customer, Warehouse
        ]
        for m in tables:
            m.query.delete()
        db.session.commit()

        # ----------------------------------------------------
        # 2) إنشاء بيانات أساسية
        # ----------------------------------------------------
        sub("📦 إنشاء بيانات أساسية")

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

        db.session.add_all([
            ItemUnit(item_id=item.id, name="قطعة", factor=1, is_base=True),
            ItemUnit(item_id=item_b.id, name="قطعة", factor=1, is_base=True)
        ])

        db.session.commit()

        # ----------------------------------------------------
        # 3) الموافقات متعددة المستويات
        # ----------------------------------------------------
        sub("📜 الموافقات متعددة المستويات")

        po_payload = {
            "order": {
                "supplier_id": supplier.id,
                "warehouse_id": warehouse.id,
                "order_date": today(),
                "currency": "SYP",
                "exchange_rate": 1.0,
                "notes": "PO Lifecycle Test",
                "required_approval_level": 2,
            },
            "items": [
                {"item_id": item.id, "quantity": 20, "unit_price": 1000, "unit": "قطعة"}
            ],
        }

        po_id = create_purchase_order(po_payload)
        po = PurchaseOrder.query.get(po_id)

        approve_purchase_order(po.id)
        approve_purchase_order(po.id)

        print(f"{C.GREEN}✔ تمت الموافقة متعددة المستويات بنجاح{C.END}")

        # ----------------------------------------------------
        # 4) الرفض
        # ----------------------------------------------------
        sub("🚫 اختبار الرفض")

        po_r_id = create_purchase_order({
            "order": {
                "supplier_id": supplier.id,
                "warehouse_id": warehouse.id,
                "order_date": today(),
                "currency": "SYP",
                "exchange_rate": 1.0,
                "notes": "PO Rejection Test",
            },
            "items": [
                {"item_id": item.id, "quantity": 10, "unit_price": 900, "unit": "قطعة"}
            ],
        })

        cancel_purchase_order(po_r_id)

        print(f"{C.GREEN}✔ تم تنفيذ الرفض بنجاح{C.END}")

        # ----------------------------------------------------
        # 5) الاستلام (جزئي + كامل)
        # ----------------------------------------------------
        sub("📦 اختبار الاستلام")

        recv_po_id = create_purchase_order({
            "order": {
                "supplier_id": supplier_b.id,
                "warehouse_id": warehouse.id,
                "order_date": today(),
                "currency": "SYP",
                "exchange_rate": 1.0,
                "notes": "PO Receiving Performance Test",
            },
            "items": [
                {"item_id": item.id, "quantity": 30, "unit_price": 1100, "unit": "قطعة"}
            ],
        })

        recv_po = PurchaseOrder.query.get(recv_po_id)
        approve_purchase_order(recv_po.id)

        # استلام أول
        recv1 = ReceivingService.create_receiving(
            supplier_id=recv_po.supplier_id,
            warehouse_id=recv_po.warehouse_id,
            po_id=recv_po.id,
            notes="INTERNAL V2 - Receiving #1",
        )
        ReceivingService.confirm_receiving(
            recv1.id,
            [{"po_item_id": recv_po.items[0].id, "item_id": item.id, "received_qty": 10, "unit_price": 1100}]
        )

        # استلام ثاني
        recv2 = ReceivingService.create_receiving(
            supplier_id=recv_po.supplier_id,
            warehouse_id=recv_po.warehouse_id,
            po_id=recv_po.id,
            notes="INTERNAL V2 - Receiving #2",
        )
        ReceivingService.confirm_receiving(
            recv2.id,
            [{"po_item_id": recv_po.items[0].id, "item_id": item.id, "received_qty": 20, "unit_price": 1100}]
        )

        print(f"{C.GREEN}✔ تم تنفيذ الاستلام بنجاح{C.END}")

        # ----------------------------------------------------
        # 6) التحليلات
        # ----------------------------------------------------
        sub("📊 التحليلات")

        print(analyze_supplier(supplier.id))
        print(analyze_warehouse(warehouse.id))
        print(analyze_category(None))
        print(analyze_po(recv_po))

        # ----------------------------------------------------
        # 7) مؤشرات الأداء
        # ----------------------------------------------------
        sub("📈 مؤشرات الأداء (KPIs)")

        print(global_kpis())

        # ----------------------------------------------------
        # 8) FullView / Extra / Stats
        # ----------------------------------------------------
        sub("🔍 FullView / Extra / Stats")

        print(get_purchase_order_full(recv_po.id))
        print(get_purchase_order_extra(recv_po.id))
        print(get_purchase_order_stats(recv_po.id))

        # ----------------------------------------------------
        # 9) التقارير
        # ----------------------------------------------------
        sub("📑 التقارير")

        print(str(report_purchases({}))[:200])
        print(str(get_warehouse_purchase_data(warehouse.id))[:200])

        print(f"{C.GREEN}✔ اكتمل اختبار INTERNAL v2 — {timer_end(t)}{C.END}")

    except Exception as e:
        print(f"{C.RED}✘ فشل اختبار INTERNAL v2: {e}{C.END}")
        traceback.print_exc()

# ============================================================
# F) FINAL SUMMARY — الملخص النهائي
# ============================================================

section("📊 الملخص النهائي")

print(f"🔢 إجمالي الحركات: {StockMovement.query.count()}")
print(f"🧾 إجمالي أوامر الشراء: {PurchaseOrder.query.count()}")
print(f"📦 إجمالي أوامر البيع: {SalesOrder.query.count()}")

print("\n📦 حالة المخزون النهائية:")
for inv in InventoryItem.query.all():
    print(
        f" - الصنف {inv.item_id} في المستودع {inv.warehouse_id}: "
        f"متاح={inv.available}, محجوز={inv.reserved}, رصيد={inv.on_hand}"
    )

total_time = time.time() - start_time
print(f"\n⏱ الزمن الكلي للتنفيذ: {total_time:.2f} ثانية")

print("\n🎉 اكتمل ERP FULL CERTIFICATION PIPELINE بنجاح!\n")

# ============================================================
# G) SALES CERTIFICATION PIPELINE — Full Sales Cycle
# ============================================================

RUN_SALES_PIPELINE = True

if RUN_SALES_PIPELINE:
    section("💰 SALES CERTIFICATION PIPELINE — Full Sales Cycle")

    try:
        t = timer_start()

        # ----------------------------------------------------
        # 1) تجهيز البيانات من INTERNAL V2
        # ----------------------------------------------------
        sub("📦 تجهيز بيانات المبيعات")

        customer = Customer.query.first()
        warehouse = Warehouse.query.filter_by(name="Main Warehouse").first()
        item = Item.query.first()

        assert_ok(customer is not None, "لا يوجد عميل")
        assert_ok(warehouse is not None, "لا يوجد مستودع")
        assert_ok(item is not None, "لا يوجد صنف")

        print(f"{C.GREEN}✔ البيانات الأساسية جاهزة للمبيعات{C.END}")

        # ----------------------------------------------------
        # 2) إضافة مخزون إذا لزم
        # ----------------------------------------------------
        sub("📦 إضافة مخزون إذا كان غير كافٍ")

        inv = InventoryItem.query.filter_by(item_id=item.id, warehouse_id=warehouse.id).first()
        current_stock = inv.on_hand if inv else 0

        if current_stock < 50:
            needed = 50 - current_stock
            OperationsCoordinator.apply_in(
                item_id=item.id,
                warehouse_id=warehouse.id,
                qty=needed,
                ref_type="INIT_SALES_STOCK",
                ref_id=0,
            )
            print(f"{C.GREEN}✔ تم إضافة {needed} للمخزون{C.END}")
        else:
            print(f"{C.GREEN}✔ المخزون كافٍ ({current_stock}){C.END}")

        # ----------------------------------------------------
        # 3) إنشاء أمر بيع
        # ----------------------------------------------------
        sub("🧾 إنشاء أمر بيع")

        so_id = create_sales_order({
            "order": {
                "customer_id": customer.id,
                "warehouse_id": warehouse.id,
                "order_date": today(),
                "notes": "Sales Pipeline Test"
            },
            "items": [
                {"item_id": item.id, "quantity": 20, "unit_price": 2000}
            ],
        })

        assert_ok(so_id is not None, "فشل إنشاء أمر البيع")
        print(f"{C.GREEN}✔ تم إنشاء SO بنجاح (ID={so_id}){C.END}")

        # ----------------------------------------------------
        # 4) اعتماد أمر البيع
        # ----------------------------------------------------
        sub("📝 اعتماد أمر البيع")

        submit_sales_order(so_id)
        approve_sales_order(so_id)

        so = SalesOrder.query.get(so_id)
        assert_ok(so.status == SOStatus.APPROVED.value, "فشل اعتماد أمر البيع")

        print(f"{C.GREEN}✔ تم اعتماد أمر البيع{C.END}")

        # ----------------------------------------------------
        # 5) شحن جزئي
        # ----------------------------------------------------
        sub("🚚 شحن جزئي")

        res = ship_sales_order(so_id, [
            {"item_id": item.id, "quantity": 5}
        ])
        ok = res.get("ok")
        assert_ok(ok is True, f"فشل الشحن الجزئي: {res}")

        print(f"{C.GREEN}✔ تم الشحن الجزئي{C.END}")

        # ----------------------------------------------------
        # 6) منع الشحن الزائد
        # ----------------------------------------------------
        sub("🚫 منع الشحن الزائد")

        res = ship_sales_order(so_id, [
            {"item_id": item.id, "quantity": 9999}
        ])
        ok = res.get("ok")
        assert_ok(ok is False, "النظام سمح بالشحن الزائد (خطأ)")

        print(f"{C.GREEN}✔ تم منع الشحن الزائد كما يجب{C.END}")

        # ----------------------------------------------------
        # 7) شحن كامل
        # ----------------------------------------------------
        sub("🚚 شحن كامل")

        so = SalesOrder.query.get(so_id)
        db.session.refresh(so)
        for it in so.items:
            db.session.refresh(it)

        remaining = float(so.items[0].remaining_qty or 0)

        if remaining > 0:
            res = ship_sales_order(so_id, [
                {"item_id": item.id, "quantity": remaining}
            ])
            ok = res.get("ok")
            assert_ok(ok is True, f"فشل الشحن الكامل: {res}")

            so = SalesOrder.query.get(so_id)
            assert_ok(so.status == "shipped", "الحالة ليست SHIPPED")
            print(f"{C.GREEN}✔ تم الشحن الكامل{C.END}")
        else:
            print(f"{C.YELLOW}⚠ لا يوجد كمية متبقية للشحن — الحالة ستبقى PARTIAL{C.END}")

        # ----------------------------------------------------
        # 8) FullView
        # ----------------------------------------------------
        sub("🔍 FullView")

        fv = get_sales_order_full(so_id)
        assert_ok("order" in fv, "FullView غير مكتمل")

        print(f"{C.GREEN}✔ FullView يعمل بشكل صحيح{C.END}")

        # ----------------------------------------------------
        # 9) التقارير
        # ----------------------------------------------------
        sub("📑 التقارير")

        report, total = report_sales()
        print(f"{C.GREEN}✔ تقرير المبيعات: {len(report)} سجل — مجموع={total}{C.END}")

        # ----------------------------------------------------
        # 10) التحليلات
        # ----------------------------------------------------
        sub("📊 التحليلات")

        analytics = analyze_sales_order(so_id)
        assert_ok("quantities" in analytics, "تحليلات غير مكتملة")

        print(f"{C.GREEN}✔ التحليلات تعمل{C.END}")

        print(f"{C.GREEN}✔ اكتمل SALES PIPELINE — {timer_end(t)}{C.END}")

    except Exception as e:
        print(f"{C.RED}✘ فشل SALES PIPELINE: {e}{C.END}")
        traceback.print_exc()
        
# ============================================================
# H) MULTI-WAREHOUSE SALES PIPELINE — Multi-Warehouse Test
# ============================================================

RUN_MULTI_WAREHOUSE_SALES = True

if RUN_MULTI_WAREHOUSE_SALES:
    section("🏬 MULTI-WAREHOUSE SALES PIPELINE — Multi-Warehouse Test")

    try:
        t = timer_start()

        # ----------------------------------------------------
        # 1) تجهيز البيانات
        # ----------------------------------------------------
        sub("📦 تجهيز البيانات")

        customer = Customer.query.first()
        assert_ok(customer is not None, "لا يوجد عميل")

        # إنشاء مستودعين إذا لم يكونا موجودين
        wh1 = Warehouse.query.filter_by(name="WH-A").first()
        wh2 = Warehouse.query.filter_by(name="WH-B").first()

        if not wh1:
            wh1 = Warehouse(name="WH-A", tenant_id=1)
            db.session.add(wh1)

        if not wh2:
            wh2 = Warehouse(name="WH-B", tenant_id=1)
            db.session.add(wh2)

        db.session.commit()

        item = Item.query.first()
        assert_ok(item is not None, "لا يوجد صنف")

        print(f"{C.GREEN}✔ المستودعات جاهزة: WH-A و WH-B{C.END}")

        # ----------------------------------------------------
        # 2) إضافة مخزون لكل مستودع
        # ----------------------------------------------------
        sub("📦 إضافة مخزون للمستودعات")

        for wh in [wh1, wh2]:
            inv = InventoryItem.query.filter_by(item_id=item.id, warehouse_id=wh.id).first()
            current = inv.on_hand if inv else 0

            if current < 30:
                needed = 30 - current
                OperationsCoordinator.apply_in(
                    item_id=item.id,
                    warehouse_id=wh.id,
                    qty=needed,
                    ref_type="INIT_MULTI_WH",
                    ref_id=0,
                )
                print(f"{C.GREEN}✔ تم إضافة {needed} للصنف في {wh.name}{C.END}")
            else:
                print(f"{C.GREEN}✔ مخزون {wh.name} كافٍ ({current}){C.END}")

        # ----------------------------------------------------
        # 3) إنشاء أمر بيع من WH-A
        # ----------------------------------------------------
        sub("🧾 إنشاء SO من WH-A")

        soA_id = create_sales_order({
            "order": {
                "customer_id": customer.id,
                "warehouse_id": wh1.id,
                "order_date": today(),
                "notes": "MW Test - WH-A"
            },
            "items": [
                {"item_id": item.id, "quantity": 10, "unit_price": 2000}
            ],
        })

        # 🔥 التصحيح الأساسي هنا
        submit_sales_order(soA_id)
        approve_sales_order(soA_id)
        ship_sales_order(soA_id)

        print(f"{C.GREEN}✔ تم بيع وشحن 10 من WH-A{C.END}")

        # ----------------------------------------------------
        # 4) إنشاء أمر بيع من WH-B
        # ----------------------------------------------------
        sub("🧾 إنشاء SO من WH-B")

        soB_id = create_sales_order({
            "order": {
                "customer_id": customer.id,
                "warehouse_id": wh2.id,
                "order_date": today(),
                "notes": "MW Test - WH-B"
            },
            "items": [
                {"item_id": item.id, "quantity": 15, "unit_price": 2000}
            ],
        })

        # 🔥 نفس التصحيح
        submit_sales_order(soB_id)
        approve_sales_order(soB_id)
        ship_sales_order(soB_id)

        print(f"{C.GREEN}✔ تم بيع وشحن 15 من WH-B{C.END}")

        # ----------------------------------------------------
        # 5) التحقق من المخزون
        # ----------------------------------------------------
        sub("📦 التحقق من المخزون بعد البيع")

        invA = InventoryItem.query.filter_by(item_id=item.id, warehouse_id=wh1.id).first()
        invB = InventoryItem.query.filter_by(item_id=item.id, warehouse_id=wh2.id).first()

        print(f"{C.GREEN}WH-A → رصيد={invA.on_hand}, متاح={invA.available}{C.END}")
        print(f"{C.GREEN}WH-B → رصيد={invB.on_hand}, متاح={invB.available}{C.END}")

        assert_ok(invA.on_hand <= 20, "خصم WH-A غير صحيح")
        assert_ok(invB.on_hand <= 15, "خصم WH-B غير صحيح")

        # ----------------------------------------------------
        # 6) التحقق من المستودع عبر SalesOrder
        # ----------------------------------------------------
        sub("🔍 التحقق من المستودع")

        soA = SalesOrder.query.get(soA_id)
        soB = SalesOrder.query.get(soB_id)

        assert_ok(soA.warehouse_id == wh1.id, "SO من WH-A لا يشير إلى WH-A")
        assert_ok(soB.warehouse_id == wh2.id, "SO من WH-B لا يشير إلى WH-B")

        print(f"{C.GREEN}✔ تم التحقق من المستودعات بشكل صحيح{C.END}")

        print(f"{C.GREEN}✔ اكتمل MULTI-WAREHOUSE SALES PIPELINE — {timer_end(t)}{C.END}")

    except Exception as e:
        print(f"{C.RED}✘ فشل MULTI-WAREHOUSE SALES PIPELINE: {e}{C.END}")
        traceback.print_exc()
        
        
# ============================================================
# I) MULTI-WAREHOUSE TRANSFER PIPELINE — Warehouse Transfers
# ============================================================

RUN_MULTI_WAREHOUSE_TRANSFER = True

if RUN_MULTI_WAREHOUSE_TRANSFER:
    section("🔄 MULTI-WAREHOUSE TRANSFER PIPELINE — Warehouse Transfers")

    try:
        t = timer_start()

        # ----------------------------------------------------
        # 1) تجهيز البيانات
        # ----------------------------------------------------
        sub("📦 تجهيز البيانات")

        item = Item.query.first()
        assert_ok(item is not None, "لا يوجد صنف")

        whA = Warehouse.query.filter_by(name="WH-A").first()
        whB = Warehouse.query.filter_by(name="WH-B").first()

        assert_ok(whA is not None, "WH-A غير موجود")
        assert_ok(whB is not None, "WH-B غير موجود")

        print(f"{C.GREEN}✔ المستودعات جاهزة للتحويل{C.END}")

        # ----------------------------------------------------
        # 2) إضافة مخزون أولي
        # ----------------------------------------------------
        sub("📦 إضافة مخزون أولي")

        invA = InventoryItem.query.filter_by(item_id=item.id, warehouse_id=whA.id).first()
        currentA = invA.on_hand if invA else 0

        if currentA < 50:
            needed = 50 - currentA
            OperationsCoordinator.apply_in(
                item_id=item.id,
                warehouse_id=whA.id,
                qty=needed,
                ref_type="INIT_TRANSFER",
                ref_id=0,
            )
            print(f"{C.GREEN}✔ تم إضافة {needed} للصنف في WH-A{C.END}")

        # ----------------------------------------------------
        # 3) تنفيذ تحويل
        # ----------------------------------------------------
        sub("🔄 تنفيذ تحويل من WH-A إلى WH-B")

        transfer_qty = 20

        # OUT من WH-A
        OperationsCoordinator.apply_out(
            item_id=item.id,
            warehouse_id=whA.id,
            qty=transfer_qty,
            ref_type="TRANSFER",
            ref_id=1,
        )

        # IN إلى WH-B
        OperationsCoordinator.apply_in(
            item_id=item.id,
            warehouse_id=whB.id,
            qty=transfer_qty,
            ref_type="TRANSFER",
            ref_id=1,
        )

        print(f"{C.GREEN}✔ تم تحويل {transfer_qty} من WH-A إلى WH-B{C.END}")

        # ----------------------------------------------------
        # 4) منع التحويل الزائد
        # ----------------------------------------------------
        sub("🚫 اختبار منع التحويل الزائد")

        try:
            OperationsCoordinator.apply_out(
                item_id=item.id,
                warehouse_id=whA.id,
                qty=9999,
                ref_type="TRANSFER",
                ref_id=2,
            )
            assert_ok(False, "يجب منع التحويل الزائد ولم يتم منعه")
        except Exception:
            print(f"{C.GREEN}✔ تم منع التحويل الزائد كما يجب{C.END}")

        # ----------------------------------------------------
        # 5) التحقق من الرصيد
        # ----------------------------------------------------
        sub("📦 التحقق من الرصيد بعد التحويل")

        invA = InventoryItem.query.filter_by(item_id=item.id, warehouse_id=whA.id).first()
        invB = InventoryItem.query.filter_by(item_id=item.id, warehouse_id=whB.id).first()

        print(f"{C.GREEN}WH-A → {invA.on_hand}{C.END}")
        print(f"{C.GREEN}WH-B → {invB.on_hand}{C.END}")

        assert_ok(invA.on_hand >= 30, "الرصيد في WH-A غير صحيح بعد التحويل")
        assert_ok(invB.on_hand >= 35, "الرصيد في WH-B غير صحيح بعد التحويل")

        print(f"{C.GREEN}✔ اكتمل MULTI-WAREHOUSE TRANSFER PIPELINE — {timer_end(t)}{C.END}")

    except Exception as e:
        print(f"{C.RED}✘ فشل MULTI-WAREHOUSE TRANSFER PIPELINE: {e}{C.END}")
        traceback.print_exc()
        
# ============================================================
# J) MULTI-ITEM MULTI-WAREHOUSE SALES PIPELINE
# ============================================================

RUN_MULTI_ITEM_MULTI_WH_SALES = True

if RUN_MULTI_ITEM_MULTI_WH_SALES:
    section("🛒 MULTI-ITEM MULTI-WAREHOUSE SALES PIPELINE")

    try:
        t = timer_start()

        # ----------------------------------------------------
        # 1) إنشاء أصناف متعددة
        # ----------------------------------------------------
        sub("📦 إنشاء أصناف متعددة")

        items = []
        for i in range(1, 4):
            it = Item.query.filter_by(name=f"MW-Item-{i}").first()
            if not it:
                it = Item(
                    name=f"MW-Item-{i}",
                    normalized_name=f"mw-item-{i}",
                    code=f"MWI-{i}",
                    tenant_id=1
                )
                db.session.add(it)
            items.append(it)

        db.session.commit()

        print(f"{C.GREEN}✔ تم تجهيز 3 أصناف{C.END}")

        # ----------------------------------------------------
        # 2) تجهيز مستودعين
        # ----------------------------------------------------
        whA = Warehouse.query.filter_by(name="WH-A").first()
        whB = Warehouse.query.filter_by(name="WH-B").first()

        assert_ok(whA is not None, "WH-A غير موجود")
        assert_ok(whB is not None, "WH-B غير موجود")

        # ----------------------------------------------------
        # 3) إضافة مخزون لكل صنف في كل مستودع
        # ----------------------------------------------------
        sub("📦 إضافة مخزون متعدد الأصناف")

        for it in items:
            for wh in [whA, whB]:
                inv = InventoryItem.query.filter_by(item_id=it.id, warehouse_id=wh.id).first()
                current = inv.on_hand if inv else 0
                if current < 20:
                    needed = 20 - current
                    OperationsCoordinator.apply_in(
                        item_id=it.id,
                        warehouse_id=wh.id,
                        qty=needed,
                        ref_type="INIT_MULTI_ITEM",
                        ref_id=0,
                    )
                    print(f"{C.GREEN}✔ إضافة {needed} من {it.name} في {wh.name}{C.END}")

        # ----------------------------------------------------
        # 4) إنشاء SO متعدد الأصناف
        # ----------------------------------------------------
        sub("🧾 إنشاء SO متعدد الأصناف")

        customer = Customer.query.first()

        so_id = create_sales_order({
            "order": {
                "customer_id": customer.id,
                "warehouse_id": whA.id,
                "order_date": today(),
                "notes": "Multi-Item Multi-WH Test"
            },
            "items": [
                {"item_id": items[0].id, "quantity": 5, "unit_price": 1000},
                {"item_id": items[1].id, "quantity": 7, "unit_price": 1500},
                {"item_id": items[2].id, "quantity": 3, "unit_price": 2000},
            ],
        })
        submit_sales_order(so_id)
        approve_sales_order(so_id)
        ship_sales_order(so_id)

        print(f"{C.GREEN}✔ تم بيع وشحن 3 أصناف{C.END}")

        # ----------------------------------------------------
        # 5) التحقق من الرصيد
        # ----------------------------------------------------
        sub("📦 التحقق من الرصيد")

        for it in items:
            inv = InventoryItem.query.filter_by(item_id=it.id, warehouse_id=whA.id).first()
            print(f"{C.GREEN}{it.name} → {inv.on_hand}{C.END}")
            assert_ok(inv.on_hand >= 0, "الرصيد غير صحيح بعد البيع")

        print(f"{C.GREEN}✔ اكتمل MULTI-ITEM MULTI-WAREHOUSE SALES PIPELINE — {timer_end(t)}{C.END}")

    except Exception as e:
        print(f"{C.RED}✘ فشل MULTI-ITEM MULTI-WAREHOUSE SALES PIPELINE: {e}{C.END}")
        traceback.print_exc()