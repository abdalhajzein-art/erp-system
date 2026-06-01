from extensions import db
from datetime import datetime, timedelta
import secrets


class PasswordResetToken(db.Model):
    __tablename__ = "password_reset_tokens"

    id = db.Column(db.Integer, primary_key=True)

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    token = db.Column(
        db.String(128),
        unique=True,
        nullable=False,
        index=True
    )

    expires_at = db.Column(
        db.DateTime,
        nullable=False,
        index=True
    )

    used = db.Column(
        db.Boolean,
        default=False,
        index=True
    )

    user = db.relationship("User", backref="password_reset_tokens", lazy="joined")

    # ============================================================
    #   Generate Token
    # ============================================================

    @staticmethod
    def generate_token(user_id):
        """
        إنشاء رمز استعادة آمن جدًا.
        - token_urlsafe → مقاوم للهجمات
        - مدة صلاحية 15 دقيقة
        - إبطال كل التوكنات السابقة لنفس المستخدم
        """

        # إبطال كل التوكنات السابقة
        PasswordResetToken.invalidate_all(user_id)

        token = secrets.token_urlsafe(48)
        expires = datetime.utcnow() + timedelta(minutes=15)

        reset_token = PasswordResetToken(
            user_id=user_id,
            token=token,
            expires_at=expires
        )

        db.session.add(reset_token)
        db.session.commit()

        return token

    # ============================================================
    #   Helpers
    # ============================================================

    def is_valid(self):
        """تحقق شامل لصلاحية التوكن."""
        if self.used:
            return False

        if self.expires_at < datetime.utcnow():
            return False

        if getattr(self.user, "is_suspended", False):
            return False

        return True

    def mark_used(self):
        """تعليم التوكن كمستخدم."""
        self.used = True
        db.session.commit()

    @staticmethod
    def invalidate_all(user_id):
        """إبطال كل التوكنات السابقة لنفس المستخدم."""
        db.session.query(PasswordResetToken).filter_by(user_id=user_id, used=False).update(
            {"used": True}
        )
        db.session.commit()

    def rotate(self, minutes=15):
        """تجديد صلاحية التوكن (اختياري)."""
        self.expires_at = datetime.utcnow() + timedelta(minutes=minutes)
        db.session.commit()