import os, sys
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(BASE_DIR)
sys.path.insert(0, BASE_DIR)

from modules.system_owner.services.system_owner_service import create_roles_for_tenant
from modules.tenants.models.tenant_model import Tenant
from extensions import db

def migrate_rbac():
    tenants = Tenant.query.all()
    for tenant in tenants:
        print(f"🔧 Updating RBAC for tenant: {tenant.name}")
        create_roles_for_tenant(tenant)
    db.session.commit()
    print("✅ RBAC migration completed.")