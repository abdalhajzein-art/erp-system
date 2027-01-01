from datetime import datetime
from functools import wraps
import hashlib
import hmac
import secrets

from flask import g, jsonify, request

from extensions import db
from modules.tenants.models.tenant_model import Tenant


API_KEY_SCOPES = {
    "items:read": "قراءة الأصناف",
    "customers:read": "قراءة العملاء",
    "suppliers:read": "قراءة الموردين",
}
API_KEY_PREFIX_LENGTH = 20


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
            now = datetime.utcnow()
            if key.last_used_at is None or (now - key.last_used_at).total_seconds() >= 60:
                key.last_used_at = now
                db.session.commit()
            return view(*args, **kwargs)

        return wrapped

    return decorator


def _unauthorized(message):
    response = jsonify(error="unauthorized", message=message)
    response.headers["WWW-Authenticate"] = 'Bearer realm="erp-api"'
    return response, 401
