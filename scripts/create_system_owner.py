# -*- coding: utf-8 -*-
"""
إنشاء/ترقية مالك النظام (System Owner)
البيانات تُقرأ من متغيرات البيئة — لا بيانات حساسة في الكود.

متغيرات البيئة:
  SYS_OWNER_USERNAME  (افتراضي: owner)
  SYS_OWNER_EMAIL     (مطلوب)
  SYS_OWNER_PASSWORD  (مطلوب)

الاستخدام:
  SYS_OWNER_EMAIL=x@y.com SYS_OWNER_PASSWORD='Str0ng!Pass' python scripts/create_system_owner.py
"""
import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(BASE_DIR)
sys.path.insert(0, BASE_DIR)

from app import create_app
from extensions import db
from rbac.models.users import User

OWNER_USERNAME = os.getenv("SYS_OWNER_USERNAME", "owner")
OWNER_EMAIL = os.getenv("SYS_OWNER_EMAIL")
OWNER_PASSWORD = os.getenv("SYS_OWNER_PASSWORD")

app = create_app()

with app.app_context():
    if not OWNER_EMAIL or not OWNER_PASSWORD:
        print("⚠ الرجاء تعيين SYS_OWNER_EMAIL و SYS_OWNER_PASSWORD في البيئة")
        sys.exit(1)

    user = User.query.filter_by(email=OWNER_EMAIL).first()

    if not user:
        user = User(
            username=OWNER_USERNAME,
            email=OWNER_EMAIL,
            is_active=True,
            is_owner=True,     # مالك النظام
            tenant_id=None     # لا ينتمي لأي شركة
        )
        user.set_password(OWNER_PASSWORD)
        db.session.add(user)
        db.session.commit()
        print(f"✔ SystemOwner created: {OWNER_EMAIL}")
    else:
        if not user.is_owner or user.tenant_id is not None:
            user.is_owner = True
            user.tenant_id = None
            db.session.commit()
            print(f"✔ Fixed: {OWNER_EMAIL} promoted to SystemOwner")
        else:
            print("ℹ SystemOwner already exists and is correct")
