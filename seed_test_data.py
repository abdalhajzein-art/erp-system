from app import create_app, db
from models import Supplier, Item, Warehouse, PurchaseOrder, PurchaseOrderItem
from datetime import datetime

app = create_app()

with app.app_context():
    print("🔄 Adding test data...")

    # Supplier
    supplier = Supplier(name="Supplier A", phone="123456", email="test@example.com")
    db.session.add(supplier)

    # Item
    item = Item(name="شوكلاطة", sku="SKU-TEST", base_unit="قطعة", base_price=5)
    db.session.add(item)

    # Warehouse
    warehouse = Warehouse(name="المستودع الرئيسي")
    db.session.add(warehouse)

    db.session.commit()

    # Purchase Order
    po = PurchaseOrder(
        po_number="PO-TEST-001",
        supplier_id=supplier.id,
        warehouse_id=warehouse.id,
        order_date=datetime.now(),
        total_amount=50,
        grand_total=50,
        base_amount=50,
        notes="Test PO"
    )
    db.session.add(po)
    db.session.commit()

    # Purchase Order Item
    po_item = PurchaseOrderItem(
        purchase_order_id=po.id,
        item_id=item.id,
        quantity=10,
        unit_price=5,
        total_price=50
    )
    db.session.add(po_item)

    db.session.commit()

    print("✅ Test data added successfully!")
    print(f"Supplier ID: {supplier.id}")
    print(f"Item ID: {item.id}")
    print(f"Warehouse ID: {warehouse.id}")
    print(f"PO ID: {po.id}")