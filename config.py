import os

class Config:
    BASE_DIR = os.path.abspath(os.path.dirname(__file__))
    INSTANCE_DIR = os.path.join(BASE_DIR, "instance")

    # تأكد أن مجلد instance موجود
    if not os.path.exists(INSTANCE_DIR):
        os.makedirs(INSTANCE_DIR)

    DB_PATH = os.path.join(INSTANCE_DIR, "erp.db")
    SQLALCHEMY_DATABASE_URI = "sqlite:///" + DB_PATH

    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SECRET_KEY = "super-secret-key-change-me"
    AUTO_MIGRATE = True

    # إعدادات الإيميل عبر Outlook SMTP
    MAIL_SERVER = "smtp.gmail.com"
    MAIL_PORT = 587
    MAIL_USE_TLS = True
    MAIL_USERNAME = "Abd.alhajzein@gmail.com"
    MAIL_PASSWORD = "ipwnplpacezehnac"
    MAIL_DEFAULT_SENDER = "Abd.alhajzein@gmail.com"