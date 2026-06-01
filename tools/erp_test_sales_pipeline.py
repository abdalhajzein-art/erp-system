#!/usr/bin/env python
# -*- coding: utf-8 -*-

import sys, os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from datetime import datetime
import time

from extensions import db
from app import create_app

# Base models
from modules.customers.models.customers_model import Customer
from modules.items.models.items_model import Item
from modules.warehouses.models.warehouses_model import Warehouse

# Sales models
from modules.sales_orders.models.sales_orders_model import SalesOrder

# Sales services
from modules.sales_orders.services.core_service import (
    create_sales_order,
    update_sales_order,
    delete_sales_order,
    add_item_to_sales_order,
    update_sales_order_item,
    delete_sales_order_item,
)

from modules.sales_orders.services.workflow_service import (
    approve_sales_order,
    ship_sales_order,
    cancel_sales_order,
)

from modules.sales_orders.services.fullview_service import (
    get_sales_order_fullview,
    get_item_fullview_sales,
    get_customer_fullview_sales,
    get_warehouse_fullview_sales,
)

from modules.sales_orders.services.report_service import report_sales
from modules.sales_orders.services.analytics_service import analyze_sales_order

# Inventory
from modules.inventory.services.core.operations_coordinator import OperationsCoordinator


# ============================================================
#   HELPERS
# ============================================================

def _print_section(title):
    print("\n" + "-" * 40)
    print(title)
    print("-" * 40)


def _ok(msg):
    print(f"✔ {msg}")


def _fail(msg):
    print(f"✘ {msg}")
    raise AssertionError(msg)


# ============================================================
#   RESET + BASE DATA
# ============================================================

def reset_sales_data():
    _print_section("🧹 تنظيف بيانات المبيعات")

    from modules.sales_orders.models.sales_orders_model import SalesOrderItem
    SalesOrderItem.query.delete()
    SalesOrder.query.delete()
    db.session.commit()

    _ok("تم تنظيف أوامر البيع وسطورها")


def create_base_data():
    _print_section("📦 إنشاء بيانات أساسية")

    customer = Customer.query.first()
    if not customer:
        customer = Customer(name="Sales Test Customer")
        db.session.add(customer)

    warehouse = Warehouse.query.first()
    if not warehouse:
        warehouse = Warehouse(name="Sales Test Warehouse")
        db.session.add(warehouse)

    item = Item.query.first()
    if not item:
        item = Item(name="Sales Test Item")
        db.session.add(item)

    db.session.commit()

    _ok(f"Customer={customer.id}, Warehouse={warehouse.id}, Item={item.id}")
    return customer, warehouse, item


# ============================================================
#   PHASE 1.5 — ADD INITIAL STOCK
# ============================================================

def phase1_5_add_initial_stock(item, warehouse):
    _print_section("📦 PHASE 1.5 — إضافة مخزون ابتدائي للصنف قبل الحجز")

    try:
        OperationsCoordinator.apply_in(
            item_id=item.id,
            warehouse_id=warehouse.id,
            qty=100,  # كمية كافية لكل الاختبارات
            ref_type="INIT_STOCK",
            ref_id=0,
        )
    except Exception as e:
        _fail(f"فشل إضافة المخزون الابتدائي: {e}")

    _ok("تم إضافة مخزون ابتدائي بنجاح")


# ============================================================
#   PHASE 1 — CREATION / EDIT / DELETE
# ============================================================

def phase1_sales_creation(customer, warehouse, item):
    _print_section("🧾 PHASE 1 — إنشاء وتعديل وحذف أمر البيع")

    # Create SO
    so_id = create_sales_order({
        "customer_id": customer.id,
        "warehouse_id": warehouse.id,
        "order_date": datetime.utcnow().strftime("%Y-%m-%d"),
        "status": "DRAFT",
        "notes": "Sales Pipeline Test",
        "items": [
            {"item_id": item.id, "quantity": 10, "unit_price": 1000}
        ],
    })

    so = SalesOrder.query.get(so_id)
    if not so or len(so.items) != 1:
        _fail("فشل إنشاء أمر البيع")

    _ok(f"تم إنشاء أمر البيع (ID={so_id})")

    # Add item
    res = add_item_to_sales_order(so_id, {
        "item_id": item.id,
        "quantity": 5,
        "unit_price": 900,
    })
    if not res.get("ok"):
        _fail("فشل إضافة سطر")

    so = SalesOrder.query.get(so_id)
    if len(so.items) != 2:
        _fail("عدد السطور غير صحيح بعد الإضافة")

    _ok("تمت إضافة سطر جديد")

    # Update item
    first_item = so.items[0]
    res = update_sales_order_item(first_item.id, {
        "quantity": 12,
        "unit_price": 1100,
    })
    if not res.get("ok"):
        _fail("فشل تعديل السطر")

    db.session.refresh(first_item)
    if float(first_item.quantity) != 12:
        _fail("لم يتم تحديث كمية السطر")

    _ok("تم تعديل السطر")

    # Delete item
    second_item = so.items[1]
    res = delete_sales_order_item(second_item.id)
    if not res.get("ok"):
        _fail("فشل حذف السطر")

    so = SalesOrder.query.get(so_id)
    if len(so.items) != 1:
        _fail("عدد السطور غير صحيح بعد الحذف")

    _ok("تم حذف السطر")

    # Update SO
    res = update_sales_order(so_id, {"notes": "Updated Notes"})
    if not res.get("ok"):
        _fail("فشل تعديل رأس الطلب")

    so = SalesOrder.query.get(so_id)
    if so.notes != "Updated Notes":
        _fail("لم يتم تحديث الملاحظات")

    _ok("تم تعديل رأس الطلب")

    return so_id


