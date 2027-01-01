from tests.conftest import make_tenant, make_warehouse, make_user


def _login(client, user):
    return client.post(
        "/auth/login",
        data={"identifier": user.email, "password": "Test#12345"},
    )


def test_shipments_api_requires_login(client):
    response = client.post("/api/shipments/create", json={"warehouse_id": 1})

    assert response.status_code in (302, 401)


def test_shipments_api_creates_tenant_scoped_draft(app, db, client):
    tenant = make_tenant(db)
    warehouse = make_warehouse(db, tenant.id)
    user = make_user(db, tenant.id, "shipment-user")
    _login(client, user)

    response = client.post(
        "/api/shipments/create",
        json={"warehouse_id": warehouse.id, "note": "اختبار الشحن"},
    )

    assert response.status_code == 201
    payload = response.get_json()
    assert payload["shipment"]["tenant_id"] == tenant.id
    assert payload["shipment"]["status"] == "draft"
    assert payload["shipment"]["warehouse_id"] == warehouse.id


def test_shipments_api_rejects_another_tenants_warehouse(app, db, client):
    tenant_a = make_tenant(db, "شركة أ")
    tenant_b = make_tenant(db, "شركة ب")
    warehouse_b = make_warehouse(db, tenant_b.id, "مستودع ب")
    user_a = make_user(db, tenant_a.id, "shipment-user-a")
    _login(client, user_a)

    response = client.post(
        "/api/shipments/create",
        json={"warehouse_id": warehouse_b.id},
    )

    assert response.status_code == 400
