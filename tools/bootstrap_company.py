# ============================================================
#   BOOTSTRAP COMPANY — FULL TENANT CLEANUP VERSION
# ============================================================

from extensions import db
from datetime import datetime

from app import create_app
app = create_app()

# ============================================================
#   Imports
# ============================================================

from modules.items.models.items_model import Item, ItemUnit
from modules.inventory.services.core.operations_coordinator import OperationsCoordinator
from modules.inventory.models.inventory_model import InventoryItem
from modules.inventory.models.stock_movement_model import StockMovement
from modules.inventory.models.stock_transfer_model import StockTransfer
from modules.warehouses.models.warehouses_model import Warehouse
from modules.customers.models.customers_model import Customer
from modules.suppliers.models.suppliers_model import Supplier

TENANT_ID = 1   # شركة عبد

# ============================================================
#   Helpers
# ============================================================

def normalize(name):
    return name.strip().lower().replace(" ", "-")

def generate_code(index):
    return f"ITM-{index:04d}"

# ============================================================
#   FULL TENANT CLEANUP
# ============================================================

def cleanup_tenant_data():
    print("🧹 تنظيف بيانات الشركة بالكامل…")

    # ترتيب الحذف مهم بسبب العلاقات

    # 1) الحركات المخزنية
    StockMovement.query.filter_by(tenant_id=TENANT_ID).delete(synchronize_session=False)

    # 2) التحويلات
    StockTransfer.query.filter_by(tenant_id=TENANT_ID).delete(synchronize_session=False)

    # 3) المخزون
    InventoryItem.query.filter_by(tenant_id=TENANT_ID).delete(synchronize_session=False)

    # 4) وحدات القياس
    ItemUnit.query.filter_by(tenant_id=TENANT_ID).delete(synchronize_session=False)

    # 5) الأصناف
    Item.query.filter_by(tenant_id=TENANT_ID).delete(synchronize_session=False)

    # 6) المستودعات
    Warehouse.query.filter_by(tenant_id=TENANT_ID).delete(synchronize_session=False)

    # 7) الموردين
    Supplier.query.filter_by(tenant_id=TENANT_ID).delete(synchronize_session=False)

    # 8) العملاء
    Customer.query.filter_by(tenant_id=TENANT_ID).delete(synchronize_session=False)

    db.session.commit()
    print("✔ تم تنظيف بيانات الشركة بالكامل")

# ============================================================
#   Bootstrap Logic
# ============================================================

def bootstrap_company():

    print("🚀 بدء تهيئة الشركة…")

    # 0) تنظيف كامل قبل أي شيء
    cleanup_tenant_data()

    # -----------------------------
    # 1) المستودع الرئيسي
    # -----------------------------
    wh = Warehouse(
        name="المستودع الرئيسي",
        location=None,
        notes=None,
        tenant_id=TENANT_ID
    )
    db.session.add(wh)
    db.session.commit()

    print("✔ المستودع الرئيسي جاهز")

    # -----------------------------
    # 2) المورد الافتراضي
    # -----------------------------
    supplier = Supplier(
        name="المورد الافتراضي",
        company=None,
        phone=None,
        email=None,
        address=None,
        tax_number=None,
        notes=None,
        tenant_id=TENANT_ID
    )
    db.session.add(supplier)
    db.session.commit()

    print("✔ المورد الافتراضي جاهز")

    # -----------------------------
    # 3) العميل الافتراضي
    # -----------------------------
    customer = Customer(
        name="عميل مباشر",
        phone=None,
        address=None,
        notes=None,
        email=None,
        tenant_id=TENANT_ID
    )
    db.session.add(customer)
    db.session.commit()

    print("✔ العميل الافتراضي جاهز")

    # -----------------------------
    # 4) الأصناف + وحدة قياس لكل صنف
    # -----------------------------
    items_list = [
        ("لابتوب", 1500000),
        ("شاشة", 450000),
        ("طابعة", 300000),
        ("كيبورد", 50000),
        ("ماوس", 30000),
    ]

    created_items = []

    for idx, (name, price) in enumerate(items_list, start=1):

        code = generate_code(idx)
        normalized = normalize(name)

        item = Item(
            name=name,
            normalized_name=normalized,
            code=code,
            type="standard",
            behavior="normal",
            category_id=None,
            identity_hash=None,
            master_code=None,
            base_price=price,
            cost_price=price * 0.8,
            tenant_id=TENANT_ID
        )
        db.session.add(item)
        db.session.commit()

        # وحدة القياس
        unit = ItemUnit(
            item_id=item.id,
            name="قطعة",
            factor=1.0,
            is_base=True,
            tenant_id=TENANT_ID
        )
        db.session.add(unit)
        db.session.commit()

        created_items.append(item)

    print("✔ الأصناف + الوحدات جاهزة")

    # -----------------------------
    # 5) مخزون افتتاحي
    # -----------------------------
    for item in created_items:

        OperationsCoordinator.apply_in(
            item_id=item.id,
            warehouse_id=wh.id,
            qty=20,
            ref_type="BOOTSTRAP",
            ref_id=None,
            tenant_id=TENANT_ID
        )
        db.session.commit()

    print("✔ المخزون الافتتاحي جاهز")

    print("🎉 تم تهيئة الشركة بالكامل بنجاح!")


# ============================================================
#   Run inside app context
# ============================================================

if __name__ == "__main__":
    with app.app_context():
        bootstrap_company()