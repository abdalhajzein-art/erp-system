# -*- coding: utf-8 -*-
"""
اختبارات نظام الصلاحيات RBAC:
- الأدوار والصلاحيات الأساسية
- تجاوزات المستخدم (سماح/منع)
- انتحال الدور (Impersonation)
"""
import pytest

from tests.conftest import make_tenant, make_user

from extensions import db
from rbac.models.permissions import Permission
from rbac.models.user_permission_overrides import UserPermissionOverride
from rbac.middleware.access_control import (
    load_user_permissions,
    has_permission,
)


@pytest.fixture()
def env(db):
    tenant = make_tenant(db)
    return tenant


def _add_override(db, user_id, perm_code, allow):
    p = Permission.query.filter_by(code=perm_code).first()
    if not p:
        p = Permission(code=perm_code, name=perm_code)
        db.session.add(p)
        db.session.flush()
    db.session.add(UserPermissionOverride(
        user_id=user_id, permission_id=p.id, allow=allow
    ))
    db.session.commit()


# ============================================================
#   1) الأدوار والصلاحيات
# ============================================================

class TestRolePermissions:

    def test_user_with_role_has_permissions(self, app, db, env):
        u = make_user(db, env.id, "mgr", role_name="مدير مخزون",
                      permissions=("inventory.view", "inventory.edit"))

        with app.test_request_context():
            perms = load_user_permissions(u.id)

        assert "inventory.view" in perms
        assert "inventory.edit" in perms
        assert has_permission(u.id, "inventory.view")
        assert not has_permission(u.id, "sales.delete")  # صلاحية لا يملكها

    def test_user_without_role_has_no_permissions(self, app, db, env):
        u = make_user(db, env.id, "nobody")

        with app.test_request_context():
            perms = load_user_permissions(u.id)

        assert perms == set()
        assert not has_permission(u.id, "inventory.view")

    def test_multi_role_permissions_merge(self, app, db, env):
        """مستخدم بدورين يجمع صلاحياتهما"""
        u = make_user(db, env.id, "dual", role_name="دور المخزون",
                      permissions=("inventory.view",))
        # دور ثانٍ للمستخدم نفسه
        from rbac.models.roles import Role
        from rbac.models.permissions import Permission
        from rbac.models.rolepermissions import RolePermission
        from rbac.models.userroles import UserRole

        r2 = Role(name="دور المبيعات", tenant_id=env.id)
        db.session.add(r2)
        db.session.flush()
        p = Permission(code="sales.view", name="sales.view")
        db.session.add(p)
        db.session.flush()
        db.session.add(RolePermission(role_id=r2.id, permission_id=p.id))
        db.session.add(UserRole(user_id=u.id, role_id=r2.id))
        db.session.commit()

        with app.test_request_context():
            perms = load_user_permissions(u.id)

        assert {"inventory.view", "sales.view"} <= perms


# ============================================================
#   2) تجاوزات المستخدم
# ============================================================

class TestPermissionOverrides:

    def test_allow_override_grants_extra_permission(self, app, db, env):
        u = make_user(db, env.id, "partial", role_name="دور محدود",
                      permissions=("inventory.view",))
        _add_override(db, u.id, "sales.view", allow=True)

        with app.test_request_context():
            perms = load_user_permissions(u.id)

        assert "sales.view" in perms  # مضافة عبر التجاوز

    def test_deny_override_removes_role_permission(self, app, db, env):
        u = make_user(db, env.id, "restricted", role_name="دور كامل",
                      permissions=("inventory.view", "inventory.edit"))
        _add_override(db, u.id, "inventory.edit", allow=False)

        with app.test_request_context():
            perms = load_user_permissions(u.id)

        assert "inventory.view" in perms
        assert "inventory.edit" not in perms  # محجوبة عبر التجاوز


# ============================================================
#   3) انتحال الدور (Impersonation)
# ============================================================

class TestImpersonation:

    def test_impersonated_role_replaces_real_roles(self, app, db, env):
        """عند انتحال دور، تُستخدم صلاحياته بدل أدوار المستخدم الحقيقية"""
        u = make_user(db, env.id, "admin1", role_name="مدير النظام",
                      permissions=("users.manage", "settings.edit"))

        # دور بديل بصلاحيات أقل للتجربة
        from rbac.models.roles import Role
        from rbac.models.permissions import Permission
        from rbac.models.rolepermissions import RolePermission

        viewer = Role(name="مشاهد مؤقت", tenant_id=env.id)
        db.session.add(viewer)
        db.session.flush()
        p = Permission(code="reports.view", name="reports.view")
        db.session.add(p)
        db.session.flush()
        db.session.add(RolePermission(role_id=viewer.id, permission_id=p.id))
        db.session.commit()

        with app.test_request_context() as ctx:
            ctx.session["impersonated_role_id"] = viewer.id
            perms = load_user_permissions(u.id)

        # صلاحيات الدور المنتحل فقط — وليست صلاحيات المدير
        assert "reports.view" in perms
        assert "users.manage" not in perms
        assert "settings.edit" not in perms
