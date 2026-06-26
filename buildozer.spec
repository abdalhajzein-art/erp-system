[app]
title = ERP System
package.name = erp_system_app
package.domain = com.erp.system

# إعدادات المصدر
source.include_exts = py,png,jpg,kv,atlas,html,css,js,sqlite,env,txt
source.dir = .
source.main = app.py
version = 1.0.0

# المتطلبات (تأكد أن كل المكتبات موجودة هنا)
requirements = python3,kivy,flask,flask-login,flask-sqlalchemy,flask-migrate,flask-mail,python-dotenv,sqlalchemy,requests

# إعدادات أندرويد
android.permissions = INTERNET,WRITE_EXTERNAL_STORAGE,READ_EXTERNAL_STORAGE
android.api = 33
android.minapi = 21
android.ndk = 25b

# التعديل الأهم هنا: دعم كل الهواتف (64-بت و 32-بت)
android.archs = arm64-v8a, armeabi-v7a

android.accept_sdk_license = True

# إعدادات إضافية لتحسين الاستقرار
android.wakelock = True
# إذا واجهت مشاكل مستقبلاً في تثبيت الـ APK، جرب إضافة السطر التالي:
# android.allow_backup = True

[buildozer]
log_level = 2
# هذا يمنع بقاء الملفات المؤقتة القديمة التي قد تسبب مشاكل
# قم بإزالته إذا أردت تسريع البناء مستقبلاً
warn_on_root = 1
