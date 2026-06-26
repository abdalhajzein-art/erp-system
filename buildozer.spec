[app]
# عنوان التطبيق واسمه البرمجي
title = ERP System
package.name = erp_system_app
package.domain = com.erp.system

# الملف الرئيسي
source.include_exts = py,png,jpg,kv,atlas,html,css,js,sqlite,env,txt
source.dir = .

# الإصدار والأيقونة
version = 1.0.0
# requirements التي حددناها سابقاً
requirements = python3,kivy,flask==2.3.3,flask-login==0.6.3,flask-sqlalchemy==3.0.5,flask-migrate==4.0.4,flask-mail,python-dotenv,babel,blinker,click,defusedxml,et-xmlfile,fonttools,itsdangerous,jinja2,markupsafe,openpyxl,packaging,pillow,six,werkzeug,xlsx2html,requests,sqlalchemy

# إعدادات الأندرويد
android.permissions = INTERNET,WRITE_EXTERNAL_STORAGE,READ_EXTERNAL_STORAGE
android.api = 33
android.minapi = 21
android.ndk = 25b
android.archs = arm64-v8a

# وضع ملء الشاشة للتطبيق
fullscreen = 0

[buildozer]
# إعدادات البناء (لـ GitHub Actions نفضل وضعها 2)
log_level = 2
warn_on_root = 1
