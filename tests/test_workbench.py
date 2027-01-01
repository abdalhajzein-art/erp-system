from tests.conftest import make_tenant, make_user, make_warehouse

from extensions import db


def _sales_order(db, tenant, warehouse, customer, created_by_id=None):
    from modules.sales_orders.models.sales_orders_model import SalesOrder
    from modules.sales_orders.models.sales_order_approval_model import SalesOrderApproval

    order = SalesOrder(
        tenant_id=tenant.id,
        customer_id=customer.id,
        warehouse_id=warehouse.id,
        created_by_id=created_by_id,
        status="pending_approval",
        approval_status="pending",
        total_amount=125.0,
    )
    db.session.add(order)
    db.session.flush()
    db.session.add_all([
        SalesOrderApproval(
            tenant_id=tenant.id,
            sales_order_id=order.id,
            step_number=1,
            role_required="Sales Approver",
            status="pending",
        ),
        SalesOrderApproval(
            tenant_id=tenant.id,
            sales_order_id=order.id,
            step_number=2,
            role_required="Finance",
            status="pending",
        ),
    ])
    db.session.flush()
    return order


def _login(client, user):
    return client.post(
        "/auth/login",
        data={"identifier": user.email, "password": "Test#12345"},
    )


def test_workbench_lists_only_current_tenant_and_current_sales_step(app, db, client):
    from modules.customers.models.customers_model import Customer

    tenant_a = make_tenant(db, name="Tenant A")
    tenant_b = make_tenant(db, name="Tenant B")
    warehouse_a = make_warehouse(db, tenant_a.id)
    warehouse_b = make_warehouse(db, tenant_b.id)
    customer_a = Customer(name="Visible Customer", tenant_id=tenant_a.id)
    customer_b = Customer(name="Cross Tenant Secret", tenant_id=tenant_b.id)
    db.session.add_all([customer_a, customer_b])
    db.session.flush()
    user = make_user(
        db,
        tenant_a.id,
        username="work_approver",
        role_name="Sales Approver",
        permissions=("dashboard.view", "sales_orders.view", "sales_orders.approve"),
    )
    _sales_order(db, tenant_a, warehouse_a, customer_a, user.id)
    _sales_order(db, tenant_b, warehouse_b, customer_b)
    _sales_order(db, tenant_a, warehouse_a, customer_b, user.id)
    db.session.commit()

    _login(client, user)
    response = client.get("/dashboard/work")

    assert response.status_code == 200
    assert b"SO-1" in response.data
    assert b"Visible Customer" in response.data
    assert b"Cross Tenant Secret" not in response.data
    assert b"Finance" not in response.data
    assert "أقدم 200".encode() in response.data


def test_workbench_hides_approvals_without_action_permission(app, db, client):
    from modules.customers.models.customers_model import Customer

    tenant = make_tenant(db)
    warehouse = make_warehouse(db, tenant.id)
    customer = Customer(name="Customer", tenant_id=tenant.id)
    db.session.add(customer)
    db.session.flush()
    user = make_user(
        db,
        tenant.id,
        username="work_viewer",
        role_name="Sales Viewer",
        permissions=("dashboard.view", "sales_orders.view"),
    )
    _sales_order(db, tenant, warehouse, customer, user.id)
    db.session.commit()

    _login(client, user)
    response = client.get("/dashboard/work")

    assert response.status_code == 200
    assert b"SO-1" not in response.data
    assert "لا توجد اعتمادات".encode() in response.data


def test_workbench_does_not_show_a_later_purchase_approval_step(app, db, client):
    from modules.purchase_orders.models.purchase_order_model import PurchaseOrder
    from modules.purchase_orders.models.purchase_order_approval_model import PurchaseOrderApproval
    from modules.suppliers.models.suppliers_model import Supplier

    tenant = make_tenant(db)
    warehouse = make_warehouse(db, tenant.id)
    supplier = Supplier(name="Supplier", tenant_id=tenant.id)
    db.session.add(supplier)
    db.session.flush()
    user = make_user(
        db,
        tenant.id,
        username="warehouse_approver",
        role_name="Warehouse",
        permissions=("dashboard.view", "purchase_orders.view", "purchase_orders.approve"),
    )
    order = PurchaseOrder(
        tenant_id=tenant.id,
        po_number="PO-WORK-1",
        supplier_id=supplier.id,
        warehouse_id=warehouse.id,
        status="pending_approval",
        approval_status="pending",
    )
    db.session.add(order)
    db.session.flush()
    db.session.add_all([
        PurchaseOrderApproval(
            tenant_id=tenant.id,
            purchase_order_id=order.id,
            step_number=1,
            role_required="Finance",
            status="pending",
        ),
        PurchaseOrderApproval(
            tenant_id=tenant.id,
            purchase_order_id=order.id,
            step_number=2,
            role_required="Warehouse",
            status="pending",
        ),
    ])
    db.session.commit()

    _login(client, user)
    response = client.get("/dashboard/work")

    assert response.status_code == 200
    assert b"PO-WORK-1" not in response.data
    assert "لا توجد اعتمادات".encode() in response.data
