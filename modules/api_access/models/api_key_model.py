from datetime import datetime, timedelta, timezone
from functools import wraps
import hashlib
import hmac
import secrets

from flask import current_app, g, jsonify, request
from sqlalchemy import select, case
from sqlalchemy.dialects.postgresql import insert as postgresql_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from extensions import db
from modules.billing.entitlements import PLAN_ENTITLEMENTS
from modules.tenants.models.tenant_model import Tenant


API_KEY_SCOPES = {
    "items:read": "قراءة الأصناف",
    "customers:read": "قراءة العملاء",
    "customers:write": "إدارة العملاء",
    "suppliers:read": "قراءة الموردين",
    "suppliers:write": "إدارة الموردين",
}
API_KEY_PREFIX_LENGTH = 20
API_RATE_LIMITS_PER_MINUTE = {
    plan: entitlements["api_requests_per_minute"]
    for plan, entitlements in PLAN_ENTITLEMENTS.items()
}
API_MONTHLY_LIMITS = {
    plan: entitlements["api_requests_per_month"]
    for plan, entitlements in PLAN_ENTITLEMENTS.items()
}


class ApiKey(db.Model):
    __tablename__ = "api_keys"

    id = db.Column(db.Integer, primary_key=True)
    tenant_id = db.Column(
        db.Integer,
        db.ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name = db.Column(db.String(80), nullable=False)
    key_prefix = db.Column(db.String(API_KEY_PREFIX_LENGTH), nullable=False, unique=True)
    key_hash = db.Column(db.String(64), nullable=False)
    scopes = db.Column(db.JSON, nullable=False, default=list)
    created_by = db.Column(db.Integer, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    expires_at = db.Column(db.DateTime, nullable=True)
    last_used_at = db.Column(db.DateTime, nullable=True)
    revoked_at = db.Column(db.DateTime, nullable=True)

    @property
    def is_active(self):
        return self.revoked_at is None and (
            self.expires_at is None or self.expires_at > datetime.utcnow()
        )


class ApiRateLimitWindow(db.Model):
    __tablename__ = "api_rate_limit_windows"

    api_key_id = db.Column(
        db.Integer,
        db.ForeignKey("api_keys.id", ondelete="CASCADE"),
        primary_key=True,
    )
    window_started_at = db.Column(db.DateTime, nullable=False)
    request_count = db.Column(db.Integer, nullable=False, default=0)


class ApiMonthlyUsage(db.Model):
    __tablename__ = "api_monthly_usage"

    tenant_id = db.Column(
        db.Integer,
        db.ForeignKey("tenants.id", ondelete="CASCADE"),
        primary_key=True,
    )
    month_start = db.Column(db.DateTime, primary_key=True)
    request_count = db.Column(db.BigInteger, nullable=False, default=0)


class ApiIdempotencyKey(db.Model):
    __tablename__ = "api_idempotency_keys"

    tenant_id = db.Column(
        db.Integer,
        db.ForeignKey("tenants.id", ondelete="CASCADE"),
        primary_key=True,
    )
    key = db.Column(db.String(128), primary_key=True)
    payload_hash = db.Column(db.String(64), nullable=False)
    status_code = db.Column(db.Integer, nullable=False)
    response_body = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


def issue_api_key(tenant_id, name, scopes, created_by=None, expires_at=None):
    token = f"erp_live_{secrets.token_urlsafe(32)}"
    key = ApiKey(
        tenant_id=tenant_id,
        name=name,
        key_prefix=token[:API_KEY_PREFIX_LENGTH],
        key_hash=hashlib.sha256(token.encode("utf-8")).hexdigest(),
        scopes=list(scopes),
        created_by=created_by,
        expires_at=expires_at,
    )
    return key, token


def _consume_rate_limit(api_key_id, limit, now):
    cutoff = now - timedelta(seconds=60)
    model = ApiRateLimitWindow
    if db.engine.dialect.name == "sqlite":
        insert_statement = sqlite_insert(model)
    elif db.engine.dialect.name == "postgresql":
        insert_statement = postgresql_insert(model)
    else:
        raise RuntimeError("API rate limiting requires SQLite or PostgreSQL")

    window_expired = model.window_started_at <= cutoff
    statement = insert_statement.values(
        api_key_id=api_key_id,
        window_started_at=now,
        request_count=1,
    ).on_conflict_do_update(
        index_elements=[model.api_key_id],
        set_={
            "window_started_at": case(
                (window_expired, now),
                else_=model.window_started_at,
            ),
            "request_count": case(
                (window_expired, 1),
                else_=model.request_count + 1,
            ),
        },
    )
    db.session.execute(statement)
    request_count, window_started_at = db.session.execute(
        select(model.request_count, model.window_started_at).where(
            model.api_key_id == api_key_id
        )
    ).one()
    return request_count, window_started_at + timedelta(seconds=60)


def _month_start(now):
    return datetime(now.year, now.month, 1)


def _next_month_start(now):
    if now.month == 12:
        return datetime(now.year + 1, 1, 1)
    return datetime(now.year, now.month + 1, 1)


def _consume_monthly_quota(tenant_id, limit, now):
    model = ApiMonthlyUsage
    if db.engine.dialect.name == "sqlite":
        insert_statement = sqlite_insert(model)
    elif db.engine.dialect.name == "postgresql":
        insert_statement = postgresql_insert(model)
    else:
        raise RuntimeError("API monthly quotas require SQLite or PostgreSQL")

    statement = insert_statement.values(
        tenant_id=tenant_id,
        month_start=_month_start(now),
        request_count=1,
    ).on_conflict_do_update(
        index_elements=[model.tenant_id, model.month_start],
        set_={"request_count": model.request_count + 1},
        where=model.request_count < limit,
    ).returning(model.request_count)
    result = db.session.execute(statement)
    consumed_count = result.scalar_one_or_none()
    if consumed_count is not None:
        return consumed_count, _next_month_start(now), True

    request_count = db.session.execute(
        select(model.request_count).where(
            model.tenant_id == tenant_id,
            model.month_start == _month_start(now),
        )
    ).scalar_one()
    return request_count, _next_month_start(now), False


def current_month_api_usage(tenant_id, now=None):
    now = now or datetime.utcnow()
    usage = db.session.get(
        ApiMonthlyUsage,
        (tenant_id, _month_start(now)),
    )
    return usage.request_count if usage else 0


def api_key_required(scope):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            authorization = request.headers.get("Authorization", "")
            scheme, separator, token = authorization.partition(" ")
            if not separator or scheme.lower() != "bearer" or not token:
                return _unauthorized("Bearer API key required")

            if not token.startswith("erp_live_") or len(token) < API_KEY_PREFIX_LENGTH:
                return _unauthorized("Invalid API key")

            key = ApiKey.query.filter_by(key_prefix=token[:API_KEY_PREFIX_LENGTH]).first()
            candidate_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
            if not key or not hmac.compare_digest(key.key_hash, candidate_hash) or not key.is_active:
                return _unauthorized("Invalid or inactive API key")

            if scope not in (key.scopes or []):
                return jsonify(error="forbidden", message="API key lacks the required scope"), 403

            tenant = db.session.get(Tenant, key.tenant_id)
            if not tenant or not tenant.is_active():
                return jsonify(error="tenant_inactive", message="Tenant is not active"), 403

            g.current_tenant_id = key.tenant_id
            g.api_key = key
            idempotency_record = None
            idempotency_key = request.headers.get("Idempotency-Key", "").strip()
            if request.method in {"POST", "PATCH", "PUT", "DELETE"} and idempotency_key:
                if len(idempotency_key) < 8 or len(idempotency_key) > 128:
                    return jsonify(
                        error="invalid_idempotency_key",
                        message="Idempotency-Key must contain 8 to 128 characters",
                    ), 400
                payload_hash = hashlib.sha256(request.get_data(cache=True)).hexdigest()
                idempotency_record = db.session.get(
                    ApiIdempotencyKey,
                    (key.tenant_id, idempotency_key),
                )
                if idempotency_record:
                    if idempotency_record.payload_hash != payload_hash:
                        return jsonify(
                            error="idempotency_key_reused",
                            message="The Idempotency-Key was already used with different data",
                        ), 409
                    if idempotency_record.status_code:
                        response = current_app.make_response((
                            idempotency_record.response_body or "",
                            idempotency_record.status_code,
                            {"Content-Type": "application/json", "Idempotency-Replayed": "true"},
                        ))
                        return response
                    return jsonify(
                        error="idempotency_request_in_progress",
                        message="The original request is still being processed",
                    ), 409
                else:
                    idempotency_record = ApiIdempotencyKey(
                        tenant_id=key.tenant_id,
                        key=idempotency_key,
                        payload_hash=payload_hash,
                        status_code=0,
                        response_body=None,
                    )
                    db.session.add(idempotency_record)
                    db.session.commit()
            now = datetime.utcnow()
            if key.last_used_at is None or (now - key.last_used_at).total_seconds() >= 60:
                key.last_used_at = now
            plan = (tenant.plan or "starter").lower()
            limit = API_RATE_LIMITS_PER_MINUTE.get(
                plan,
                API_RATE_LIMITS_PER_MINUTE["starter"],
            )
            request_count, resets_at = _consume_rate_limit(key.id, limit, now)
            remaining = max(limit - request_count, 0)
            reset_timestamp = int(resets_at.replace(tzinfo=timezone.utc).timestamp())
            if request_count > limit:
                db.session.commit()
                retry_after = max(1, int((resets_at - now).total_seconds()))
                response = jsonify(
                    error="rate_limit_exceeded",
                    message="API request limit exceeded",
                )
                response.status_code = 429
                response.headers["Retry-After"] = str(retry_after)
                response.headers["X-RateLimit-Limit"] = str(limit)
                response.headers["X-RateLimit-Remaining"] = str(remaining)
                response.headers["X-RateLimit-Reset"] = str(reset_timestamp)
                return response

            monthly_limit = API_MONTHLY_LIMITS.get(
                plan,
                API_MONTHLY_LIMITS["starter"],
            )
            monthly_count, monthly_resets_at, quota_consumed = _consume_monthly_quota(
                tenant.id,
                monthly_limit,
                now,
            )
            db.session.commit()

            monthly_remaining = max(monthly_limit - monthly_count, 0)
            monthly_reset_timestamp = int(
                monthly_resets_at.replace(tzinfo=timezone.utc).timestamp()
            )
            if not quota_consumed:
                retry_after = max(1, int((monthly_resets_at - now).total_seconds()))
                response = jsonify(
                    error="monthly_quota_exceeded",
                    message="Monthly API request quota exceeded",
                )
                response.status_code = 429
                response.headers["Retry-After"] = str(retry_after)
            else:
                response = current_app.make_response(view(*args, **kwargs))

            response.headers["X-RateLimit-Limit"] = str(limit)
            response.headers["X-RateLimit-Remaining"] = str(remaining)
            response.headers["X-RateLimit-Reset"] = str(reset_timestamp)
            response.headers["X-API-Quota-Limit"] = str(monthly_limit)
            response.headers["X-API-Quota-Remaining"] = str(monthly_remaining)
            response.headers["X-API-Quota-Reset"] = str(monthly_reset_timestamp)
            if idempotency_record and response.status_code not in {429, 400, 401, 403}:
                idempotency_record.status_code = response.status_code
                idempotency_record.response_body = response.get_data(as_text=True)
                db.session.commit()
            return response

        return wrapped

    return decorator


def _unauthorized(message):
    response = jsonify(error="unauthorized", message=message)
    response.headers["WWW-Authenticate"] = 'Bearer realm="erp-api"'
    return response, 401
