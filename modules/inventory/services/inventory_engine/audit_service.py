from modules.inventory.models.inventory_model import InventoryItem
from modules.inventory.models.stock_movement_model import StockMovement
from sqlalchemy import func


class AuditService:

    def __init__(self):
        pass

    # ---------------------------------------------------------
    # تحليل المخزون واكتشاف التناقضات
    # ---------------------------------------------------------
    def audit_inventory(self, warehouse_id, item_id=None):
        """
        يقوم بتحليل المخزون:
        - الكمية النظرية (on_hand)
        - مجموع الحركات IN
        - مجموع الحركات OUT
        - الفرق بينهما
        """

        query = InventoryItem.query.filter_by(warehouse_id=warehouse_id)

        if item_id:
            query = query.filter_by(item_id=item_id)

        records = query.all()
        results = []

        for record in records:
            item_id = record.item_id

            # مجموع الحركات IN
            total_in = (
                StockMovement.query
                .filter_by(item_id=item_id, warehouse_id=warehouse_id)
                .filter(StockMovement.movement_type.in_([
                    "IN", "ADJ_IN", "CORR_IN", "TR_IN", "CC_IN"
                ]))
                .with_entities(func.sum(StockMovement.quantity))
                .scalar() or 0
            )

            # مجموع الحركات OUT
            total_out = (
                StockMovement.query
                .filter_by(item_id=item_id, warehouse_id=warehouse_id)
                .filter(StockMovement.movement_type.in_([
                    "OUT", "ADJ_OUT", "CORR_OUT", "TR_OUT", "CC_OUT", "COM"
                ]))
                .with_entities(func.sum(StockMovement.quantity))
                .scalar() or 0
            )

            theoretical = total_in - total_out
            system_qty = record.on_hand
            diff = system_qty - theoretical

            results.append({
                "item_id": item_id,
                "warehouse_id": warehouse_id,
                "system_qty": system_qty,
                "theoretical_qty": theoretical,
                "difference": diff,
                "status": "MATCH" if diff == 0 else "MISMATCH"
            })

        return {
            "status": "completed",
            "warehouse_id": warehouse_id,
            "items": results
        }