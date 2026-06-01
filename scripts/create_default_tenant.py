import os, sys
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(BASE_DIR)
sys.path.insert(0, BASE_DIR)

from app import app
from extensions import db
from modules.tenants.models.tenant_model import Tenant

DEFAULT_TENANT_NAME = "Default Company"

with app.app_context():
    tenant = Tenant.query.filter_by(name=DEFAULT_TENANT_NAME).first()

    if not tenant:
        tenant = Tenant(name=DEFAULT_TENANT_NAME)
        db.session.add(tenant)
        db.session.commit()
        print(f"✔ Created default tenant: {DEFAULT_TENANT_NAME}")
    else:
        print(f"ℹ Default tenant already exists: {DEFAULT_TENANT_NAME}")