# ============================================================
#   PHASE 2 — APPROVAL
# ============================================================

def phase2_approval(so_id):
    _print_section("🟦 PHASE 2 — اعتماد أمر البيع")

    res = approve_sales_order(so_id)
    if not res.get("ok"):
        _fail("فشل اعتماد الطلب")

    so = SalesOrder.query.get(so_id)
    if so.status != "APPROVED":
        _fail("الحالة ليست APPROVED")

    _ok("تم اعتماد الطلب")


# ============================================================
#   PHASE 3 — SHIPPING
# ============================================================

def phase3_shipping(so_id):
    _print_section("🚚 PHASE 3 — الشحن الجزئي والكامل ومنع الشحن الزائد")

    so = SalesOrder.query.get(so_id)
    item = so.items[0]

    # Reset
    item.shipped_qty = 0
    so.status = "APPROVED"
    db.session.commit()

    # Partial shipping
    ok = ship_sales_order(so_id, [
        {"item_id": item.item_id, "quantity": 4}
    ])
    if not ok:
        _fail("فشل الشحن الجزئي")

    db.session.refresh(item)
    if float(item.shipped_qty) != 4:
        _fail("الشحن الجزئي لم يُسجّل")

    _ok("تم الشحن الجزئي")

    # Over shipping prevention
    ok = ship_sales_order(so_id, [
        {"item_id": item.item_id, "quantity": 9999}
    ])
    if ok:
        _fail("كان يجب منع الشحن الزائد")

    _ok("تم منع الشحن الزائد")

    # Full shipping
    remaining = float(item.remaining_qty)
    ok = ship_sales_order(so_id, [
        {"item_id": item.item_id, "quantity": remaining}
    ])
    if not ok:
        _fail("فشل الشحن الكامل")

    db.session.refresh(item)
    db.session.refresh(so)

    if float(item.remaining_qty) != 0:
        _fail("يجب أن تكون الكمية المتبقية 0")

    if so.status != "SHIPPED":
        _fail("الحالة ليست SHIPPED بعد الشحن الكامل")

    _ok("تم الشحن الكامل")


# ============================================================
#   PHASE 4 — FULLVIEW
# ============================================================

def phase4_fullview(so_id):
    _print_section("🔍 PHASE 4 — FullView")

    fv = get_sales_order_fullview(so_id)

    if "details" not in fv or "items" not in fv["details"]:
        _fail("FullView غير مكتمل")

    _ok("FullView يعمل بشكل صحيح")


# ============================================================
#   PHASE 5 — REPORTS
# ============================================================

def phase5_reports(customer, warehouse):
    _print_section("📑 PHASE 5 — التقارير")

    report, total = report_sales()
    _ok(f"تقرير عام: {len(report)} سجل — مجموع={total}")

    report_c, _ = report_sales({"customer_id": customer.id})
    _ok(f"تقرير حسب العميل: {len(report_c)} سجل")

    report_w, _ = report_sales({"warehouse_id": warehouse.id})
    _ok(f"تقرير حسب المستودع: {len(report_w)} سجل")


# ============================================================
#   PHASE 6 — ANALYTICS
# ============================================================

def phase6_analytics(so_id):
    _print_section("📊 PHASE 6 — التحليلات")

    analytics = analyze_sales_order(so_id)
    if "quantities" not in analytics:
        _fail("تحليلات غير مكتملة")

    _ok("تحليلات أمر البيع تعمل")


# ============================================================
#   PHASE 7/8/9 — ITEM / CUSTOMER / WAREHOUSE FULLVIEW
# ============================================================

def phase7_8_9_fullviews(item, customer, warehouse):
    _print_section("📈 PHASE 7 — FullView للصنف")
    fv_item = get_item_fullview_sales(item.id)
    if "overview" not in fv_item:
        _fail("FullView للصنف غير مكتمل")
    _ok("FullView للصنف يعمل")

    _print_section("👤 PHASE 8 — FullView للعميل")
    fv_customer = get_customer_fullview_sales(customer.id)
    if "overview" not in fv_customer:
        _fail("FullView للعميل غير مكتمل")
    _ok("FullView للعميل يعمل")

    _print_section("🏬 PHASE 9 — FullView للمستودع")
    fv_wh = get_warehouse_fullview_sales(warehouse.id)
    if "overview" not in fv_wh:
        _fail("FullView للمستودع غير مكتمل")
    _ok("FullView للمستودع يعمل")


# ============================================================
#   MAIN
# ============================================================

def main():
    start = time.time()
    app = create_app()

    with app.app_context():
        print("✔ تم تحميل التطبيق")

        reset_sales_data()
        customer, warehouse, item = create_base_data()

        # المرحلة الجديدة
        phase1_5_add_initial_stock(item, warehouse)

        # باقي المراحل
        so_id = phase1_sales_creation(customer, warehouse, item)
        phase2_approval(so_id)
        phase3_shipping(so_id)
        phase4_fullview(so_id)
        phase5_reports(customer, warehouse)
        phase6_analytics(so_id)
        phase7_8_9_fullviews(item, customer, warehouse)

        elapsed = time.time() - start

        print("\n" + "=" * 60)
        print("🎉 اكتمل SALES CERTIFICATION PIPELINE بنجاح")
        print(f"⏱ الزمن: {elapsed:.2f} ثانية")
        print("=" * 60)


if __name__ == "__main__":
    main()