from datetime import datetime

from app import _repair_company_owner_flags
from conftest import make_item, make_tenant, make_user, make_warehouse
from modules.api_access.models.api_key_model import (
    ApiKey,
    ApiMonthlyUsage,
    ApiRateLimitWindow,
    issue_api_key,
)
from modules.items.models.items_model import Item
from modules.items.services.core.items_service import ItemsService
from modules.shipments.models.shipments_model import ShipmentHeader, ShipmentLine
from modules.system_owner.routes.system_owner_routes import full_cleanup_for_tenant
from modules.tenants.models.tenant_model import Tenant


def test_company_owner_flag_repair_uses_boolean_expressions(db):
    tenant = make_tenant(db)
    owner = make_user(db, tenant.id, username="company-owner")
    owner.is_owner = True
    db.session.commit()

    assert _repair_company_owner_flags() == 1

    db.session.refresh(owner)
    assert owner.is_owner is False


def test_fast_item_creation_returns_inserted_id(db):
    tenant = make_tenant(db)
    service = ItemsService()
    service._get_tenant_id = lambda: tenant.id

    item_id = service.create_fast({"name": "Portable insert item", "code": "PORT-001"})

    item = db.session.get(Item, item_id)
    assert item is not None
    assert item.tenant_id == tenant.id
    assert item.identity_hash


def test_company_cleanup_preserves_other_tenant_shipments(db):
    tenant_a = make_tenant(db, name="Cleanup Tenant A")
    tenant_b = make_tenant(db, name="Cleanup Tenant B")
    item_a = make_item(db, tenant_a.id, name="Cleanup Item A")
    item_b = make_item(db, tenant_b.id, name="Cleanup Item B")
    warehouse_a = make_warehouse(db, tenant_a.id, name="Cleanup Warehouse A")
    warehouse_b = make_warehouse(db, tenant_b.id, name="Cleanup Warehouse B")

    shipment_a = ShipmentHeader(tenant_id=tenant_a.id, warehouse_id=warehouse_a.id)
    shipment_b = ShipmentHeader(tenant_id=tenant_b.id, warehouse_id=warehouse_b.id)
    db.session.add_all([shipment_a, shipment_b])
    db.session.flush()
    line_a = ShipmentLine(header_id=shipment_a.id, item_id=item_a.id, quantity=1)
    line_b = ShipmentLine(header_id=shipment_b.id, item_id=item_b.id, quantity=2)
    db.session.add_all([line_a, line_b])
    api_key, _ = issue_api_key(tenant_a.id, "cleanup test", ["items:read"])
    db.session.add(api_key)
    db.session.flush()
    now = datetime.utcnow()
    db.session.add(
        ApiRateLimitWindow(
            api_key_id=api_key.id,
            window_started_at=now,
            request_count=1,
        )
    )
    db.session.add(
        ApiMonthlyUsage(
            tenant_id=tenant_a.id,
            month_start=datetime(now.year, now.month, 1),
            request_count=1,
        )
    )
    db.session.commit()
    api_key_id = api_key.id

    full_cleanup_for_tenant(tenant_a.id)

    assert db.session.get(Tenant, tenant_a.id) is None
    assert db.session.get(ApiKey, api_key_id) is None
    assert ApiMonthlyUsage.query.filter_by(tenant_id=tenant_a.id).count() == 0
    assert db.session.get(Tenant, tenant_b.id) is not None
    assert db.session.get(ShipmentHeader, shipment_b.id) is not None
    assert db.session.get(ShipmentLine, line_b.id) is not None
