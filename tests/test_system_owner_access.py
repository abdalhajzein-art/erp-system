# -*- coding: utf-8 -*-
"""
اختبارات وصول مالك النظام (System Owner) والأدوار والصلاحيات داخل الشركة.

تتحقق من:
1) مالك النظام بعلم is_owner يدخل منطقته بأي بريد (وليس بريداً مقسياً بالكود).
2) توجيه الدخول الذكي: المالك يذهب إلى /system-owner/companies مباشرة.
3) غير المالك (حتى بصلاحيات كثيرة) يُحجب عن منطقة المالك بـ 403.
4) صفحات إدارة الأدوار والصلاحيات تعمل لمن يملك صلاحياتها.
5) دورة كاملة: المالك يدخل شركة موجودة (انتحال مالكها) ويتحكم بها ثم يعود.
"""
from werkzeug.security import generate_password_hash

from tests.conftest import make_tenant, make_user

OWNER_PASSWORD = "Owner#Strong123"


def make_system_owner(db, email="my.owner@any-domain.io", username="sys_owner"):
    """مالك نظام بعلم is_owner — بلا أي بريد مقسى"""
    from rbac.models.users import User

    u = User(
        username=username,
        name="مالك النظام",
        email=email,
        password_hash=generate_password_hash(OWNER_PASSWORD),
        is_active=True,
        is_owner=True,
        tenant_id=None,
    )
    db.session.add(u)
    db.session.commit()
    return u


def login(client, identifier, password):
    return client.post(
        "/auth/login",
        data={"identifier": identifier, "password": password},
        follow_redirects=False,
    )


# ============================================================
# 1) المالك يدخل منطقته بأي بريد
# ============================================================

class TestSystemOwnerAccess:

    def test_owner_login_redirects_to_companies(self, app, db, client):
        make_system_owner(db)
        r = login(client, "my.owner@any-domain.io", OWNER_PASSWORD)
        assert r.status_code == 302
        assert r.headers["Location"].endswith("/system-owner/companies")

    def test_owner_pages_return_200_with_any_email(self, app, db, client):
        make_system_owner(db)
        login(client, "my.owner@any-domain.io", OWNER_PASSWORD)

        for path in ("/system-owner/dashboard", "/system-owner/companies",
                     "/system-owner/companies/create"):
            resp = client.get(path)
            assert resp.status_code == 200, f"{path} => {resp.status_code}"

    def test_owner_sidebar_shows_owner_area(self, app, db, client):
        make_system_owner(db)
        login(client, "my.owner@any-domain.io", OWNER_PASSWORD)

        resp = client.get("/system-owner/companies")
        assert resp.status_code == 200
        # القسم الجديد بالشريط الجانبي (بعلم is_owner لا ببريد مقسى)
        assert "منطقة مالك النظام".encode() in resp.data

    def test_regular_user_blocked_from_owner_area(self, app, db, client):
        t = make_tenant(db)
        make_user(db, t.id, username="poweruser", role_name="Manager",
                  permissions=("dashboard.view", "users.view",
                               "roles.view", "permissions.view"))
        login(client, "poweruser@test.local", "Test#12345")

        for path in ("/system-owner/dashboard", "/system-owner/companies"):
            resp = client.get(path)
            assert resp.status_code == 403, f"{path} => {resp.status_code}"

    def test_anonymous_redirected_to_login(self, app, db, client):
        r = client.get("/system-owner/companies", follow_redirects=False)
        assert r.status_code == 302
        assert "/auth/login" in r.headers["Location"]


# ============================================================
# 2) صفحات الأدوار والصلاحيات داخل الشركة
# ============================================================

