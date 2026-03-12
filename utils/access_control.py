from functools import wraps
from flask import request, jsonify, session
import jwt

from config import Config
from extensions import db

from models.users import User
from models.userroles import UserRole
from models.rolepermissions import RolePermission
from models.permissions import Permission

# Permission definitions
from utils.permission_map import (
    ITEMS_PERMISSIONS,
    CUSTOMERS_PERMISSIONS,
    SUPPLIERS_PERMISSIONS,
    INVENTORY_PERMISSIONS,
    STOCK_PERMISSIONS,
    WAREHOUSES_PERMISSIONS,
    PURCHASE_ORDERS_PERMISSIONS,
    SALES_ORDERS_PERMISSIONS,
    SALES_PERMISSIONS,
    FILES_PERMISSIONS,
    NOTIFICATIONS_PERMISSIONS,
    ROLE_PERMISSIONS,
    PERMISSION_PERMISSIONS,
    ROLEPERMISSIONS_PERMISSIONS,
    USERROLES_PERMISSIONS,
    USER_PERMISSIONS,
    SETTINGS_PERMISSIONS,
    LOGS_PERMISSIONS,
)

from utils.event_bus import publish_event


# ============================
#   تجميع كل الصلاحيات
# ============================

ALL_PERMISSION_GROUPS = (
    ITEMS_PERMISSIONS
    + CUSTOMERS_PERMISSIONS
    + SUPPLIERS_PERMISSIONS
    + INVENTORY_PERMISSIONS
    + STOCK_PERMISSIONS
    + WAREHOUSES_PERMISSIONS
    + PURCHASE_ORDERS_PERMISSIONS
    + SALES_ORDERS_PERMISSIONS
    + SALES_PERMISSIONS
    + FILES_PERMISSIONS
    + NOTIFICATIONS_PERMISSIONS
    + ROLE_PERMISSIONS
    + PERMISSION_PERMISSIONS
    + ROLEPERMISSIONS_PERMISSIONS
    + USERROLES_PERMISSIONS
    + USER_PERMISSIONS
    + SETTINGS_PERMISSIONS
    + LOGS_PERMISSIONS
)

PERMISSION_MAP = {p.code: p for p in ALL_PERMISSION_GROUPS}


# ============================
#   JWT Authentication
# ============================

def require_auth(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        auth = request.headers.get("Authorization", "")

        if not auth.startswith("Bearer "):
            return jsonify({"ok": False, "error": "unauthorized"}), 401

        token = auth.split(" ")[1]

        try:
            payload = jwt.decode(token, Config.SECRET_KEY, algorithms=["HS256"])
            user = User.query.get(payload["user_id"])

            if not user:
                return jsonify({"ok": False, "error": "invalid_user"}), 401

        except Exception:
            return jsonify({"ok": False, "error": "invalid_token"}), 401

        request.user = user
        return f(*args, **kwargs)

    return wrapper


# ============================
#   التحقق من امتلاك الصلاحية
# ============================

def has_permission(user_id, permission_code):
    roles = UserRole.query.filter_by(user_id=user_id).all()
    role_ids = [r.role_id for r in roles]

    if not role_ids:
        return False

    perm = (
        db.session.query(RolePermission)
        .join(Permission, Permission.id == RolePermission.permission_id)
        .filter(
            RolePermission.role_id.in_(role_ids),
            Permission.code == permission_code
        )
        .first()
    )

    return perm is not None


# ============================
#   إرسال Event إلى Redis
# ============================

def send_behavior_event(user_id, permission_code, is_allowed):
    perm_def = PERMISSION_MAP.get(permission_code)

    publish_event("ACCESS_EVENT", {
        "user_id": user_id,
        "permission_code": permission_code,

        "intent": perm_def.intent if perm_def else None,
        "impact": perm_def.impact if perm_def else "IMPACT_LOW",
        "is_sensitive": perm_def.sensitive if perm_def else False,
        "is_monitored": perm_def.monitored if perm_def else False,
        "channel": perm_def.channel if perm_def else "CHANNEL_SYSTEM",

        "is_allowed": is_allowed,

        "endpoint": request.path,
        "method": request.method,
        "ip": request.remote_addr,
        "user_agent": request.headers.get("User-Agent"),

        "device_type": request.headers.get("X-Device-Type"),
        "geo_location": request.headers.get("X-Geo"),

        "raw_data": {
            "args": request.args.to_dict(),
            "json": request.get_json(silent=True),
        },
    })


# ============================
#   Permission Decorator
# ============================

def permission_required(permission_code):

    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):

            # 1) محاولة جلب المستخدم من JWT
            user = getattr(request, "user", None)

            # 2) لو ما في JWT → نستخدم session login
            if not user:
                user_id = session.get("user_id")
                if not user_id:
                    send_behavior_event(None, permission_code, False)
                    return jsonify({"ok": False, "error": "unauthorized"}), 401

                user = User.query.get(user_id)

            user_id = user.id

            # 3) التحقق من الصلاحية
            allowed = has_permission(user_id, permission_code)

            send_behavior_event(user_id, permission_code, allowed)

            if not allowed:
                return jsonify({"ok": False, "error": "forbidden"}), 403

            return func(*args, **kwargs)

        return wrapper

    return decorator