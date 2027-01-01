from datetime import datetime, timedelta

from conftest import make_item, make_tenant, make_user
from modules.api_access.models.api_key_model import (
    API_RATE_LIMITS_PER_MINUTE,
    ApiKey,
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
