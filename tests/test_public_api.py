from datetime import datetime, timedelta

from conftest import make_item, make_tenant, make_user
from modules.api_access.models.api_key_model import (
    API_MONTHLY_LIMITS,
    API_RATE_LIMITS_PER_MINUTE,
    ApiKey,
    ApiMonthlyUsage,
    current_month_api_usage,
    issue_api_key,
)


def _create_key(db, tenant_id, scopes, expires_at=None):
    key, token = issue_api_key(
        tenant_id=tenant_id,
        name="integration test",
        scopes=scopes,
        expires_at=expires_at,
    )
    db.session.add(key)
    db.session.commit()
    return key, token


def test_public_api_requires_a_bearer_key(client, db):
    response = client.get("/api/v1/items")

    assert response.status_code == 401
    assert response.json["error"] == "unauthorized"
    assert response.headers["WWW-Authenticate"].startswith("Bearer ")


def test_totp_login_challenge(client, db):
    from rbac.security.totp import generate_totp_secret
    from rbac.models.users import User
    import base64
    import hashlib
    import hmac
    import struct
    import time

    tenant = make_tenant(db, name="TOTP tenant")
    user = make_user(db, tenant.id, username="totp-user")
    secret = generate_totp_secret()
    user.totp_secret = secret
    user.totp_enabled = True
    db.session.commit()

    challenge = client.post(
        "/auth/login",
        data={"identifier": user.email, "password": "Test#12345"},
    )
    assert challenge.status_code == 302
    assert challenge.headers["Location"].endswith("/auth/totp")

    padding = "=" * ((8 - len(secret) % 8) % 8)
    key = base64.b32decode(secret.upper() + padding)
    counter = int(time.time()) // 30
    digest = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    value = struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF
    code = f"{value % 1000000:06d}"

    completed = client.post("/auth/totp", data={"code": code})
    assert completed.status_code == 302

    wrong = client.post("/auth/totp", data={"code": "000000"})
    assert wrong.status_code in {200, 302}


def test_pwa_manifest_is_available(client, db):
    response = client.get("/static/manifest.json")

    assert response.status_code == 200
    assert response.json["name"] == "DNA ERP"
    assert response.json["display"] == "standalone"


