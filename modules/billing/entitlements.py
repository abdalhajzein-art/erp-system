from sqlalchemy import select

from extensions import db
from modules.tenants.models.tenant_model import Tenant
from rbac.models.users import User


PLAN_ENTITLEMENTS = {
    "starter": {
        "max_users": 10,
        "api_requests_per_minute": 60,
        "api_requests_per_month": 10_000,
    },
    "growth": {
        "max_users": 50,
        "api_requests_per_minute": 300,
        "api_requests_per_month": 100_000,
    },
    "enterprise": {
        "max_users": 200,
        "api_requests_per_minute": 1000,
        "api_requests_per_month": 1_000_000,
    },
}


def apply_plan(tenant, plan):
    normalized_plan = (plan or "").strip().lower()
    entitlements = PLAN_ENTITLEMENTS.get(normalized_plan)
    if entitlements is None:
        raise ValueError("invalid_plan")

    tenant.plan = normalized_plan
    tenant.max_users = entitlements["max_users"]


def user_limit_for_tenant(tenant):
    configured_limit = tenant.max_users
    if configured_limit is not None:
        return max(1, int(configured_limit))
    plan = (tenant.plan or "starter").strip().lower()
    return PLAN_ENTITLEMENTS.get(plan, PLAN_ENTITLEMENTS["starter"])["max_users"]


def ensure_user_capacity(tenant_id):
    tenant = db.session.execute(
        select(Tenant)
        .where(Tenant.id == tenant_id)
        .with_for_update()
    ).scalar_one_or_none()
    if tenant is None:
        raise ValueError("tenant_required")

    active_users = User.query.filter_by(
        tenant_id=tenant_id,
        is_active=True,
    ).count()
    limit = user_limit_for_tenant(tenant)
    if active_users >= limit:
        raise ValueError("tenant_user_limit_reached")
    return limit, active_users