class TestCompanyRbacPages:

    RBAC_PERMS = ("users.view", "roles.view", "roles.create",
                  "permissions.view", "userroles.view", "userroles.add",
                  "rolepermissions.view", "rolepermissions.assign")

    def _company_owner(self, db):
        t = make_tenant(db)
        u = make_user(db, t.id, username="compowner", role_name="Owner",
                       permissions=self.RBAC_PERMS)
        return t, u

    def test_rbac_management_pages_reachable(self, app, db, client):
        t, u = self._company_owner(db)
        login(client, u.email, "Test#12345")

        for path in ("/roles/", "/permissions/", "/userroles/", "/rolepermissions/"):
            resp = client.get(path)
            assert resp.status_code == 200, f"{path} => {resp.status_code}"

    def test_sidebar_shows_rbac_submenu(self, app, db, client):
        t, u = self._company_owner(db)
        login(client, u.email, "Test#12345")

        resp = client.get("/users/")
        assert resp.status_code == 200
        assert "الأدوار والصلاحيات".encode() in resp.data

        client.get("/lang/en")
        english_resp = client.get("/users/")
        assert english_resp.status_code == 200
        assert b"Roles &amp; Permissions" in english_resp.data
        assert b'<html lang="en" dir="ltr">' in english_resp.data

    def test_rbac_pages_hidden_without_permission(self, app, db, client):
        t = make_tenant(db)
        make_user(db, t.id, username="salesrep", role_name="Sales Officer",
                  permissions=("sales_orders.view",))
        login(client, "salesrep@test.local", "Test#12345")

        # القائمة لا تظهر له أصلاً
        resp = client.get("/users/")  # لا يملك users.view => 403
        assert resp.status_code == 403

        # والصفحات نفسها محجوبة بصلاحياتها (المسار الأساسي بالسلاش)
        for path in ("/roles/", "/permissions/", "/userroles/", "/rolepermissions/"):
            resp = client.get(path)
            assert resp.status_code == 403, f"{path} => {resp.status_code}"


# ============================================================
# 3) دورة مالك النظام الكاملة: دخول شركة والتحكم بها والعودة
# ============================================================

class TestOwnerEntersAndControlsCompany:

    def test_full_impersonation_cycle(self, app, db, client):
        # مالك النظام + شركة بمالكها (دور Owner)
        make_system_owner(db)
        t = make_tenant(db, name="شركة الانتحال")
        comp_owner = make_user(db, t.id, username="compowner", role_name="Owner",
                               permissions=("dashboard.view", "users.view"))

        # 1) دخول مالك النظام
        r = login(client, "my.owner@any-domain.io", OWNER_PASSWORD)
        assert r.status_code == 302

        # 2) دخول الشركة كمالكها (انتحال)
        r = client.get(f"/system-owner/companies/{t.id}/enter",
                       follow_redirects=False)
        assert r.status_code == 302
        assert r.headers["Location"].endswith("/dashboard")

        # 3) بعد الدخول: داخل الشركة بجلسة مالكها
        r = client.get("/dashboard", follow_redirects=True)
        assert r.status_code == 200
        # شريط الانتحال يعرض اسم الشركة
        assert "شركة الانتحال".encode() in r.data

        # 4) العودة إلى منطقة مالك النظام
        r = client.get("/system-owner/exit-impersonation",
                       follow_redirects=False)
        assert r.status_code == 302
        assert r.headers["Location"].endswith("/system-owner/companies")

        # 5) بعد العودة: واجهات المالك متاحة مجدداً
        r = client.get("/system-owner/companies")
        assert r.status_code == 200

    def test_impersonated_user_requesting_owner_area_gets_exit_redirect(self, app, db, client):
        """داخل شركة بانتحال: طلب منطقة المالك يوجّه للخروج من الانتحال (لا 403 قاتل)"""
        make_system_owner(db)
        t = make_tenant(db, name="شركة محجوبة")
        make_user(db, t.id, username="compowner", role_name="Owner",
                  permissions=("dashboard.view",))

        login(client, "my.owner@any-domain.io", OWNER_PASSWORD)
        client.get(f"/system-owner/companies/{t.id}/enter")

        # الآن الجلسة بانتحال: طلب منطقة المالك → إعادة توجيه للخروج
        r = client.get("/system-owner/companies", follow_redirects=False)
        assert r.status_code == 302
        assert "exit-impersonation" in r.headers["Location"]


# ============================================================
# 4) إصلاحات «حيثيات الأمور»: شركة بلا مالك + زر دخول المستخدمين
# ============================================================

