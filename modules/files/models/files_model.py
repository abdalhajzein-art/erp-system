from extensions import db
from datetime import datetime
import os

UPLOAD_ROOT = "uploads"

class File(db.Model):
    __tablename__ = "files"

    id = db.Column(db.Integer, primary_key=True)

    entity_type = db.Column(db.String(50), nullable=False)
    entity_id = db.Column(db.Integer, nullable=False)

    name = db.Column(db.String(255), nullable=False)
    path = db.Column(db.String(500), nullable=False)
    mimetype = db.Column(db.String(100))
    size = db.Column(db.Integer)

    tenant_id = db.Column(db.Integer, nullable=True)

    # 🔥 DateTime هو الحل الصحيح — SQLite يدعمه بدون مشاكل
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    @property
    def full_path(self):
        return os.path.join(
            UPLOAD_ROOT,
            self.entity_type,
            str(self.entity_id),
            self.path
        )

    def to_dict(self):
        return {
            "id": self.id,
            "entity_type": self.entity_type,
            "entity_id": self.entity_id,
            "name": self.name,
            "path": self.path,
            "mimetype": self.mimetype,
            "size": self.size,
            "created_at": self.created_at.strftime("%Y-%m-%d %H:%M"),
            "updated_at": self.updated_at.strftime("%Y-%m-%d %H:%M"),
            "url": f"/api/files/download/{self.id}"
        }