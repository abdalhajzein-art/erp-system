from extensions import db
from modules.inventory.models.inventory_model import InventoryItem
from modules.items.models.items_model import Item
from modules.warehouses.models.warehouses_model import Warehouse


class SnapshotService:

    @staticmethod
    def get_snapshot(tenant_id, warehouse_id=None, item_query=None):
        q = (
            db.session.query(
                InventoryItem,
                Item.name.label("item_name"),
                Warehouse.name.label("warehouse_name")
            )
            .join(Item, Item.id == InventoryItem.item_id)
            .join(Warehouse, Warehouse.id == InventoryItem.warehouse_id)
            .filter(InventoryItem.tenant_id == tenant_id)
        )

        if warehouse_id:
            q = q.filter(InventoryItem.warehouse_id == warehouse_id)

        if item_query:
            q = q.filter(Item.name.ilike(f"%{item_query}%"))

        rows = []

        for inv, item_name, warehouse_name in q.all():

            allocated = inv.allocated_for_shipping or 0

            rows.append({
                "item_name": item_name,
                "warehouse_name": warehouse_name,
                "on_hand": inv.on_hand,
                "reserved": inv.reserved,
                "allocated": allocated,
                "available_to_reserve": (inv.on_hand or 0) - (inv.reserved or 0),
                "available_to_ship": (inv.on_hand or 0) - allocated,
            })

        return rows