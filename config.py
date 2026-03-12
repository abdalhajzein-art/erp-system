import os

class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "change-me")

    # -------------------------
    # Database (PostgreSQL on Render, SQLite on Termux)
    # -------------------------
    SQLALCHEMY_DATABASE_URI = (
        os.getenv("SQLALCHEMY_DATABASE_URI")
        or os.getenv("DATABASE_URL")
        or os.getenv("DATABASE_URL_INTERNAL")
        or os.getenv("POSTGRES_URL")
        or os.getenv("POSTGRESQL_URL")
        # Local fallback (Termux) — database stored safely inside HOME
        or "sqlite:////data/data/com.termux/files/home/db/database.db"
    )

    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # -------------------------
    # Redis (External)
    # -------------------------
    REDIS_URL = os.getenv("REDIS_URL")

    # -------------------------
    # Email (Environment-based)
    # -------------------------
    MAIL_SERVER = os.getenv("MAIL_SERVER", "smtp.gmail.com")
    MAIL_PORT = int(os.getenv("MAIL_PORT", 587))
    MAIL_USE_TLS = True
    MAIL_USERNAME = os.getenv("MAIL_USERNAME")
    MAIL_PASSWORD = os.getenv("MAIL_PASSWORD")
    MAIL_DEFAULT_SENDER = os.getenv("MAIL_DEFAULT_SENDER")