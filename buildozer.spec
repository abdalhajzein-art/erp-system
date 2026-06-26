[app]
title = ERP System
package.name = erp_system_app
package.domain = com.erp.system
source.include_exts = py,png,jpg,kv,atlas,html,css,js,sqlite,env,txt
source.dir = .
version = 1.0.0

# المكتبات المطلوبة لمشروعك
requirements = python3,kivy,flask,flask-login,flask-sqlalchemy,flask-migrate,flask-mail,python-dotenv,sqlalchemy,requests

android.permissions = INTERNET,WRITE_EXTERNAL_STORAGE,READ_EXTERNAL_STORAGE
android.api = 33
android.minapi = 21
android.ndk = 25b
android.archs = arm64-v8a
android.accept_sdk_license = True

[buildozer]
log_level = 2
# هذا السطر يمنع Buildozer من محاولة تنزيل NDK/SDK تلقائياً
p4a.local_recipes = 
