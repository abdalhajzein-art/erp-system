# -*- coding: utf-8 -*-
# modules/inventory/services/inventory_engine/correction_service.py

from modules.inventory.services.core.operations_coordinator import OperationsCoordinator, resolve_tenant_id
from modules.inventory.services.inventory_engine.validation import ValidationEngine
from modules.inventory.models.inventory_model import InventoryItem


class CorrectionService:

    def __init__(self):
        self.validation = ValidationEngine()

    # ---------------------------------------------------------
    # تصحيح المخزون ليصبح قيمة محددة — عبر المنسّق الموحد (tenant_id اختياري)
    # ---------------------------------------------------------
    def correct_stock(self, item_id, warehouse_id, target_qty, reason,
                      reference_id=None, reference_type="CORRECTION", tenant_id=None, note=None):
        """
        تصحيح المخزون:
        - حساب الفرق بين الكمية الحالية والكمية الهدف
        - إذا الفرق موجب → IN
        - إذا الفرق سالب → OUT
        - تسجيل حركة موحدة عبر OperationsCoordinator (CORR_IN / CORR_OUT)
        """
        if target_qty < 0:
            raise ValueError("الكمية الهدف يجب أن تكون موجبة.")

        tenant_id = resolve_tenant_id(tenant_id)

        record = InventoryItem.query.filter_by(
            item_id=item_id, warehouse_id=warehouse_id, tenant_id=tenant_id
        ).first()
        current_qty = float(record.on_hand or 0) if record else 0.0
        diff = target_qty - current_qty

        if diff == 0:
            return {
                "status": "no_change",
                "item_id": item_id,
                "current_qty": current_qty
            }

        OperationsCoordinator.execute("correction", {
            "item_id": item_id,
            "warehouse_id": warehouse_id,
            "current_qty": current_qty,
            "target_qty": target_qty,
            "reason": reason,
            "note": note or reason,
            "ref_type": reference_type,
            "ref_id": reference_id,
            "tenant_id": tenant_id,
        })

        return {
            "status": "corrected",
            "item_id": item_id,
            "from": current_qty,
            "to": target_qty,
            "diff": diff,
            "reason": reason
        }
