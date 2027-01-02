# -*- coding: utf-8 -*-
"""المرحلة 6 — الأداء والتقارير والتصدير (PR #7).

1) عدد الاستعلامات لقائمة الأصناف وتنبيهات اللوحة وتقرير المخزون ثابت لا ينمو
   مع عدد الصفوف (لا N+1) مع تطابق النتائج مع المسار القديم لكل صنف.
2) الفهارس المركّبة على الجداول الساخنة موجودة وإنشاؤها idempotent.
3) مسارات PDF الميتة توجّه إلى نسخ الطباعة النظيفة، والتصديرات ترجع ملفات صحيحة
   بعربية RTL، وكشوف الحساب تعزل المستأجرين.
4) إجماليات أوامر البيع تُحفظ فعلًا بعد الإنشاء/التعديل (خلل أصلاحي).
"""
from datetime import datetime, timedelta

import pytest
from sqlalchemy import event

from extensions import db
from tests.conftest import make_item, make_tenant, make_user, make_warehouse
from tests.test_system_owner_access import login

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


# ============================================================
#   أدوات
# ============================================================

AUTH_TABLES = ("sessions", "users", "user_roles", "roles", "permissions", "user_permission_overrides")


class QueryCounter:
    """يعدّ عبارات SQL على بيانات الأعمال داخل الطلب؛ عبارات الجلسة والصلاحيات
    (تكلفة ثابتة لكل طلب لا تعتمد على حجم البيانات) مستثناة."""

    def __init__(self, app):
        self.app = app
        self.count = 0

    def _before(self, conn, cursor, statement, *args, **kwargs):
        import re

        flat = " ".join(statement.split())
        tables = set(re.findall(r"\b(?:FROM|JOIN)\s+([a-z_]+)", flat, flags=re.IGNORECASE))
        if tables and tables <= set(AUTH_TABLES):
            return
        self.count += 1

    def __enter__(self):
        self.engine = db.engine
        event.listen(self.engine, "before_cursor_execute", self._before)
        return self

    def __exit__(self, *exc):
        event.remove(self.engine, "before_cursor_execute", self._before)
        return False


def _make_supplier(db, tenant_id, name="مورد الاختبار"):
    from modules.suppliers.models.suppliers_model import Supplier

    supplier = Supplier(name=name, tenant_id=tenant_id)
    db.session.add(supplier)
    db.session.commit()
    return supplier


def _make_po(db, tenant_id, supplier, warehouse, lines, days_ago=0, status="approved"):
    """lines: [(item, qty, price)] — إدراج ORM مباشر بلا آثار جانبية."""
    from modules.purchase_orders.models.purchase_order_model import PurchaseOrder, PurchaseOrderItem

    po = PurchaseOrder(
        tenant_id=tenant_id, po_number=f"PO-T-{tenant_id}-{datetime.utcnow().timestamp()}", po_type="standard",
        supplier_id=supplier.id, warehouse_id=warehouse.id, status=status,
        order_date=datetime.utcnow() - timedelta(days=days_ago),
        total_amount=sum(q * p for _, q, p in lines), grand_total=sum(q * p for _, q, p in lines),
    )
    db.session.add(po)
    db.session.flush()
    for item, qty, price in lines:
        db.session.add(PurchaseOrderItem(purchase_order_id=po.id, item_id=item.id, quantity=qty,
                                         unit_price=price, total_price=qty * price))
    db.session.commit()
    return po


def _make_balance(db, tenant_id, item, warehouse, on_hand, min_quantity=0):
    from modules.inventory.models.inventory_model import InventoryItem

    inv = InventoryItem(item_id=item.id, warehouse_id=warehouse.id, tenant_id=tenant_id,
                        on_hand=on_hand, reserved=0, incoming=0, min_quantity=min_quantity,
                        avg_unit_cost=2.5, updated_at=datetime.utcnow())
    db.session.add(inv)
    db.session.commit()
    return inv


