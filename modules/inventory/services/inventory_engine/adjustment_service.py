# -*- coding: utf-8 -*-
# modules/inventory/services/inventory_engine/adjustment_service.py

from modules.inventory.services.core.operations_coordinator import OperationsCoordinator
from modules.inventory.services.inventory_engine.validation import ValidationEngine


class AdjustmentService:

    def __init__(self):
        self.validation = ValidationEngine()

    # ---------------------------------------------------------
    # تعديل مخزون (زيادة أو نقصان) — tenant_id اختياري (مستأجر الجلسة عند غيابه)
    # ---------------------------------------------------------
    def adjust_stock(self, item_id, warehouse_id, qty, reason,
                     reference_id=None, reference_type="ADJUST", tenant_id=None, unit_cost=None):
        """
        تعديل مخزون:
        - qty > 0 → زيادة (IN)
        - qty < 0 → نقصان (OUT)
        - تسجيل حركة موحدة بتكلفتها
        """
        if qty == 0:
            raise ValueError("الكمية يجب ألا تكون صفر.")

        self.validation.validate_qty(abs(qty))

        if qty > 0:
            OperationsCoordinator.apply_in(
                item_id=item_id,
                warehouse_id=warehouse_id,
                qty=qty,
                ref_type=reference_type,
                ref_id=reference_id,
                supplier_id=None,
                tenant_id=tenant_id,
                cost=unit_cost,
            )
        else:
            OperationsCoordinator.apply_out(
                item_id=item_id,
                warehouse_id=warehouse_id,
                qty=abs(qty),
                ref_type=reference_type,
                ref_id=reference_id,
                tenant_id=tenant_id,
            )

        return {
            "status": "adjusted",
            "item_id": item_id,
            "qty": qty,
            "reason": reason,
            "reference_id": reference_id
        }
