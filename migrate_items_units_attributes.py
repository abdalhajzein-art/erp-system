from extensions import db
from app import app
from models.items import Item, ItemUnit, ItemAttribute

with app.app_context():
    print(">>> Creating new tables: item_units + item_attributes ...")
    db.create_all()
    print(">>> Done.")