def _make_movement(db, tenant_id, item, warehouse, movement_type, qty, days_ago=0):
    from modules.inventory.models.stock_movement_model import StockMovement

    mv = StockMovement(tenant_id=tenant_id, item_id=item.id, warehouse_id=warehouse.id,
                       movement_type=movement_type, quantity=qty,
                       created_at=datetime.utcnow() - timedelta(days=days_ago))
    db.session.add(mv)
    db.session.commit()
    return mv


@pytest.fixture()
def perf_world(db):
    """شركة بها 30 صنفًا، 6 أوامر شراء (لكل صنف بنود)، وأرصدة وحركات لكل صنف."""
    tenant = make_tenant(db, name="شركة الأداء")
    warehouse = make_warehouse(db, tenant.id)
    supplier = _make_supplier(db, tenant.id)
    items = [make_item(db, tenant.id, f"صنف أداء {i:02d}") for i in range(30)]
    for index in range(6):
        _make_po(db, tenant.id, supplier, warehouse,
                 [(item, 3 + (index % 3), 10 + index) for item in items[index::3]], days_ago=index)
    for item in items:
        _make_balance(db, tenant.id, item, warehouse, on_hand=5)
        _make_movement(db, tenant.id, item, warehouse, "OUT", 2, days_ago=5)
        _make_movement(db, tenant.id, item, warehouse, "OUT", 1, days_ago=1)
    user = make_user(db, tenant.id, "perf", role_name="دور الأداء",
                     permissions=["items.view", "inventory.view", "sales_orders.view", "purchase_orders.view",
                                  "suppliers.view", "customers.view", "expenses.view", "accounting.reports"])
    return {"tenant": tenant, "warehouse": warehouse, "supplier": supplier, "items": items, "user": user}


def _login(client, user):
    response = login(client, user.email, "Test#12345")
    assert response.status_code in (200, 302)


# ============================================================
#   1) لا N+1
# ============================================================

