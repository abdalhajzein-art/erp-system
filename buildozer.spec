[app]
title = ERP System
package.name = erp_system_app
package.domain = com.erp.system
# تأكد من تضمين ملف app.py هنا
source.include_exts = py,png,jpg,kv,atlas,html,css,js,sqlite,env,txt
source.dir = .
source.main = app.py
version = 1.0.0

requirements = python3,kivy,flask,flask-login,flask-sqlalchemy,flask-migrate,flask-mail,python-dotenv,sqlalchemy,requests

android.permissions = INTERNET,WRITE_EXTERNAL_STORAGE,READ_EXTERNAL_STORAGE
android.api = 33
android.minapi = 21
android.ndk = 25b
android.archs = arm64-v8a
android.accept_sdk_license = True

[buildozer]
log_level = 2
