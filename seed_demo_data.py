# seed_demo_data.py

from app import app
from extensions import db

from models.suppliers import Supplier
from models.customers import Customer
from models.warehouses import Warehouse
from models.items import Item

from models.purchase_orders import PurchaseOrder, PurchaseOrderItem
from models.sales_orders import SalesOrder, SalesOrderItem
from models.stock_movement import StockMovement
from models.stock_transfer import StockTransfer  # لو ما استُخدم، ما في مشكلة

def log(title, ok):
    print(f"[{title}]  {'✔️' if ok else '❌'}")

def run():
    with app.app_context():
        print("\n=== SEED DEMO DATA STARTED ===\n")

        # 0) مسح البيانات القديمة
        try:
            PurchaseOrderItem.query.delete()
            SalesOrderItem.query.delete()
            StockMovement.query.delete()
            StockTransfer.query.delete()
            PurchaseOrder.query.delete()
            SalesOrder.query.delete()
            Supplier.query.delete()
            Customer.query.delete()
            Warehouse.query.delete()
            Item.query.delete()
            db.session.commit()
            log("Clear old data", True)
        except Exception as e:
            db.session.rollback()
            log("Clear old data", False)
            print("   Error:", e)

        # 1) مورد
        supplier = Supplier(
            name="Demo Supplier",
            company="Demo Co",
            phone="0999999999",
            email="supplier@demo.com",
            address="Supplier Street",
            tax_number="123456",
            notes="Demo supplier created by seed script",
        )
        db.session.add(supplier)
        db.session.commit()
        log("Add demo supplier", True)

        # 2) عميل
        customer = Customer(
            name="Demo Customer",
            phone="0988888888",
            email="customer@demo.com",
            address="Customer Street",
            notes="Demo customer created by seed script",
        )
        db.session.add(customer)
        db.session.commit()
        log("Add demo customer", True)

        # 3) مستودع
        warehouse = Warehouse(
            name="Main Warehouse",
            location="Main Location",
        )
        db.session.add(warehouse)
        db.session.commit()
        log("Add demo warehouse", True)

        # 4) صنف
        item = Item(name="Demo Item")
        db.session.add(item)
        db.session.commit()
        log("Add demo item", True)

        # 5) حركة مخزون IN
        try:
            movement = StockMovement(
                item_id=item.id,
                warehouse_id=warehouse.id,
                movement_type="IN",
                quantity=10,
                note="Initial stock from seed script",
            )
            db.session.add(movement)
            db.session.commit()
            log("Stock IN movement", True)
        except Exception as e:
            db.session.rollback()
            log("Stock IN movement", False)
            print("   Error:", e)

        # 6) أمر شراء
        po = PurchaseOrder(
            supplier_id=supplier.id,
            warehouse_id=warehouse.id,
            status="draft",
            notes="Demo purchase order from seed script",
        )
        db.session.add(po)
        db.session.commit()
        log("Create purchase order", True)

        # 6.1) عنصر أمر شراء — بدون أي حقول (حتى SQLAlchemy يكشف المطلوب)
        try:
            poi = PurchaseOrderItem(
                purchase_order_id=po.id,
                item_id=item.id,
                # ما منحط price ولا quantity — نخلي SQLAlchemy يكشف المطلوب
            )
            db.session.add(poi)
            db.session.commit()
            log("Add item to purchase order", True)
        except Exception as e:
            db.session.rollback()
            log("Add item to purchase order", False)
            print("   Error:", e)
            print("\n⚠️  هذا الخطأ مهم — هو اللي رح يكشف الحقول المطلوبة في PurchaseOrderItem.\n")

        # 7) أمر بيع
        so = SalesOrder(
            customer_id=customer.id,
            warehouse_id=warehouse.id,
            status="draft",
            notes="Demo sales order from seed script",
        )
        db.session.add(so)
        db.session.commit()
        log("Create sales order", True)

        # 7.1) عنصر أمر بيع — بدون أي حقول
        try:
            soi = SalesOrderItem(
                sales_order_id=so.id,
                item_id=item.id,
            )
            db.session.add(soi)
            db.session.commit()
            log("Add item to sales order", True)
        except Exception as e:
            db.session.rollback()
            log("Add item to sales order", False)
            print("   Error:", e)
            print("\n⚠️  هذا الخطأ مهم — هو اللي رح يكشف الحقول المطلوبة في SalesOrderItem.\n")

        print("\n=== SEED DEMO DATA FINISHED ===\n")

if __name__ == "__main__":
    run()