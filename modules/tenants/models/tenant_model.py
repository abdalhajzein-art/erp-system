from extensions import db
from datetime import datetime
from flask import session
from flask_login import current_user
from sqlalchemy.ext.mutable import MutableDict


class Tenant(db.Model):
    __tablename__ = "tenants"

    id = db.Column(db.Integer, primary_key=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # -----------------------------------
    # 1) الهوية القانونية
    # -----------------------------------
    legal_name = db.Column(db.String(255), nullable=False)
    display_name = db.Column(db.String(255), nullable=False)
    entity_type = db.Column(db.String(120), nullable=False)
    country = db.Column(db.String(10), nullable=False)
    currency = db.Column(db.String(10), nullable=False)
    tax_id = db.Column(db.String(120))

    # -----------------------------------
    # 2) DNA الحر
    # -----------------------------------
    business_description = db.Column(db.Text, nullable=False)
    business_path = db.Column(db.String(500))
    business_model = db.Column(db.String(255), nullable=False)

    # -----------------------------------
    # 2.1) DNA الذكي
    # -----------------------------------
    sector = db.Column(db.String(120))
    sub_sector = db.Column(db.String(120))

    dna_json = db.Column(db.JSON)
    ui_schema = db.Column(db.JSON)

    billing_model = db.Column(db.String(120))
    inventory_type = db.Column(db.String(120))
    customer_types = db.Column(db.JSON)

    # -----------------------------------
    # 3) أعلام تشغيلية
    # -----------------------------------
    has_inventory = db.Column(db.Boolean, default=False)
    has_services = db.Column(db.Boolean, default=False)
    needs_pos = db.Column(db.Boolean, default=False)
    needs_crm = db.Column(db.Boolean, default=False)
    needs_hr = db.Column(db.Boolean, default=False)

    # -----------------------------------
    # 4) إعدادات ديناميكية
    # -----------------------------------
    settings_json = db.Column(MutableDict.as_mutable(db.JSON))

    # ============================================================
    # CURRENT TENANT RESOLUTION
    # ============================================================
    @staticmethod
    def get_current():
        tenant_id = session.get("current_tenant_id")
        if tenant_id:
            tenant = Tenant.query.get(tenant_id)
            if tenant:
                return tenant

        if current_user and current_user.is_authenticated:
            if getattr(current_user, "tenant_id", None):
                tenant = Tenant.query.get(current_user.tenant_id)
                if tenant:
                    return tenant

        return None

    # ============================================================
    # SETTINGS HELPERS
    # ============================================================
    def get_settings(self):
        return self.settings_json or {}

    def update_settings(self, **kwargs):
        # نضمن أن settings_json هو MutableDict
        if self.settings_json is None:
            self.settings_json = MutableDict({})

        # ندمج المفاتيح الجديدة بدون حذف القديمة
        for key, value in kwargs.items():
            self.settings_json[key] = value

        db.session.commit()