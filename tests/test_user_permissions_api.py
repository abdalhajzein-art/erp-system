# -*- coding: utf-8 -*-
"""
اختبارات API صلاحيات المستخدم (مودال «إدارة المستخدم»)
---------------------------------------------------------
تغطي المسار الحقيقي الذي كان بلا اختبارات: POST /api/user-permissions/<id>/set
و GET /api/user-permissions/full/<id> و POST .../reset — وخصوصاً حارس الشركة.
"""
import pytest

from rbac.models.permissions import Permission
from rbac.models.user_permission_overrides import UserPermissionOverride
from tests.conftest import make_tenant, make_user


@pytest.fixture()
def scene(db):
    """شركتان: مدير في أ، موظفان (واحد في كل شركة)."""
    a = make_tenant(db, name="شركة أ")
    b = make_tenant(db, name="شركة ب")
    for code in ("customers.view", "customers.add", "sales.view", "sales.delete", "permissions.assign", "permissions.view"):
        if not Permission.query.filter_by(code=code).first():
            db.session.add(Permission(code=code, name=code, arabic_name=code))
    db.session.commit()

    admin_a = make_user(db, a.id, "adminA", "Admin", ["permissions.assign", "permissions.view"])
    emp_a = make_user(db, a.id, "empA", "Clerk", ["customers.view"])
    emp_b = make_user(db, b.id, "empB", "ClerkB", ["customers.view"])
    return {"a": a, "b": b, "admin_a": admin_a, "emp_a": emp_a, "emp_b": emp_b}


def login(client, app, username):
    with app.test_request_context():
        from flask import url_for
        url = url_for("auth.login")
    r = client.post(url, data={"identifier": username, "password": "Test#12345"}, follow_redirects=False)
    assert r.status_code in (302, 303)
    return r


class TestUserPermissionsApi:

    def test_grant_exception_adds_permission_not_in_role(self, scene, app, client):
        login(client, app, "adminA")
        r = client.post(f"/api/user-permissions/{scene['emp_a'].id}/set",
                        json={"permission_code": "sales.view", "allow": True})
        assert r.status_code == 200
        body = r.get_json()
        assert body["ok"] and body["action"] == "granted" and body["effective"] is True
        assert body["overrides"]["added"] == ["sales.view"]
        assert UserPermissionOverride.query.filter_by(user_id=scene["emp_a"].id).count() == 1

    def test_deny_exception_removes_role_permission(self, scene, app, client):
        login(client, app, "adminA")
        r = client.post(f"/api/user-permissions/{scene['emp_a'].id}/set",
                        json={"permission_code": "customers.view", "allow": False})
        assert r.status_code == 200 and r.get_json()["action"] == "denied"
        full = client.get(f"/api/user-permissions/full/{scene['emp_a'].id}").get_json()
        assert "customers.view" not in full["effective_permissions"]
        assert "customers.view" in full["inherited_permissions"]
        assert full["overrides"]["removed"] == ["customers.view"]

    def test_redundant_override_is_not_stored(self, scene, app, client):
        """منح صلاحية يمنحها الدور أصلاً = لا استثناء (يمنع تراكم "ديون الاستثناءات")."""
        login(client, app, "adminA")
        r = client.post(f"/api/user-permissions/{scene['emp_a'].id}/set",
                        json={"permission_code": "customers.view", "allow": True})
        assert r.status_code == 200 and r.get_json()["action"] == "cleared"
        assert UserPermissionOverride.query.filter_by(user_id=scene["emp_a"].id).count() == 0

    def test_toggling_back_clears_exception(self, scene, app, client):
        login(client, app, "adminA")
        uid = scene["emp_a"].id
        client.post(f"/api/user-permissions/{uid}/set", json={"permission_code": "sales.view", "allow": True})
        r = client.post(f"/api/user-permissions/{uid}/set", json={"permission_code": "sales.view", "allow": False})
        # الدور لا يمنح sales.view أصلاً → منعها أيضاً "موروث" → يُحذف الاستثناء
        assert r.get_json()["action"] == "cleared"
        assert UserPermissionOverride.query.filter_by(user_id=uid).count() == 0

    def test_cross_company_change_is_forbidden(self, scene, app, client):
        """مدير شركة أ لا يعدّل صلاحيات موظف في شركة ب (كان مسموحاً قبل الإصلاح)."""
        login(client, app, "adminA")
        r = client.post(f"/api/user-permissions/{scene['emp_b'].id}/set",
                        json={"permission_code": "sales.delete", "allow": True})
        assert r.status_code == 403
        assert UserPermissionOverride.query.filter_by(user_id=scene["emp_b"].id).count() == 0
        # ولا يطّلع على صلاحياته ولا يعيد ضبطها
        assert client.get(f"/api/user-permissions/full/{scene['emp_b'].id}").status_code == 403
        assert client.post(f"/api/user-permissions/{scene['emp_b'].id}/reset").status_code == 403

    def test_reset_removes_all_exceptions(self, scene, app, client):
        login(client, app, "adminA")
        uid = scene["emp_a"].id
        client.post(f"/api/user-permissions/{uid}/set", json={"permission_code": "sales.view", "allow": True})
        client.post(f"/api/user-permissions/{uid}/set", json={"permission_code": "customers.view", "allow": False})
        r = client.post(f"/api/user-permissions/{uid}/reset")
        assert r.status_code == 200 and r.get_json()["removed"] == 2
        assert UserPermissionOverride.query.filter_by(user_id=uid).count() == 0

    def test_sensitive_permission_cannot_be_overridden(self, scene, app, client, db):
        login(client, app, "adminA")
        p = Permission.query.filter_by(code="sales.view").first()
        p.sensitive = True
        db.session.commit()
        r = client.post(f"/api/user-permissions/{scene['emp_a'].id}/set",
                        json={"permission_code": "sales.view", "allow": True})
        assert r.status_code == 403

    def test_invalid_payload_rejected(self, scene, app, client):
        login(client, app, "adminA")
        uid = scene["emp_a"].id
        assert client.post(f"/api/user-permissions/{uid}/set", json={"permission_code": "sales.view"}).status_code == 400
        assert client.post(f"/api/user-permissions/{uid}/set", json={"permission_code": "sales.view", "allow": "yes"}).status_code == 400
        assert client.post(f"/api/user-permissions/{uid}/set", json={"permission_code": "nope.x", "allow": True}).status_code == 404

    def test_full_payload_shape(self, scene, app, client):
        login(client, app, "adminA")
        full = client.get(f"/api/user-permissions/full/{scene['emp_a'].id}").get_json()
        assert full["ok"] and full["user"]["name"]
        assert full["inherited_permissions"] == ["customers.view"]
        assert full["effective_permissions"] == ["customers.view"]
        assert full["overrides"] == {"added": [], "removed": []}
        assert all("code" in p and "arabic_name" in p for p in full["all_permissions"])

    def test_requires_permission(self, scene, app, client):
        login(client, app, "empA")  # بلا permissions.assign
        r = client.post(f"/api/user-permissions/{scene['emp_a'].id}/set",
                        json={"permission_code": "sales.view", "allow": True})
        assert r.status_code == 403
