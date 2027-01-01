# -*- coding: utf-8 -*-
"""
صفحات إدارة الأدوار — كانت تُرجع 500 على الموقع الحي لأي شركة لديها أدوار:
  len() على علاقة ديناميكية في list_roles، وتعامل مسار التعديل مع قاموس ككائن،
  وفحص صلاحيات بأسماء كبيرة (ROLES_ADD) لا تطابق رموز النظام (roles.add).
"""
import pytest

from rbac.models.roles import Role
from rbac.models.permissions import Permission
from rbac.models.rolepermissions import RolePermission
from tests.conftest import make_tenant, make_user


@pytest.fixture()
def admin_with_roles(db):
    tenant = make_tenant(db, name="شركة بأدوار")
    codes = ["roles.view", "roles.add", "roles.edit", "roles.delete",
             "rolepermissions.view", "rolepermissions.assign", "permissions.view"]
    for c in codes:
        if not Permission.query.filter_by(code=c).first():
            db.session.add(Permission(code=c, name=c, arabic_name=c))
    db.session.commit()
    admin = make_user(db, tenant.id, "roles_admin", "Admin", codes)
    perm = Permission.query.filter_by(code="roles.view").first()
    ids = []
    for name in ("مدير عام", "محاسب"):
        r = Role(name=name, description="وصف", tenant_id=tenant.id)
        db.session.add(r); db.session.flush()
        db.session.add(RolePermission(role_id=r.id, permission_id=perm.id))
        ids.append(r.id)
    db.session.commit()
    return admin, ids


def login(client, app, username):
    with app.test_request_context():
        from flask import url_for
        url = url_for("auth.login")
    r = client.post(url, data={"identifier": username, "password": "Test#12345"}, follow_redirects=False)
    assert r.status_code in (302, 303)


class TestRolesPages:

    def test_roles_list_renders_with_roles_present(self, app, client, admin_with_roles):
        login(client, app, "roles_admin")
        r = client.get("/roles/")
        assert r.status_code == 200, r.get_data(as_text=True)[-300:]
        html = r.get_data(as_text=True)
        assert "مدير عام" in html and "محاسب" in html
        assert "إضافة دور" in html          # الزر كان مخفياً بسبب can('ROLES_ADD')
        assert "تعديل" in html

    def test_rolepermissions_list_renders(self, app, client, admin_with_roles):
        login(client, app, "roles_admin")
        r = client.get("/rolepermissions/")
        assert r.status_code == 200
        assert "إدارة الصلاحيات" in r.get_data(as_text=True)

    def test_role_edit_page_renders(self, app, client, admin_with_roles):
        login(client, app, "roles_admin")
        _, ids = admin_with_roles
        r = client.get(f"/roles/edit/{ids[0]}")
        assert r.status_code == 200
        assert "مدير عام" in r.get_data(as_text=True)

    def test_permissions_page_uses_arabic_card_names(self, app, client, admin_with_roles):
        login(client, app, "roles_admin")
        r = client.get("/permissions/")
        assert r.status_code == 200
        html = r.get_data(as_text=True)
        assert "permissions-grid" in html
        assert "عرض الأدوار" in html

    def test_edit_owner_role_is_rejected_by_name(self, app, client, admin_with_roles, db):
        login(client, app, "roles_admin")
        owner = Role(name=Role.OWNER_ROLE_NAME, tenant_id=admin_with_roles[0].tenant_id)
        db.session.add(owner); db.session.commit()
        r = client.get(f"/roles/edit/{owner.id}", follow_redirects=False)
        assert r.status_code in (302, 303)

    def test_permission_assignment_uses_grid_and_arabic_names(self, app, client, admin_with_roles):
        login(client, app, "roles_admin")
        _, ids = admin_with_roles
        r = client.get(f"/rolepermissions/assign/{ids[0]}")
        assert r.status_code == 200
        html = r.get_data(as_text=True)
        assert "permissions-list" in html
        assert "permission-name" in html
        assert "roles.view" in html