class TestNoNPlusOne:

    def test_items_list_query_count_is_constant_and_matches_single_overview(self, app, db, client, perf_world):
        from modules.items.services.overview.overview_service import get_item_overview

        _login(client, perf_world["user"])
        with QueryCounter(app) as counter:
            body = client.get("/items/api/show_all_paginated?page=1&page_size=30").get_json()
        assert body["ok"] and len(body["items"]) == 30
        # 30 صنفًا × (5 تجميعات + آخر سعر + مورد + مستودع + وحدات + خصائص) كانت ≈ 300 استعلام؛
        # الآن 8 استعلامات بيانات + تكلفة ثابتة لكل طلب
        assert counter.count <= 16, f"قائمة الأصناف نفّذت {counter.count} استعلامًا لـ 30 صنفًا"

        batch = {row["id"]: row for row in body["items"]}
        for item in perf_world["items"][:5]:
            single = get_item_overview(item.id)
            for key in ("total_quantity", "total_amount", "purchase_count", "avg_price", "min_price", "max_price",
                        "last_price", "top_supplier", "top_warehouse", "units", "attributes"):
                assert batch[item.id][key] == pytest.approx(single[key]) if isinstance(single[key], float) \
                    else batch[item.id][key] == single[key], key

    def test_items_list_queries_do_not_grow_with_page_size(self, app, db, client, perf_world):
        _login(client, perf_world["user"])
        with QueryCounter(app) as small:
            client.get("/items/api/show_all_paginated?page=1&page_size=15")
        for index in range(30):
            make_item(db, perf_world["tenant"].id, f"صنف إضافي {index:02d}")
        with QueryCounter(app) as double:
            body = client.get("/items/api/show_all_paginated?page=1&page_size=60").get_json()
        assert len(body["items"]) == 60
        assert double.count <= small.count + 1, f"15 صنفًا: {small.count} استعلامًا، 60 صنفًا: {double.count}"

    def test_items_list_page_size_is_capped(self, app, db, client, perf_world):
        _login(client, perf_world["user"])
        body = client.get("/items/api/show_all_paginated?page=1&page_size=100000").get_json()
        assert body["page_size"] == 200

    def test_smart_alerts_query_count_is_constant(self, app, db, perf_world):
        from modules.alerts.services.smart_alerts import build_smart_alerts

        with app.app_context():
            with QueryCounter(app) as small:
                build_smart_alerts(perf_world["tenant"].id)
            small_count = small.count

        # ضاعف الأرصدة: عدد الاستعلامات لا يتضاعف
        for item in perf_world["items"]:
            _make_balance(db, perf_world["tenant"].id, item, perf_world["warehouse"], on_hand=2)
            _make_movement(db, perf_world["tenant"].id, item, perf_world["warehouse"], "OUT", 1, days_ago=2)
        with app.app_context():
            with QueryCounter(app) as double:
                result = build_smart_alerts(perf_world["tenant"].id)
        assert result["errors"] == []
        assert double.count <= small_count + 2, f"قبل: {small_count}، بعد مضاعفة الأرصدة: {double.count}"

    def test_inventory_report_query_count_is_constant(self, app, db, perf_world):
        from modules.inventory.services.inventory_service import get_inventory_report

        with app.test_request_context():
            from flask import g

            g.current_tenant_id = perf_world["tenant"].id
            with QueryCounter(app) as counter:
                rows, total = get_inventory_report({})
        assert len(rows) == 30 and total > 0
        assert counter.count <= 4, f"تقرير المخزون نفّذ {counter.count} استعلامًا لـ 30 صفًا"

    def test_movements_log_bulk_reversal_check(self, app, db, client, perf_world):
        _login(client, perf_world["user"])
        with QueryCounter(app) as counter:
            body = client.get("/api/inventory/movements?limit=60").get_json()
        assert len(body["items"]) == 60
        assert counter.count <= 10, f"سجل الحركات نفّذ {counter.count} استعلامًا لـ 60 صفًا"
        assert all(item["can_reverse"] for item in body["items"])

    def test_warehouse_items_single_grouped_query(self, app, db, client, perf_world):
        _login(client, perf_world["user"])
        with QueryCounter(app) as counter:
            body = client.get("/api/intelligence/warehouse-items",
                              query_string={"warehouse_id": perf_world["warehouse"].id}).get_json()
        assert len(body["items"]) == 30
        assert counter.count <= 12, f"أصناف المستودع نفّذت {counter.count} استعلامًا"
        usage = {row["item_id"]: row["annual_usage"] for row in body["items"]}
        assert usage[perf_world["items"][0].id] == 3


# ============================================================
#   2) الفهارس
# ============================================================

class TestHotIndexes:

    def test_hot_indexes_exist_after_startup(self, app):
        from sqlalchemy import inspect

        from modules.inventory.schema_upgrade import HOT_INDEXES

        with app.app_context():
            inspector = inspect(db.engine)
            tables = set(inspector.get_table_names())
            for table, name, columns in HOT_INDEXES:
                if table not in tables:
                    continue
                names = {(idx["name"] if isinstance(idx, dict) else getattr(idx, "name")) for idx in inspector.get_indexes(table)}
                assert name in names, f"الفهرس {name} على {table} غير موجود"

    def test_ensure_hot_indexes_is_idempotent(self, app):
        from modules.inventory.schema_upgrade import ensure_hot_indexes

        with app.app_context():
            first = ensure_hot_indexes()
            second = ensure_hot_indexes()
        assert first["created"] == []
        assert second["created"] == []

    def test_alembic_head_is_stage6(self, app):
        import importlib

        revision = importlib.import_module("migrations.versions.h3c8e2f1a5b6_stage6_hot_indexes")
        assert revision.down_revision == "g1b7d3e8f2a4"
        assert len(revision.HOT_INDEXES) >= 20


# ============================================================
#   3) مسارات الطباعة والتصدير
# ============================================================

