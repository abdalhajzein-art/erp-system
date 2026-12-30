# -*- coding: utf-8 -*-
"""
أمان الجلسة: البصمة = المتصفح + رمز الجهاز، وعنوان IP لا يُنهي الجلسة.
(قبل الإصلاح كان تغيّر IP خلف موزّع الحمل يُسجّل خروج المستخدم برسالة اختطاف.)
"""
from datetime import datetime, timedelta

import pytest

from rbac.models.sessions import Session
from rbac.models.users import User
from tests.conftest import make_tenant, make_user


@pytest.fixture()
def session_row(db):
    tenant = make_tenant(db, name="شركة الجلسات")
    user = make_user(db, tenant.id, "sess_user", "Viewer", [])
    row = Session(
        user_id=user.id, tenant_id=tenant.id,
        ip_address="10.0.0.1", user_agent="Mozilla/5.0 (test)", device_token="dev-1",
        session_type="web", login_at=datetime.utcnow(), last_activity_at=datetime.utcnow(),
        last_rotation_at=datetime.utcnow(), expires_at=datetime.utcnow() + timedelta(days=7),
    )
    row.update_fingerprint()
    db.session.add(row)
    db.session.commit()
    return row


class TestSessionFingerprint:

    def test_same_device_and_agent_is_valid(self, session_row):
        assert session_row.validate_security("10.0.0.1", "Mozilla/5.0 (test)", "dev-1") is True
        assert session_row.hijack_detected is False

    def test_ip_change_does_not_terminate_session(self, session_row):
        """المستخدم انتقل من Wi-Fi إلى LTE أو عبر وكيل آخر — يجب أن تبقى الجلسة."""
        assert session_row.validate_security("203.0.113.9", "Mozilla/5.0 (test)", "dev-1") is True
        assert session_row.hijack_detected is False
        assert session_row.is_active is True

    def test_agent_change_is_hijack(self, session_row):
        assert session_row.validate_security("10.0.0.1", "curl/8.0", "dev-1") is False
        assert session_row.hijack_detected is True
        assert session_row.force_terminated is True

    def test_device_token_change_is_hijack(self, session_row):
        assert session_row.validate_security("10.0.0.1", "Mozilla/5.0 (test)", "dev-2") is False
        assert session_row.hijack_detected is True

    def test_legacy_three_part_fingerprint_is_accepted_and_upgraded(self, db, session_row):
        """الجلسات المنشأة قبل الإصلاح (بصمة تشمل IP) لا تُطرد بل تُحدَّث بصمتها."""
        import hashlib
        session_row.session_fingerprint = hashlib.sha256(b"10.0.0.1|Mozilla/5.0 (test)|dev-1").hexdigest()
        db.session.commit()
        assert session_row.validate_security("10.0.0.1", "Mozilla/5.0 (test)", "dev-1") is True
        assert session_row.session_fingerprint == hashlib.sha256(b"Mozilla/5.0 (test)|dev-1").hexdigest()

    def test_login_survives_client_ip_change(self, db):
        """المستخدم ينتقل بين الشبكات/الوكلاء: تغيّر remote_addr لا يُسجّل خروجه.
        يُنشئ تطبيقاً جديداً لأن نسخة الاختبار المشتركة تستخدم LoginManager من extensions
        (حماية معطّلة)، بينما الإنتاج ينشئ نسخته من app.py — ومع "strong" كان الطلب
        الثاني يُعيد التوجيه إلى تسجيل الدخول."""
        from app import create_app
        from extensions import db as _db
        fresh = create_app()
        fresh.testing = True
        with fresh.app_context():
            _db.drop_all()
            _db.create_all()
            tenant = make_tenant(_db, name="شركة الشبكات")
            make_user(_db, tenant.id, "roamer", "Viewer", ["permissions.view"])
        c = fresh.test_client()
        with fresh.test_request_context():
            from flask import url_for
            r = c.post(url_for("auth.login"), data={"identifier": "roamer", "password": "Test#12345"}, follow_redirects=False)
        assert r.status_code in (302, 303)
        first = c.get("/permissions/", environ_base={"REMOTE_ADDR": "10.0.0.1"})
        second = c.get("/permissions/", environ_base={"REMOTE_ADDR": "203.0.113.77"})
        assert first.status_code == 200 and second.status_code == 200

    def test_client_ip_prefers_forwarded_header(self, app):
        with app.test_request_context("/", headers={"X-Forwarded-For": "198.51.100.7, 10.0.0.2"}):
            from flask import request
            from rbac.utils.client_ip import client_ip
            request.environ["REMOTE_ADDR"] = "10.0.0.2"
            assert client_ip() == "198.51.100.7"
        with app.test_request_context("/", headers={"X-Real-IP": "203.0.113.4"}):
            from rbac.utils.client_ip import client_ip
            assert client_ip() == "203.0.113.4"
