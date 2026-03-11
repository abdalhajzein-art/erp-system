# core/rbac_middleware.py

from functools import wraps
from flask import request, jsonify
from models.userroles import UserRole
from models.rolepermissions import RolePermission
from models.permissions import Permission


def permission_required(permission_id_or_code):
    """
    يسمح باستخدام:
    @permission_required(31)
    أو:
    @permission_required("items.view")
    """

    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):

            # لازم يكون JWT اشتغل قبل RBAC
            user_id = getattr(request, "user_id", None)
            if not user_id:
                return jsonify({"error": "Unauthorized"}), 401

            # 1) جلب دور المستخدم
            user_role = UserRole.query.filter_by(user_id=user_id).first()
            if not user_role:
                return jsonify({"error": "No role assigned"}), 403

            role_id = user_role.role_id

            # 2) تحديد permission_id
            if isinstance(permission_id_or_code, str):
                perm = Permission.query.filter_by(code=permission_id_or_code).first()
                if not perm:
                    return jsonify({"error": "Permission not found"}), 403
                permission_id = perm.id
            else:
                permission_id = permission_id_or_code

            # 3) التحقق من أن الدور يمتلك الصلاحية
            has_permission = RolePermission.query.filter_by(
                role_id=role_id,
                permission_id=permission_id
            ).first()

            if not has_permission:
                return jsonify({"error": "Permission denied"}), 403

            return f(*args, **kwargs)

        return wrapper

    return decorator