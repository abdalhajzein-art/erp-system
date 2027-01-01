# -*- coding: utf-8 -*-
"""
تهيئة الاختبارات — تُنشئ تطبيقاً بقاعدة بيانات مؤقتة معزولة تماماً
"""
import os
import sys
import tempfile

# --- تجهيز البيئة قبل أي استيراد للتطبيق ---
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

_TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL")
if _TEST_DATABASE_URL:
    from sqlalchemy.engine import make_url

    _test_database = make_url(_TEST_DATABASE_URL)
    if _test_database.get_backend_name() == "postgresql" and not (
        _test_database.database or ""
    ).endswith("_test"):
        raise RuntimeError("TEST_DATABASE_URL must target a PostgreSQL database ending in '_test'")
    os.environ["SQLALCHEMY_DATABASE_URI"] = _TEST_DATABASE_URL
else:
    _TEST_DB_DIR = tempfile.mkdtemp(prefix="erp_tests_")
    os.environ["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{_TEST_DB_DIR}/test.db"
os.environ["FLASK_ENV"] = "testing"
os.environ["TENANT_MODE"] = "disabled"
os.environ.setdefault("SECRET_KEY", "test-secret-key-for-pytest-only")

import pytest

from app import create_app
from extensions import db as _db


# ============================================================
#   Fixtures
# ============================================================

@pytest.fixture(scope="session")
def app():
    """تطبيق واحد لكامل الجلسة (إنشاؤه مكلف — 518 مسار)"""
    return create_app()


@pytest.fixture()
def db(app):
    """قاعدة نظيفة لكل اختبار: إنشاء الجداول قبل، وحذفها بعد"""
    with app.app_context():
        _db.drop_all()
        _db.create_all()
        yield _db
        _db.session.rollback()
        _db.drop_all()


@pytest.fixture()
def client(app, db):
    """عميل اختبار HTTP مع قاعدة نظيفة"""
    return app.test_client()


# ============================================================
#   مصانع بيانات الاختبار
# ============================================================

def make_tenant(db, name="شركة الاختبار", currency="SYP"):
    from modules.tenants.models.tenant_model import Tenant
    t = Tenant(
        legal_name=name,
        display_name=name,
        entity_type="company",
        country="SY",
        currency=currency,
        business_model="تجارة عامة",
    )
    db.session.add(t)
    db.session.commit()
    return t


def make_warehouse(db, tenant_id, name="المستودع الرئيسي"):
    from modules.warehouses.models.warehouses_model import Warehouse
    w = Warehouse(name=name, tenant_id=tenant_id)
    db.session.add(w)
    db.session.commit()
    return w


def make_item(db, tenant_id, name="صنف تجريبي", code=None):
    from modules.items.models.items_model import Item
    code = code or f"ITM-{abs(hash(name)) % 100000}"
    it = Item(
        name=name,
        normalized_name=name,
        code=code,
        tenant_id=tenant_id,
    )
    db.session.add(it)
    db.session.commit()
    return it


def make_user(db, tenant_id, username="tester", role_name=None, permissions=()):
    """ينشئ مستخدماً مع دور اختياري وصلاحياته"""
    from werkzeug.security import generate_password_hash
    from rbac.models.users import User
    from rbac.models.roles import Role
    from rbac.models.permissions import Permission
    from rbac.models.rolepermissions import RolePermission
    from rbac.models.userroles import UserRole

    u = User(
        username=username,
        name=username,
        email=f"{username}@test.local",
        password_hash=generate_password_hash("Test#12345"),
        is_active=True,
        tenant_id=tenant_id,
    )
    db.session.add(u)
    db.session.flush()

    if role_name is not None:
        role = Role(name=role_name, tenant_id=tenant_id)
        db.session.add(role)
        db.session.flush()

        for perm_code in permissions:
            p = Permission.query.filter_by(code=perm_code).first()
            if not p:
                p = Permission(code=perm_code, name=perm_code)
                db.session.add(p)
                db.session.flush()
            db.session.add(RolePermission(role_id=role.id, permission_id=p.id))

        db.session.add(UserRole(user_id=u.id, role_id=role.id))

    db.session.commit()
    return u