def test_public_api_scopes_data_to_key_tenant_and_tracks_use(client, db):
    tenant_a = make_tenant(db, name="API Tenant A")
    tenant_b = make_tenant(db, name="API Tenant B")
    item_a = make_item(db, tenant_a.id, name="Public item A")
    make_item(db, tenant_b.id, name="Private item B")
    key, token = _create_key(db, tenant_a.id, ["items:read"])

    response = client.get(
        "/api/v1/items?per_page=10",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert [row["id"] for row in response.json["data"]] == [item_a.id]
    assert "cost_price" not in response.json["data"][0]
    assert response.json["pagination"]["total"] == 1
    db.session.refresh(key)
    assert key.last_used_at is not None


def test_public_api_rejects_missing_scope_and_cross_tenant_records(client, db):
    tenant_a = make_tenant(db, name="Scoped API Tenant A")
    tenant_b = make_tenant(db, name="Scoped API Tenant B")
    item_b = make_item(db, tenant_b.id, name="Hidden item")
    _, token = _create_key(db, tenant_a.id, ["items:read"])
    headers = {"Authorization": f"Bearer {token}"}

    assert client.get("/api/v1/customers", headers=headers).status_code == 403
    assert client.get(f"/api/v1/items/{item_b.id}", headers=headers).status_code == 404


def test_public_api_rejects_expired_and_revoked_keys(client, db):
    tenant = make_tenant(db, name="Inactive API keys")
    _, expired_token = _create_key(
        db,
        tenant.id,
        ["items:read"],
        expires_at=datetime.utcnow() - timedelta(seconds=1),
    )
    revoked_key, revoked_token = _create_key(db, tenant.id, ["items:read"])
    revoked_key.revoked_at = datetime.utcnow()
    db.session.commit()

    for token in (expired_token, revoked_token):
        response = client.get(
            "/api/v1/items",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert response.status_code == 401


def test_public_api_rejects_suspended_tenant_and_bad_pagination(client, db):
    tenant = make_tenant(db, name="Suspended API tenant")
    _, token = _create_key(db, tenant.id, ["items:read"])
    headers = {"Authorization": f"Bearer {token}"}

    assert client.get("/api/v1/items?per_page=101", headers=headers).status_code == 400
    tenant.status = "suspended"
    db.session.commit()
    assert client.get("/api/v1/items", headers=headers).status_code == 403


def test_public_api_enforces_per_key_plan_rate_limit(client, db, monkeypatch):
    tenant = make_tenant(db, name="Rate-limited API tenant")
    _, token = _create_key(db, tenant.id, ["items:read"])
    monkeypatch.setitem(API_RATE_LIMITS_PER_MINUTE, "starter", 2)
    headers = {"Authorization": f"Bearer {token}"}

    first = client.get("/api/v1/items", headers=headers)
    second = client.get("/api/v1/items", headers=headers)
    limited = client.get("/api/v1/items", headers=headers)

    assert first.status_code == 200
    assert first.headers["X-RateLimit-Limit"] == "2"
    assert first.headers["X-RateLimit-Remaining"] == "1"
    assert second.headers["X-RateLimit-Remaining"] == "0"
    assert limited.status_code == 429
    assert int(limited.headers["Retry-After"]) > 0


def test_public_api_rate_limit_uses_tenant_plan(client, db):
    tenant = make_tenant(db, name="Growth API tenant")
    tenant.plan = "growth"
    db.session.commit()
    _, token = _create_key(db, tenant.id, ["items:read"])

    response = client.get(
        "/api/v1/items",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.headers["X-RateLimit-Limit"] == "300"


def test_public_api_monthly_quota_is_shared_by_tenant_keys(client, db, monkeypatch):
    tenant_a = make_tenant(db, name="Monthly API quota tenant")
    tenant_b = make_tenant(db, name="Independent monthly API tenant")
    _, first_key = _create_key(db, tenant_a.id, ["items:read"])
    _, second_key = _create_key(db, tenant_a.id, ["items:read"])
    _, other_tenant_key = _create_key(db, tenant_b.id, ["items:read"])
    monkeypatch.setitem(API_MONTHLY_LIMITS, "starter", 1)

    def request_items(token):
        return client.get(
            "/api/v1/items",
            headers={"Authorization": f"Bearer {token}"},
        )

    first = request_items(first_key)
    over_quota = request_items(second_key)
    other_tenant = request_items(other_tenant_key)

    assert first.status_code == 200
    assert first.headers["X-API-Quota-Limit"] == "1"
    assert first.headers["X-API-Quota-Remaining"] == "0"
    assert int(first.headers["X-API-Quota-Reset"]) > int(
        datetime.utcnow().timestamp()
    )
    assert over_quota.status_code == 429
    assert over_quota.json["error"] == "monthly_quota_exceeded"
    assert int(over_quota.headers["Retry-After"]) > 0
    assert current_month_api_usage(tenant_a.id) == 1
    assert other_tenant.status_code == 200


def test_public_api_monthly_quota_uses_tenant_plan(client, db):
    tenant = make_tenant(db, name="Growth monthly quota")
    tenant.plan = "growth"
    db.session.commit()
    _, token = _create_key(db, tenant.id, ["items:read"])

    response = client.get(
        "/api/v1/items",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.headers["X-API-Quota-Limit"] == "100000"


def test_public_api_creates_customer_and_supplier_with_key_tenant(client, db):
    tenant_a = make_tenant(db, name="Write API tenant")
    tenant_b = make_tenant(db, name="Other write API tenant")
    _, customer_token = _create_key(
        db, tenant_a.id, ["customers:read", "customers:write"]
    )
    _, supplier_token = _create_key(
        db, tenant_a.id, ["suppliers:read", "suppliers:write"]
    )

    customer_response = client.post(
        "/api/v1/customers",
        headers={"Authorization": f"Bearer {customer_token}"},
        json={"name": "API Customer", "email": "customer@example.test"},
    )
    supplier_response = client.post(
        "/api/v1/suppliers",
        headers={"Authorization": f"Bearer {supplier_token}"},
        json={"name": "API Supplier", "phone": "+123456"},
    )

    assert customer_response.status_code == 201
    assert customer_response.json["data"]["name"] == "API Customer"
    assert customer_response.headers["Location"].endswith(
        f"/customers/{customer_response.json['data']['id']}"
    )
    assert supplier_response.status_code == 201
    assert supplier_response.json["data"]["name"] == "API Supplier"

    from modules.customers.models.customers_model import Customer
    from modules.suppliers.models.suppliers_model import Supplier

    customer = db.session.get(Customer, customer_response.json["data"]["id"])
    supplier = db.session.get(Supplier, supplier_response.json["data"]["id"])
    assert customer.tenant_id == tenant_a.id
    assert supplier.tenant_id == tenant_a.id
    assert Customer.query.filter_by(tenant_id=tenant_b.id).count() == 0
    assert Supplier.query.filter_by(tenant_id=tenant_b.id).count() == 0


def test_public_api_write_endpoints_require_write_scope_and_reject_untrusted_fields(
    client, db
):
    tenant = make_tenant(db, name="Restricted write API")
    _, read_token = _create_key(db, tenant.id, ["customers:read"])
    _, write_token = _create_key(db, tenant.id, ["customers:write"])

    forbidden = client.post(
        "/api/v1/customers",
        headers={"Authorization": f"Bearer {read_token}"},
        json={"name": "Should not be created"},
    )
    tenant_override = client.post(
        "/api/v1/customers",
        headers={"Authorization": f"Bearer {write_token}"},
        json={"name": "Tenant override", "tenant_id": tenant.id + 100},
    )
    missing_name = client.post(
        "/api/v1/customers",
        headers={"Authorization": f"Bearer {write_token}"},
        json={"phone": "123"},
    )

    assert forbidden.status_code == 403
    assert tenant_override.status_code == 400
    assert tenant_override.json["error"] == "unsupported_fields"
    assert missing_name.status_code == 400
    assert missing_name.json["error"] == "validation_error"


def test_public_api_updates_and_archives_contacts_without_cross_tenant_access(
    client, db
):
    tenant_a = make_tenant(db, name="Mutable API tenant")
    _, customer_token = _create_key(
        db, tenant_a.id, ["customers:read", "customers:write"]
    )
    _, supplier_token = _create_key(
        db, tenant_a.id, ["suppliers:read", "suppliers:write"]
    )

    customer_create = client.post(
        "/api/v1/customers",
        headers={"Authorization": f"Bearer {customer_token}"},
        json={"name": "Before", "phone": "555"},
    )
    supplier_create = client.post(
        "/api/v1/suppliers",
        headers={"Authorization": f"Bearer {supplier_token}"},
        json={"name": "Supplier Before"},
    )
    customer_id = customer_create.json["data"]["id"]
    supplier_id = supplier_create.json["data"]["id"]
    foreign_customer = make_tenant(db, name="Foreign record owner")
    from modules.customers.models.customers_model import Customer

    foreign_record = Customer(
        name="Foreign Customer",
        tenant_id=foreign_customer.id,
    )
    db.session.add(foreign_record)
    db.session.commit()

    updated_customer = client.patch(
        f"/api/v1/customers/{customer_id}",
        headers={"Authorization": f"Bearer {customer_token}"},
        json={"name": "After"},
    )
    updated_supplier = client.patch(
        f"/api/v1/suppliers/{supplier_id}",
        headers={"Authorization": f"Bearer {supplier_token}"},
        json={"email": "updated@example.test"},
    )
    forbidden_update = client.patch(
        f"/api/v1/customers/{foreign_record.id}",
        headers={"Authorization": f"Bearer {customer_token}"},
        json={"name": "Hijacked"},
    )
    assert updated_customer.status_code == 200
    assert updated_customer.json["data"]["name"] == "After"
    assert updated_customer.json["data"]["phone"] == "555"
    assert updated_supplier.status_code == 200
    assert updated_supplier.json["data"]["email"] == "updated@example.test"
    assert forbidden_update.status_code == 404

    archived_customer = client.delete(
        f"/api/v1/customers/{customer_id}",
        headers={"Authorization": f"Bearer {customer_token}"},
    )
    archived_supplier = client.delete(
        f"/api/v1/suppliers/{supplier_id}",
        headers={"Authorization": f"Bearer {supplier_token}"},
    )
    assert archived_customer.status_code == 204
    assert archived_supplier.status_code == 204
    assert client.delete(
        f"/api/v1/customers/{customer_id}",
        headers={"Authorization": f"Bearer {customer_token}"},
    ).status_code == 204
    assert client.get(
        f"/api/v1/customers/{customer_id}",
        headers={"Authorization": f"Bearer {customer_token}"},
    ).status_code == 404
    assert client.get(
        "/api/v1/customers",
        headers={"Authorization": f"Bearer {customer_token}"},
    ).json["pagination"]["total"] == 0
    assert client.get(
        "/api/v1/suppliers",
        headers={"Authorization": f"Bearer {supplier_token}"},
    ).json["pagination"]["total"] == 0


def test_public_api_idempotency_replays_mutation(client, db):
    tenant = make_tenant(db, name="Idempotent API tenant")
    _, token = _create_key(db, tenant.id, ["customers:write"])
    headers = {
        "Authorization": f"Bearer {token}",
        "Idempotency-Key": "customer-create-001",
    }

    first = client.post(
        "/api/v1/customers",
        headers=headers,
        json={"name": "Exactly Once"},
    )
    replay = client.post(
        "/api/v1/customers",
        headers=headers,
        json={"name": "Exactly Once"},
    )
    conflict = client.post(
        "/api/v1/customers",
        headers=headers,
        json={"name": "Different Payload"},
    )

    assert first.status_code == 201
    assert replay.status_code == 201
    assert replay.headers["Idempotency-Replayed"] == "true"
    assert replay.json == first.json
    assert conflict.status_code == 409
    assert conflict.json["error"] == "idempotency_key_reused"

    from modules.customers.models.customers_model import Customer
    assert Customer.query.filter_by(
        tenant_id=tenant.id,
        name="Exactly Once",
    ).count() == 1


def test_webhook_endpoint_creation_rejects_private_url(client, db, monkeypatch):
    tenant = make_tenant(db, name="Webhook tenant")
    user = make_user(
        db,
        tenant.id,
        username="webhook-admin",
        role_name="Webhook Admin",
        permissions=("settings.edit",),
    )
    client.post(
        "/auth/login",
        data={"identifier": user.email, "password": "Test#12345"},
    )

    monkeypatch.setattr(
        "modules.api_access.services.webhooks_service.socket.getaddrinfo",
        lambda *args, **kwargs: [
            (2, 1, 6, "", ("127.0.0.1", 443)),
        ],
    )

    response = client.post(
        "/settings/webhooks",
        data={
            "name": "Local target",
            "url": "http://localhost/hook",
            "events": ["customer.created"],
        },
    )

    assert response.status_code == 400
    assert "شبكة خاصة" in response.get_data(as_text=True)


def test_customer_create_delivers_signed_webhook(client, db, monkeypatch):
    tenant = make_tenant(db, name="Webhook delivery tenant")
    user = make_user(
        db,
        tenant.id,
        username="webhook-delivery-admin",
        role_name="Webhook Delivery Admin",
        permissions=("settings.edit",),
    )
    client.post(
        "/auth/login",
        data={"identifier": user.email, "password": "Test#12345"},
    )

    monkeypatch.setattr(
        "modules.api_access.services.webhooks_service.socket.getaddrinfo",
        lambda *args, **kwargs: [
            (2, 1, 6, "", ("93.184.216.34", 443)),
        ],
    )
    created_endpoint = client.post(
        "/settings/webhooks",
        data={
            "name": "Customer integration",
            "url": "https://example.com/dna-hook",
            "events": ["customer.created"],
        },
    )
    assert created_endpoint.status_code == 200

    from modules.api_access.models.webhook_model import (
        WebhookDelivery,
        WebhookEndpoint,
    )

    endpoint = WebhookEndpoint.query.filter_by(tenant_id=tenant.id).one()
    _, token = _create_key(db, tenant.id, ["customers:write"])
    calls = []

    class MockResponse:
        status_code = 204
        text = ""

    def mock_post(url, **kwargs):
        calls.append((url, kwargs))
        return MockResponse()

    monkeypatch.setattr(
        "modules.api_access.services.webhooks_service.requests.post",
        mock_post,
    )
    response = client.post(
        "/api/v1/customers",
        headers={"Authorization": f"Bearer {token}"},
        json={"name": "Webhook Customer"},
    )

    assert response.status_code == 201
    assert len(calls) == 1
    assert calls[0][0] == "https://example.com/dna-hook"
    assert calls[0][1]["headers"]["X-DNA-Event"] == "customer.created"
    assert calls[0][1]["headers"]["X-DNA-Signature"].startswith("sha256=")
    delivery = WebhookDelivery.query.filter_by(tenant_id=tenant.id).one()
    assert delivery.status == "delivered"
    assert delivery.response_status == 204
    assert endpoint.is_active is True


def test_my_plan_displays_monthly_api_usage(client, db):
    tenant = make_tenant(db, name="Plan API usage display")
    user = make_user(db, tenant.id, username="plan-usage-viewer")
    now = datetime.utcnow()
    db.session.add(
        ApiMonthlyUsage(
            tenant_id=tenant.id,
            month_start=datetime(now.year, now.month, 1),
            request_count=7,
        )
    )
    db.session.commit()
    client.post(
        "/auth/login",
        data={"identifier": user.email, "password": "Test#12345"},
    )

    response = client.get("/billing/my-plan")

    assert response.status_code == 200
    assert "7 / 10,000" in response.get_data(as_text=True)


def test_api_key_management_is_tenant_scoped_and_shows_secret_once(client, db):
    tenant_a = make_tenant(db, name="API key owner A")
    tenant_b = make_tenant(db, name="API key owner B")
    other_key, _ = _create_key(db, tenant_b.id, ["items:read"])
    user = make_user(
        db,
        tenant_a.id,
        username="api-settings-admin",
        role_name="API Settings Admin",
        permissions=("settings.edit",),
    )
    client.post(
        "/auth/login",
        data={"identifier": user.email, "password": "Test#12345"},
    )

    created = client.post(
        "/settings/api-keys",
        data={
            "name": "Store sync",
            "scopes": ["items:read"],
            "expires_in_days": "90",
        },
    )

    assert created.status_code == 200
    body = created.get_data(as_text=True)
    token_start = body.index("erp_live_")
    token_end = body.index("</code>", token_start)
    token = body[token_start:token_end]
    key = ApiKey.query.filter_by(tenant_id=tenant_a.id, name="Store sync").one()
    assert token not in key.key_hash
    assert key.key_hash != token
    assert token not in client.get("/settings/api-keys").get_data(as_text=True)

    cross_tenant_revoke = client.post(
        f"/settings/api-keys/{other_key.id}/revoke",
        follow_redirects=False,
    )
    assert cross_tenant_revoke.status_code == 404
    db.session.refresh(other_key)
    assert other_key.revoked_at is None

    revoked = client.post(f"/settings/api-keys/{key.id}/revoke")
    assert revoked.status_code == 302
    db.session.refresh(key)
    assert key.revoked_at is not None
