# modules/inventory/services/inventory_engine/transfer_service.py

from modules.inventory.services.core.operations_coordinator import OperationsCoordinator
from modules.inventory.services.inventory_engine.validation import ValidationEngine


class TransferService:

    def __init__(self):
        self.validation = ValidationEngine()

    # ---------------------------------------------------------
    # تحويل مخزون بين مستودعين (محرك موحّد)
    # ---------------------------------------------------------
    def transfer_stock(self, item_id, from_wh, to_wh, qty, reference_id=None, reference_type="TRANSFER"):
        """
        تحويل كمية بين مستودعين:
        - التحقق من الكمية
        - تنفيذ التحويل عبر OperationsCoordinator.apply_transfer
        - تسجيل OUT + IN بشكل موحّد
        """

        # تحقق من الكمية
        self.validation.validate_qty(qty)

        # 🔥 تنفيذ التحويل عبر المحرك الموحد
        transfer = OperationsCoordinator.apply_transfer(
            item_id=item_id,
            from_wh=from_wh,
            to_wh=to_wh,
            qty=qty,
            ref_id=reference_id,
            note=f"تحويل من مستودع {from_wh} إلى {to_wh}"
        )

        return {
            "status": "transferred",
            "item_id": item_id,
            "from": from_wh,
            "to": to_wh,
            "qty": qty,
            "transfer_id": transfer.id
        }