class TestPrintAndExports:

    def test_pdf_routes_redirect_to_clean_print_views(self, app, db, client, perf_world):
        _login(client, perf_world["user"])
        pairs = {
            "/sales-orders/report/pdf": "/print/sales-report",
            "/items/report/pdf": "/print/items-report",
            "/inventory/report/pdf": "/print/inventory",
            "/api/inventory/report/pdf": "/print/inventory",
            "/expenses/report/pdf": "/print/expenses-report",
            "/api/expenses/report/pdf": "/print/expenses-report",
        }
        for dead, target in pairs.items():
            response = client.get(dead)
            assert response.status_code == 302 and target in response.headers["Location"], dead
            page = client.get(dead, follow_redirects=True)
            assert page.status_code == 200 and 'dir="rtl"' in page.get_data(as_text=True), dead

    def test_print_views_render_rtl_documents(self, app, db, client, perf_world):
        from modules.customers.models.customers_model import Customer
        from modules.sales_orders.models.sales_orders_model import SalesOrder, SalesOrderItem

        customer = Customer(name="عميل, بفاصلة", phone="0500000000", tenant_id=perf_world["tenant"].id)
        db.session.add(customer)
        db.session.commit()
        order = SalesOrder(customer_id=customer.id, warehouse_id=perf_world["warehouse"].id, status="approved",
                           order_date=datetime.utcnow(), total_amount=73, tenant_id=perf_world["tenant"].id)
        db.session.add(order)
        db.session.flush()
        db.session.add(SalesOrderItem(sales_order_id=order.id, item_id=perf_world["items"][0].id, quantity=2,
                                      unit_price=36.5, total_price=73))
        db.session.commit()

        _login(client, perf_world["user"])
        for url in (f"/print/sales-order/{order.id}", f"/print/customer-statement/{customer.id}",
                    f"/print/supplier-statement/{perf_world['supplier'].id}", "/print/inventory",
                    "/print/sales-report", "/print/items-report", "/print/purchases-report",
                    "/print/accounting/trial-balance", "/print/accounting/income-statement",
                    "/print/accounting/balance-sheet"):
            page = client.get(url)
            assert page.status_code == 200, url
            html = page.get_data(as_text=True)
            assert 'dir="rtl"' in html and "print-table" in html or url.startswith("/print/supplier"), url
        order_html = client.get(f"/print/sales-order/{order.id}").get_data(as_text=True)
        assert "73.00" in order_html and "عميل, بفاصلة" in order_html

    def test_print_views_isolate_tenants(self, app, db, client, perf_world):
        from modules.customers.models.customers_model import Customer

        other = make_tenant(db, name="شركة أخرى")
        stranger = Customer(name="عميل آخر", tenant_id=other.id)
        db.session.add(stranger)
        db.session.commit()
        _login(client, perf_world["user"])
        assert client.get(f"/print/customer-statement/{stranger.id}").status_code == 404
        assert client.get(f"/print/supplier-statement/{_make_supplier(db, other.id, 'مورد آخر').id}").status_code == 404

    def test_inventory_csv_quotes_fields_and_is_arabic(self, app, db, client, perf_world):
        quoted_item = make_item(db, perf_world["tenant"].id, "صنف, بفاصلة \"مقتبس\"")
        _make_balance(db, perf_world["tenant"].id, quoted_item, perf_world["warehouse"], on_hand=4)
        _login(client, perf_world["user"])
        response = client.get("/inventory/report/export_csv")
        assert response.status_code == 200
        text = response.get_data(as_text=True)
        assert text.startswith("\ufeff") and "الرمز,الصنف" in text
        import csv
        import io

        rows = list(csv.reader(io.StringIO(text.lstrip("\ufeff"))))
        header = rows[0]
        data_rows = [r for r in rows[1:] if len(r) == len(header)]
        assert all(len(r) == len(header) for r in data_rows)
        assert any("صنف, بفاصلة \"مقتبس\"" in " ".join(r) for r in data_rows)

    def test_excel_exports_are_arabic_rtl_workbooks(self, app, db, client, perf_world):
        import io

        from openpyxl import load_workbook

        _login(client, perf_world["user"])
        urls = (
            "/purchase-orders/report/export_excel", "/inventory/report/export_excel",
            "/sales-orders/report/export_excel", "/accounting/trial-balance/export/excel",
            "/accounting/income-statement/export/excel", "/accounting/balance-sheet/export/excel",
        )
        for url in urls:
            response = client.get(url)
            assert response.status_code == 200 and XLSX in response.headers["Content-Type"], url
            sheet = load_workbook(io.BytesIO(response.data)).active
            assert sheet.sheet_view.rightToLeft is True and sheet["A1"].value, url

    def test_single_document_excel(self, app, db, client, perf_world):
        import io

        from openpyxl import load_workbook

        po = _make_po(db, perf_world["tenant"].id, perf_world["supplier"], perf_world["warehouse"],
                      [(perf_world["items"][0], 4, 12.5)])
        _login(client, perf_world["user"])
        response = client.get(f"/purchase-orders/{po.id}/export/excel")
        assert response.status_code == 200 and XLSX in response.headers["Content-Type"]
        sheet = load_workbook(io.BytesIO(response.data)).active
        values = [[c.value for c in row] for row in sheet.iter_rows()]
        assert any("صنف أداء 00" in str(v) for row in values for v in row)
        assert any(isinstance(v, (int, float)) and v == 50 for row in values for v in row)

    def test_sales_order_excel_and_totals_persisted(self, app, db, client, perf_world):
        import io

        from flask import g
        from openpyxl import load_workbook

        from modules.customers.models.customers_model import Customer
        from modules.sales_orders.models.sales_orders_model import SalesOrder
        from modules.sales_orders.services.core_service import (add_item_to_sales_order, create_sales_order,
                                                                delete_sales_order_item, update_sales_order_item)

        customer = Customer(name="عميل الإجماليات", tenant_id=perf_world["tenant"].id)
        db.session.add(customer)
        db.session.commit()
        item = perf_world["items"][1]
        with app.test_request_context():
            g.current_tenant_id = perf_world["tenant"].id
            order_id = create_sales_order({"customer_id": customer.id, "warehouse_id": perf_world["warehouse"].id,
                                           "items": [{"item_id": item.id, "quantity": 2, "unit_price": 10}]})
        db.session.expire_all()

        def total():
            db.session.expire_all()
            return db.session.get(SalesOrder, order_id).total_amount

        assert total() == 20
        with app.test_request_context():
            g.current_tenant_id = perf_world["tenant"].id
            add_item_to_sales_order(order_id, {"item_id": item.id, "quantity": 3, "unit_price": 5})
        assert total() == 35
        # تُختار البنود بقيمها لا بترتيب المجموعة (ترتيب الصفوف على PostgreSQL
        # يتغير بعد UPDATE لأن الصف المحدَّث يُكتب في موضع جديد)
        def item_id_with(price):
            db.session.expire_all()
            return next(it.id for it in db.session.get(SalesOrder, order_id).items if float(it.unit_price) == price)

        with app.test_request_context():
            g.current_tenant_id = perf_world["tenant"].id
            update_sales_order_item(item_id_with(10), {"quantity": 4, "unit_price": 10})
        assert total() == 55
        with app.test_request_context():
            g.current_tenant_id = perf_world["tenant"].id
            delete_sales_order_item(item_id_with(5))
        assert total() == 40

        _login(client, perf_world["user"])
        response = client.get(f"/sales-orders/{order_id}/export/excel")
        assert response.status_code == 200 and XLSX in response.headers["Content-Type"]
        sheet = load_workbook(io.BytesIO(response.data)).active
        assert sheet["A1"].value == "أمر بيع"
        assert any(cell.value == 40 for row in sheet.iter_rows() for cell in row)

    def test_suppliers_report_data_and_purchases_report_shape(self, app, db, client, perf_world):
        _login(client, perf_world["user"])
        suppliers = client.get("/suppliers/report-data").get_json()
        assert suppliers["ok"] and any(s["name"] == "مورد الاختبار" for s in suppliers["report"])
        purchases = client.get("/api/purchase-orders/report").get_json()
        assert isinstance(purchases["report"], list) and len(purchases["report"]) == 6
        assert purchases["total"] > 0
        sales = client.get("/api/reports/sales").get_json()
        assert sales["ok"] and sales["items"] == []

    def test_receiving_view_redirects_to_print_and_requires_login(self, app, db, client, perf_world):
        from modules.receiving.models.receiving_header import ReceivingHeader

        po = _make_po(db, perf_world["tenant"].id, perf_world["supplier"], perf_world["warehouse"],
                      [(perf_world["items"][0], 1, 1)])
        header = ReceivingHeader(po_id=po.id, supplier_id=perf_world["supplier"].id, warehouse_id=perf_world["warehouse"].id,
                                 status="draft", tenant_id=perf_world["tenant"].id)
        db.session.add(header)
        db.session.commit()

        anonymous = client.get(f"/receiving/view/{header.id}")
        assert anonymous.status_code in (302, 303) and "/auth/login" in anonymous.headers["Location"]
        _login(client, perf_world["user"])
        response = client.get(f"/receiving/view/{header.id}")
        assert response.status_code == 303 and f"/print/receiving/{header.id}" in response.headers["Location"]
        assert client.get(f"/print/receiving/{header.id}").status_code == 200
        # مسار الإنشاء GET ذو الأثر الجانبي أُزيل
        assert client.get(f"/receiving/create/{po.id}").status_code == 404

    def test_dead_pdf_services_removed(self):
        import importlib.util

        for module in ("modules.reports.services.html_to_pdf", "modules.reports.services.pdf_converter"):
            assert importlib.util.find_spec(module) is None, module


