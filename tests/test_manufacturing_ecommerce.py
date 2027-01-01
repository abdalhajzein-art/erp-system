from conftest import make_item, make_tenant, make_user, make_warehouse
from modules.inventory.models.inventory_model import InventoryItem
from modules.manufacturing.models.manufacturing_model import Bom, WorkOrder


def test_manufacturing_bom_completes_and_moves_stock(client, db):
    tenant = make_tenant(db, name="Manufacturing tenant")
    product = make_item(db, tenant.id, name="Finished Product")
    component = make_item(db, tenant.id, name="Component")
    warehouse = make_warehouse(db, tenant.id)
    db.session.add(InventoryItem(
        tenant_id=tenant.id,
        item_id=component.id,
        warehouse_id=warehouse.id,
        on_hand=10,
    ))
    db.session.commit()
    user = make_user(db, tenant.id, username="manufacturing-user")
    client.post(
        "/auth/login",
        data={"identifier": user.email, "password": "Test#12345"},
    )

    created_bom = client.post(
        "/manufacturing/boms",
        data={
            "name": "Assembly BOM",
            "product_item_id": str(product.id),
            "quantity": "1",
            "component_item_id": [str(component.id)],
            "component_quantity": ["2"],
        },
    )
    assert created_bom.status_code == 302
    bom = Bom.query.filter_by(tenant_id=tenant.id).one()

    created_order = client.post(
        "/manufacturing/work-orders",
        data={
            "bom_id": str(bom.id),
            "warehouse_id": str(warehouse.id),
            "quantity": "3",
            "notes": "Test batch",
        },
    )
    assert created_order.status_code == 302
    order = WorkOrder.query.filter_by(tenant_id=tenant.id).one()

    completed = client.post(f"/manufacturing/work-orders/{order.id}/complete")
    assert completed.status_code == 302
    db.session.refresh(order)
    assert order.status == "completed"

    component_stock = InventoryItem.query.filter_by(
        tenant_id=tenant.id,
        item_id=component.id,
        warehouse_id=warehouse.id,
    ).one()
    finished_stock = InventoryItem.query.filter_by(
        tenant_id=tenant.id,
        item_id=product.id,
        warehouse_id=warehouse.id,
    ).one()
    assert component_stock.on_hand == 4
    assert finished_stock.on_hand == 3


def test_ecommerce_catalog_and_checkout_move_tenant_stock(client, db):
    tenant = make_tenant(db, name="Store tenant")
    item = make_item(db, tenant.id, name="Store item")
    item.base_price = 125
    warehouse = make_warehouse(db, tenant.id)
    db.session.add(InventoryItem(
        tenant_id=tenant.id,
        item_id=item.id,
        warehouse_id=warehouse.id,
        on_hand=5,
    ))
    db.session.commit()

    catalog = client.get(f"/store/{tenant.id}")
    assert catalog.status_code == 200
    assert "Store item" in catalog.get_data(as_text=True)

    checkout = client.post(
        f"/store/{tenant.id}/checkout",
        json={"items": [{"id": item.id, "qty": 2}], "payment_method": "cash"},
    )
    assert checkout.status_code == 201
    assert checkout.json["total"] == 250

    stock = InventoryItem.query.filter_by(
        tenant_id=tenant.id,
        item_id=item.id,
        warehouse_id=warehouse.id,
    ).one()
    assert stock.on_hand == 3
