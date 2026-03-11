from extensions import db
from datetime import datetime, timedelta
import secrets

class PasswordResetToken(db.Model):
    __tablename__ = "password_reset_tokens"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    token = db.Column(db.String(128), unique=True, nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False)
    used = db.Column(db.Boolean, default=False)

    user = db.relationship("User", backref="password_reset_tokens")

    @staticmethod
    def generate_token(user_id):
        token = secrets.token_urlsafe(48)  # رمز طويل وعشوائي
        expires = datetime.utcnow() + timedelta(minutes=15)

        reset_token = PasswordResetToken(
            user_id=user_id,
            token=token,
            expires_at=expires
        )

        db.session.add(reset_token)
        db.session.commit()

        return token