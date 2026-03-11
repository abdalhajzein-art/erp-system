import os
import shutil
from app import app, db
from models.customers import Customer

DB_NAMES = ["erp.db", "database.db", "app.db"]

def remove_old_databases():
    print("=== Removing old databases ===")

    # حذف قواعد البيانات في المسار الرئيسي
    for name in DB_NAMES:
        if os.path.exists(name):
            print(f"[DELETE] {name}")
            os.remove(name)

    # حذف قواعد البيانات داخل instance/
    if os.path.exists("instance"):
        for name in os.listdir("instance"):
            if name.endswith(".db"):
                path = os.path.join("instance", name)
                print(f"[DELETE] {path}")
                os.remove(path)


def remove_pycache():
    print("\n=== Removing __pycache__ and *.pyc files ===")

    for root, dirs, files in os.walk("."):
        # حذف مجلدات __pycache__
        if "__pycache__" in dirs:
            pycache_path = os.path.join(root, "__pycache__")
            print(f"[DELETE] {pycache_path}")
            shutil.rmtree(pycache_path, ignore_errors=True)

        # حذف ملفات .pyc و .pyo
        for file in files:
            if file.endswith(".pyc") or file.endswith(".pyo"):
                file_path = os.path.join(root, file)
                print(f"[DELETE] {file_path}")
                os.remove(file_path)


def create_new_database():
    print("\n=== Creating new database ===")
    with app.app_context():
        db.create_all()
        print("[OK] Database created successfully!")


def seed_demo_data():
    print("\n=== Seeding demo data ===")
    with app.app_context():
        demo = Customer(
            name="عميل تجريبي",
            phone="0999999999",
            address="دمشق",
            type="individual",
            status="active",
            tags="seed,test"
        )
        db.session.add(demo)
        db.session.commit()
        print("[OK] Demo customer added!")


if __name__ == "__main__":
    remove_old_databases()
    remove_pycache()
    create_new_database()
    seed_demo_data()
    print("\n=== DONE ===")