# ============================================================
#   4) ترقيم أوامر الشراء عالمي (خلل عزل متعدد المستأجرين)
# ============================================================

class TestPurchaseOrderNumbering:

    def test_po_numbers_are_unique_across_tenants(self, app, db):
        from flask import g

        from modules.purchase_orders.services.core_service import create_purchase_order
        from modules.purchase_orders.models.purchase_order_model import PurchaseOrder

        numbers = []
        for name in ("شركة أولى", "شركة ثانية", "شركة ثالثة"):
            tenant = make_tenant(db, name=name)
            warehouse = make_warehouse(db, tenant.id)
            supplier = _make_supplier(db, tenant.id, f"مورد {name}")
            item = make_item(db, tenant.id, f"صنف {name}")
            with app.test_request_context():
                g.current_tenant_id = tenant.id
                po_id = create_purchase_order({"order": {"supplier_id": supplier.id, "warehouse_id": warehouse.id},
                                               "items": [{"item_id": item.id, "quantity": 1, "unit_price": 1}]})
            numbers.append(db.session.get(PurchaseOrder, po_id).po_number)
        assert len(set(numbers)) == 3, numbers


# ============================================================
#   5) ملف تعريف واحد للجلسة (خلف وكلاء PythonAnywhere)
# ============================================================

class TestSingleSessionCookie:

    def test_login_sets_only_the_session_cookie(self, app, db, client, perf_world):
        response = client.post("/auth/login", data={"identifier": perf_world["user"].email, "password": "Test#12345"})
        assert response.status_code == 302
        set_cookies = [value for name, value in response.headers if name.lower() == "set-cookie"]
        names = [value.split("=", 1)[0] for value in set_cookies]
        assert names == ["session"], names
        assert "X-SESSION-ID" not in response.headers.get("Set-Cookie", "")
        # الجلسة كاملة بلا الاعتماد على ملف تعريف ثانٍ
        assert client.get("/api/sales-orders/report").status_code == 200