class TestEnterCompanyWithoutOwner:

    def test_enter_company_without_owner_user_auto_provisions(self, app, db, client):
        """الخلل المُبلَّغ عنه: شركة بلا أي مستخدم بدور Owner — الدخول كان يفشل
        برسالة «لا يوجد Owner لهذه الشركة». الآن: يُنشَأ دور Owner ويُسند
        لأفضل مستخدم قائم (مدير عام أولاً) فينجح الدخول."""
        from rbac.models.roles import Role
        from rbac.models.userroles import UserRole
        from rbac.models.users import User

        make_system_owner(db)
        t = make_tenant(db, name="شركة بلا مالك")
        # مستخدم مدير عام فقط — لا دور Owner ولا أي مالك
        make_user(db, t.id, username="gm_user", role_name="مدير عام",
                  permissions=("dashboard.view",))

        login(client, "my.owner@any-domain.io", OWNER_PASSWORD)
        r = client.get(f"/system-owner/companies/{t.id}/enter",
                       follow_redirects=False)
        assert r.status_code == 302
        assert r.headers["Location"].endswith("/dashboard")

        # دور Owner أُنشئ للمستأجر وأُسند للمستخدم القائم
        owner_role = Role.query.filter_by(name="Owner", tenant_id=t.id).first()
        assert owner_role is not None
        assert UserRole.query.filter_by(
            user_id=User.query.filter_by(username="gm_user").first().id,
            role_id=owner_role.id).first() is not None

    def test_enter_company_with_zero_users_creates_owner(self, app, db, client):
        """شركة بلا أي مستخدمين على الإطلاق: يُنشأ مالك جديد ويُدخل إليها."""
        make_system_owner(db)
        t = make_tenant(db, name="شركة فارغة تماماً")

        login(client, "my.owner@any-domain.io", OWNER_PASSWORD)
        r = client.get(f"/system-owner/companies/{t.id}/enter",
                       follow_redirects=False)
        assert r.status_code == 302
        assert r.headers["Location"].endswith("/dashboard")

    def test_companies_page_has_users_modal_markup(self, app, db, client):
        """الخلل المُبلَّغ عنه: زر «دخول كـ مستخدم» كان ميتاً لأن نافذة
        users-modal غير موجودة بالقالب (خطأ JS صامت)."""
        make_system_owner(db)
        make_tenant(db, name="شركة النافذة")

        login(client, "my.owner@any-domain.io", OWNER_PASSWORD)
        r = client.get("/system-owner/companies")
        assert r.status_code == 200
        html = r.data.decode()
        assert 'id="users-modal"' in html
        assert 'id="users-list"' in html


class TestCompanyOwnerIsNotSystemOwner:

    def test_builder_finalize_owner_has_no_system_owner_flag(self, app, db, client):
        """الخلل المعماري: منشئ الشركات كان يعطي مالك الشركة علم is_owner
        (مالك منصة!) فيصبح كل مالكي الشركات مالكَ منصة. الآن: False حصراً."""
        from rbac.models.users import User
        from rbac.models.roles import Role
        from rbac.models.userroles import UserRole

        make_system_owner(db)
        login(client, "my.owner@any-domain.io", OWNER_PASSWORD)

        r = client.post("/system-owner/api/company_builder/finalize", json={
            "display_name": "شركة الباني",
            "owner_email": "builder-owner@test.local",
            "owner_password": "Builder#12345",
            "sector": "retail",
            "capabilities": ["inventory"],
        })
        assert r.status_code == 200
        tid = r.get_json()["tenant_id"]

        u = User.query.filter_by(email="builder-owner@test.local").first()
        assert u is not None
        assert u.is_owner is False            # مالك شركة، لا مالك منصة
        owner_role = Role.query.filter_by(name="Owner", tenant_id=tid).first()
        assert owner_role is not None
        assert UserRole.query.filter_by(user_id=u.id, role_id=owner_role.id).first()

    def test_classic_create_company_form_no_longer_500(self, app, db, client):
        """المسار POST /companies/create كان يستورد دالة create_company غير
        الموجودة فينسهار 500 — الآن دالة حقيقية بالخدمة."""
        from rbac.models.users import User

        make_system_owner(db)
        login(client, "my.owner@any-domain.io", OWNER_PASSWORD)

        r = client.post("/system-owner/companies/create", data={
            "legal_name": "شركة النموذج الكلاسيكي",
            "display_name": "الكلاسيكية",
            "owner_email": "classic-owner@test.local",
            "owner_password": "Classic#12345",
        }, follow_redirects=False)
        assert r.status_code == 302

        u = User.query.filter_by(email="classic-owner@test.local").first()
        assert u is not None and u.is_owner is False
