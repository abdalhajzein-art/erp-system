import os
from datetime import timedelta


# ============================================================
#   مسارات أساسية (على مستوى الوحدة — لا تعتمد على الصنف)
# ============================================================
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
INSTANCE_DIR = os.path.join(BASE_DIR, "instance")


# درايفر Postgres المتاح (يحدد صيغة الرابط الصحيحة لـ SQLAlchemy)
def _detect_pg_scheme():
    try:
        import psycopg2  # noqa: F401
        return "postgresql+psycopg2://"
    except ImportError:
        pass
    try:
        import psycopg  # noqa: F401  (v3)
        return "postgresql+psycopg://"
    except ImportError:
        return None


_PG_SCHEME = _detect_pg_scheme()
_POSTGRES_DRIVER_OK = _PG_SCHEME is not None


def _normalize_uri(uri):
    """توحيد صيغة رابط قاعدة البيانات (Render يرسل postgres:// أحياناً)."""
    if not uri:
        return uri
    # SQLAlchemy 2.x لا يقبل postgres:// القديمة
    if uri.startswith("postgres://"):
        uri = (_PG_SCHEME or "postgresql://") + uri[len("postgres://"):]
    elif uri.startswith("postgresql://"):
        uri = (_PG_SCHEME or "postgresql://") + uri[len("postgresql://"):]
    return uri


def _sqlite_absolute(uri):
    """
    تحويل أي مسار SQLite نسبي إلى مسار مطلق داخل instance/
    (sqlite:///dev.db ← sqlite:////abs/path/instance/dev.db)
    🔧 إصلاح Render: المسار النسبي كان يسبب "unable to open database file"
    """
    if not uri or not uri.startswith("sqlite:///"):
        return uri
    path_part = uri[len("sqlite:///"):]
    if os.path.isabs(path_part):
        return uri  # sqlite:////abs/path — مطلق أصلاً
    os.makedirs(INSTANCE_DIR, exist_ok=True)
    return "sqlite:///" + os.path.join(INSTANCE_DIR, path_part)


class Config:
    # ============================================================
    #   Security
    # ============================================================
    SECRET_KEY = os.getenv("SECRET_KEY", "")
    _IS_PROD = os.getenv("FLASK_ENV", "").strip().lower() == "production"
    if not SECRET_KEY or SECRET_KEY == "change-me":
        if _IS_PROD:
            import secrets as _sec
            print("🚨 CRITICAL: SECRET_KEY غير مضبوط في الإنتاج! يُرجى ضبطه كمتغير بيئة فوريّاً.")
            SECRET_KEY = os.getenv("SECRET_KEY_FALLBACK") or _sec.token_hex(32)
        else:
            SECRET_KEY = "dev-only-insecure-key-do-not-use-in-prod"
            print("⚠ تحذير أمني: SECRET_KEY غير مضبوط — يُستخدم مفتاح تطوير مؤقت (لا يُستخدم في الإنتاج)")

    # CSRF Protection (built-in, zero external dependency)
    CSRF_ENABLED = os.getenv("CSRF_ENABLED", "1").strip().lower() not in ("0", "false", "no")

    # TESTING: FLASK_ENV=testing (tests/conftest.py) must map to Flask's TESTING
    # flag — the built-in CSRF guard (app.py) exempts TESTING runs. Without this
    # wiring the suite's bare POSTs answer 403 and 14 regression tests go red.
    # Production and development keep CSRF fully active.
    TESTING = os.getenv("FLASK_ENV", "").strip().lower() == "testing"

    # ============================================================
    #   Database Logic
    #   الأولوية: متغير البيئة الصريح ← ثم SQLite محلي بمسار مطلق
    # ============================================================
    _ENV_DB_URI = (
        os.getenv("SQLALCHEMY_DATABASE_URI")
        or os.getenv("DATABASE_URL")
        or os.getenv("DATABASE_URL_INTERNAL")
        or os.getenv("POSTGRES_URL")
        or os.getenv("POSTGRESQL_URL")
    )

    if _ENV_DB_URI:
        _ENV_DB_URI = _normalize_uri(_ENV_DB_URI)

        # حماية: رابط Postgres بدون درايفر مثبَّت ← تراجع آمن إلى SQLite
        if _ENV_DB_URI.startswith("postgresql") and not _POSTGRES_DRIVER_OK:
            print("⚠ رابط Postgres موجود لكن psycopg2 غير مثبَّت — سيتم استخدام SQLite المحلية")
            os.makedirs(INSTANCE_DIR, exist_ok=True)
            SQLALCHEMY_DATABASE_URI = f"sqlite:///{os.path.join(INSTANCE_DIR, 'dev.db')}"
        else:
            # مسار SQLite نسبي من البيئة ← يُحوَّل لمسار مطلق
            SQLALCHEMY_DATABASE_URI = _sqlite_absolute(_ENV_DB_URI)
    else:
        # لا متغير بيئة ← SQLite محلي بمسار مطلق (يعمل محلياً وعلى Render)
        os.makedirs(INSTANCE_DIR, exist_ok=True)
        SQLALCHEMY_DATABASE_URI = f"sqlite:///{os.path.join(INSTANCE_DIR, 'dev.db')}"

    # حماية: رابط غير قابل للتحليل من SQLAlchemy ← تراجع آمن مع رسالة واضحة
    # (منصات مثل Render قد تحقن DATABASE_URL بصيغ غير متوقعة)
    try:
        from sqlalchemy.engine import make_url
        make_url(SQLALCHEMY_DATABASE_URI)
    except Exception:
        print(f"⚠ متغير قاعدة البيانات المضبوط غير قابل للتحليل — التراجع إلى SQLite المحلية")
        os.makedirs(INSTANCE_DIR, exist_ok=True)
        SQLALCHEMY_DATABASE_URI = f"sqlite:///{os.path.join(INSTANCE_DIR, 'dev.db')}"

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
