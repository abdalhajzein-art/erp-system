# -*- coding: utf-8 -*-
# modules/inventory/services/inventory_engine/transfer_service.py

from modules.inventory.services.core.operations_coordinator import OperationsCoordinator
from modules.inventory.services.inventory_engine.validation import ValidationEngine


class TransferService:

    def __init__(self):
        self.validation = ValidationEngine()

    # ---------------------------------------------------------
    # تحويل مخزون بين مستودعين (محرك موحّد) — tenant_id اختياري (مستأجر الجلسة)
    # ---------------------------------------------------------
    def transfer_stock(self, item_id, from_wh, to_wh, qty, reference_id=None,
                       reference_type="TRANSFER", tenant_id=None):
        """
        تحويل كمية بين مستودعين:
        - التحقق من الكمية
        - تنفيذ التحويل عبر OperationsCoordinator.apply_transfer
        - تسجيل OUT + IN بشكل موحّد (التكلفة تنتقل مع البضاعة)
        """
        self.validation.validate_qty(qty)

        transfer = OperationsCoordinator.apply_transfer(
            item_id=item_id,
            from_warehouse_id=from_wh,
            to_warehouse_id=to_wh,
            qty=qty,
            tenant_id=tenant_id,
            ref_type=reference_type,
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
