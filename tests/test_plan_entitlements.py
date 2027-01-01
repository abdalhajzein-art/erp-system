import pytest

from conftest import make_tenant, make_user
from modules.billing.entitlements import apply_plan
from modules.tenants.models.tenant_model import Tenant
from modules.users.services.users_service import (
    activate_user,
    disable_user,
    get_user_role,
)
from rbac.models.roles import Role
from rbac.models.users import User


def test_plan_changes_update_default_seat_limits(db):
    tenant = make_tenant(db, name="Plan seat limits")

    apply_plan(tenant, "growth")
    assert tenant.plan == "growth"
    assert tenant.max_users == 50

    apply_plan(tenant, "enterprise")
    assert tenant.max_users == 200

    apply_plan(tenant, "starter")
    assert tenant.max_users == 10


def test_user_creation_form_enforces_seat_limit(client, db):
    tenant = make_tenant(db, name="Seat limited tenant")
    tenant.max_users = 2
    db.session.add(Role(name="Pre-existing role", tenant_id=tenant.id))
    db.session.commit()
    admin = make_user(
        db,
        tenant.id,
        username="seat-admin",
        role_name="Seat Admin",
        permissions=("users.add",),
    )
    role_id = get_user_role(admin.id)
    client.post(
        "/auth/login",
        data={"identifier": admin.email, "password": "Test#12345"},
    )

    first_user = client.post(
        "/users/add?modal=1",
        data={
            "username": "seat-user-2",
            "email": "seat-user-2@test.local",
            "password": "Seat#Second123",
            "role_id": role_id,
        },
    )
    assert first_user.status_code == 302

    limited_form = client.post(
        "/users/add?modal=1",
        data={
            "username": "seat-user-3",
            "email": "seat-user-3@test.local",
            "password": "Seat#Third123",
            "role_id": role_id,
        },
    )
    assert limited_form.status_code == 200
    assert "وصلت الشركة إلى الحد الأقصى للمستخدمين" in limited_form.get_data(as_text=True)
    assert User.query.filter_by(tenant_id=tenant.id, is_active=True).count() == 2


def test_reactivating_user_cannot_exceed_plan_seats(db):
    tenant = make_tenant(db, name="Seat reactivation")
    tenant.max_users = 2
    db.session.commit()
    make_user(db, tenant.id, username="seat-active-1")
    inactive_candidate = make_user(db, tenant.id, username="seat-inactive")
    disable_user(inactive_candidate.id)
    make_user(db, tenant.id, username="seat-active-2")

    with pytest.raises(ValueError, match="tenant_user_limit_reached"):
        activate_user(inactive_candidate.id)

    db.session.refresh(inactive_candidate)
    assert inactive_candidate.is_active is False


def test_plan_helper_rejects_unknown_plan(db):
    tenant = make_tenant(db, name="Invalid plan")

    with pytest.raises(ValueError, match="invalid_plan"):
        apply_plan(tenant, "unlimited")

    assert db.session.get(Tenant, tenant.id).plan == "starter"
