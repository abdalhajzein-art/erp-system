from extensions import db
from datetime import datetime

# ============================================================
# SYSTEM LOGS (عام)
# ============================================================
class Log(db.Model):
    __tablename__ = "logs"

    id = db.Column(db.Integer, primary_key=True)

    action = db.Column(db.String(255), nullable=False)

    # ربط صحيح مع المستخدم + اسم FK إلزامي لـ SQLite/Alembic
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", name="fk_logs_user_id"),
        nullable=True
    )
    user = db.relationship("User")

    details = db.Column(db.Text, nullable=True)

    # SaaS Layer
    tenant_id = db.Column(db.Integer, index=True)

    # timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )