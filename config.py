import os
from datetime import timedelta

class Config:
    # ============================================================
    #   Security
    # ============================================================
    SECRET_KEY = os.getenv("SECRET_KEY", "change-me")

    # ============================================================
    #   Database Logic
    #   الأولوية: متغير البيئة الصريح ← ثم الوضع المحلي ← ثم الافتراضي
    # ============================================================
    _ENV_DB_URI = (
        os.getenv("SQLALCHEMY_DATABASE_URI")
        or os.getenv("DATABASE_URL")
        or os.getenv("DATABASE_URL_INTERNAL")
        or os.getenv("POSTGRES_URL")
        or os.getenv("POSTGRESQL_URL")
    )

    IS_LOCAL = os.path.exists(".env.local")

    if _ENV_DB_URI:
        # متغير البيئة الصريح يفوز دائماً (يُستخدم في الاختبارات والإنتاج)
        SQLALCHEMY_DATABASE_URI = _ENV_DB_URI
    elif IS_LOCAL:
        BASE_DIR = os.path.abspath(os.path.dirname(__file__))
        INSTANCE_DIR = os.path.join(BASE_DIR, "instance")
        os.makedirs(INSTANCE_DIR, exist_ok=True)

        DB_PATH = os.path.join(INSTANCE_DIR, "dev.db")
        SQLALCHEMY_DATABASE_URI = f"sqlite:///{DB_PATH}"
    else:
        SQLALCHEMY_DATABASE_URI = "sqlite:///instance/dev.db"

    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # ============================================================
    #   SQLAlchemy Engine Options (Stability)
    # ============================================================
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        "pool_recycle": 280,
        "pool_size": 5,
        "max_overflow": 10,
    }

    # ============================================================
    #   Redis
    # ============================================================
    REDIS_URL = os.getenv("REDIS_URL")

    # ============================================================
    #   Email (SMTP) — يُقرأ من البيئة فقط، لا أسرار في الكود
    #   (انظر .env.example لقائمة المتغيرات)
    # ============================================================
    MAIL_SERVER = os.getenv("MAIL_SERVER", "smtp.gmail.com")
    MAIL_PORT = int(os.getenv("MAIL_PORT", "587"))
    MAIL_USE_TLS = os.getenv("MAIL_USE_TLS", "True").strip().lower() in ("1", "true", "yes")

    MAIL_USERNAME = os.getenv("MAIL_USERNAME", "")
    MAIL_PASSWORD = os.getenv("MAIL_PASSWORD", "")
    MAIL_DEFAULT_SENDER = os.getenv("MAIL_DEFAULT_SENDER") or os.getenv("MAIL_USERNAME", "")

    # ============================================================
    #   Session / Cookies
    # ============================================================
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.getenv("FLASK_ENV") == "production"

    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SECURE = os.getenv("FLASK_ENV") == "production"

    # 🔥 مدة الجلسة — تمنع الرجوع المفاجئ للّوغين
    PERMANENT_SESSION_LIFETIME = timedelta(hours=12)
    SESSION_PERMANENT = True

    # ============================================================
    #   Future SaaS (Tenant Support)
    # ============================================================
    TENANT_MODE = os.getenv("TENANT_MODE", "disabled")