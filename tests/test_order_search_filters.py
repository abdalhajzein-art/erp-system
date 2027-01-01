from datetime import datetime

from extensions import db
from tests.conftest import make_tenant, make_warehouse


def test_sales_order_filters_apply_without_search_term(db):
    from modules.customers.models.customers_model import Customer
    from modules.sales_orders.models.sales_order_file import SalesOrderFile
    from modules.sales_orders.models.sales_orders_model import SalesOrder
    from modules.sales_orders.services.search_service import list_sales_orders

    tenant = make_tenant(db, "مبيعات")
    warehouse = make_warehouse(db, tenant.id)
    customer = Customer(name="عميل", tenant_id=tenant.id)
    db.session.add(customer)
    db.session.flush()
    matching = SalesOrder(
        tenant_id=tenant.id,
        customer_id=customer.id,
        warehouse_id=warehouse.id,
        status="draft",
        order_date=datetime(2026, 6, 15),
        total_amount=250,
    )
    excluded = SalesOrder(
        tenant_id=tenant.id,
        customer_id=customer.id,
        warehouse_id=warehouse.id,
        status="cancelled",
        order_date=datetime(2026, 6, 15),
        total_amount=20,
    )
    db.session.add_all([matching, excluded])
    db.session.flush()
    db.session.add(SalesOrderFile(
        tenant_id=tenant.id,
        sales_order_id=matching.id,
        filename="quote.pdf",
        url="/uploads/quote.pdf",
    ))
    db.session.commit()

    result = list_sales_orders({
        "status": "DRAFT",
        "date_from": "2026-06-01",
        "date_to": "2026-06-30",
        "total_min": "200",
        "has_files": "yes",
    })

    assert [row["id"] for row in result["sales_orders"]] == [matching.id]


def test_purchase_order_filters_apply_without_search_term(db):
    from modules.purchase_orders.models.purchase_order_model import (
        PurchaseOrder,
        PurchaseOrderFile,
    )
    from modules.purchase_orders.services.search_service import list_purchase_orders
    from modules.suppliers.models.suppliers_model import Supplier

    tenant = make_tenant(db, "مشتريات")
    warehouse = make_warehouse(db, tenant.id)
    supplier = Supplier(name="مورد", tenant_id=tenant.id)
    db.session.add(supplier)
    db.session.flush()
    matching = PurchaseOrder(
        tenant_id=tenant.id,
        po_number="PO-TEST-1",
        supplier_id=supplier.id,
        warehouse_id=warehouse.id,
        status="draft",
        order_date=datetime(2026, 6, 15),
        total_amount=250,
    )
    excluded = PurchaseOrder(
        tenant_id=tenant.id,
        po_number="PO-TEST-2",
        supplier_id=supplier.id,
        warehouse_id=warehouse.id,
        status="cancelled",
        order_date=datetime(2026, 6, 15),
        total_amount=20,
    )
    db.session.add_all([matching, excluded])
    db.session.flush()
    db.session.add(PurchaseOrderFile(
        purchase_order_id=matching.id,
        filename="invoice.pdf",
    ))
    db.session.commit()

    result = list_purchase_orders({
        "status": "DRAFT",
        "date_from": "2026-06-01",
        "date_to": "2026-06-30",
        "total_min": "200",
        "has_files": "yes",
    })

    assert [row["id"] for row in result["purchase_orders"]] == [matching.id]


def test_customer_file_filter_uses_shared_file_entity(db):
    from modules.customers.models.customers_model import Customer
    from modules.customers.services.customers_service import list_customers
    from modules.files.models.files_model import File

    tenant = make_tenant(db, "عملاء")
    with_file = Customer(name="لديه ملف", tenant_id=tenant.id, status="active")
    without_file = Customer(name="بلا ملف", tenant_id=tenant.id, status="active")
    db.session.add_all([with_file, without_file])
    db.session.flush()
    db.session.add(File(
        entity_type="customer",
        entity_id=with_file.id,
        tenant_id=tenant.id,
        name="contract.pdf",
        path="contract.pdf",
    ))
    db.session.commit()

    result = list_customers({"has_files": "yes"})

    assert [row["id"] for row in result] == [with_file.id]


def test_customer_dynamic_filter_applies_without_search_term(db):
    import json

    from modules.customers.models.customers_model import Customer
    from modules.customers.services.customers_service import list_customers

    tenant = make_tenant(db, "فلاتر ديناميكية")
    matching = Customer(
        name="متجر",
        tenant_id=tenant.id,
        dynamic_fields=json.dumps({"industry": "retail"}),
    )
    excluded = Customer(
        name="شركة",
        tenant_id=tenant.id,
        dynamic_fields=json.dumps({"industry": "services"}),
    )
    db.session.add_all([matching, excluded])
    db.session.commit()

    result = list_customers({"dynamic": {"industry": "retail"}})

    assert [row["id"] for row in result] == [matching.id]


def test_supplier_fixed_and_dynamic_filters_cover_end_of_date(db, app):
    from flask import session

    from modules.suppliers.models.suppliers_model import Supplier
    from modules.suppliers.services.suppliers_service import list_suppliers

    tenant = make_tenant(db, "فلاتر الموردين")
    tenant.sector = "logistics"
    matching = Supplier(
        name="مورد مطابق",
        tenant_id=tenant.id,
        status="active",
        grade="a",
        created_at=datetime(2026, 6, 30, 23, 59, 59),
        dynamic_fields={"currency": "USD"},
    )
    excluded = Supplier(
        name="مورد مستبعد",
        tenant_id=tenant.id,
        status="inactive",
        grade="c",
        created_at=datetime(2026, 7, 1),
        dynamic_fields={"currency": "SYP"},
    )
    db.session.add_all([matching, excluded])
    db.session.commit()

    with app.test_request_context():
        session["current_tenant_id"] = tenant.id
        result = list_suppliers({
            "status": "active",
            "grade": "a",
            "date_from": "2026-06-01",
            "date_to": "2026-06-30",
            "dyn_currency": "USD",
        })

    assert [row["id"] for row in result] == [matching.id]
