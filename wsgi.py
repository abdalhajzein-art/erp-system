# -*- coding: utf-8 -*-
"""
نقطة دخول الإنتاج (gunicorn / WSGI)

الاستخدام:
  gunicorn wsgi:app --bind 0.0.0.0:$PORT

عند الإقلاع:
  1. يضمن وجود مجلد قاعدة البيانات المحلية (إن لم تُضبط قاعدة خارجية)
  2. ينشئ الجداول إذا كانت القاعدة فارغة
  3. ينفّذ التهيئة التجريبية (scripts/bootstrap_demo) على القاعدة الفارغة
"""
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
os.chdir(BASE_DIR)

# --- قاعدة بيانات محلية افتراضية إذا لم تُضبط قاعدة خارجية ---
if not any(k in os.environ for k in (
    "SQLALCHEMY_DATABASE_URI", "DATABASE_URL", "DATABASE_URL_INTERNAL",
    "POSTGRES_URL", "POSTGRESQL_URL",
)):
    _instance = os.path.join(BASE_DIR, "instance")
    os.makedirs(_instance, exist_ok=True)

from app import create_app
from extensions import db

app = create_app()

with app.app_context():
    # إنشاء الجداول الناقصة (create_all آمنة للتنفيذ المتكرر)
    try:
        db.create_all()
    except Exception as e:
        print(f"⚠ تعذر إنشاء الجداول: {e}")

    # مزامنة الصلاحيات (idempotent — يضيف صلاحيات الوحدات الجديدة للقواعد القائمة)
    try:
        from rbac.utils.permission_map import sync_permissions_to_db
        sync_permissions_to_db()
    except Exception as e:
        print(f"⚠ تخطي مزامنة الصلاحيات: {e}")

    # تهيئة بيانات العرض التجريبية إذا لم يوجد أي مستخدم
    try:
        from scripts.bootstrap_demo import bootstrap_if_empty
        bootstrap_if_empty()
    except Exception as e:
        print(f"⚠ تخطي التهيئة التجريبية: {e}")
