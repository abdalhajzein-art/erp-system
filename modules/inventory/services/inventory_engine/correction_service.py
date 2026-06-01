# modules/inventory/services/inventory_engine/correction_service.py

from modules.inventory.services.core.operations_coordinator import OperationsCoordinator
from modules.inventory.services.inventory_engine.validation import ValidationEngine


class CorrectionService:

    def __init__(self):
        self.validation = ValidationEngine()

    # ---------------------------------------------------------
    # تصحيح المخزون ليصبح قيمة محددة
    # ---------------------------------------------------------
    def correct_stock(self, item_id, warehouse_id, target_qty, reason,
                      reference_id=None, reference_type="CORRECTION"):
        """
        تصحيح المخزون:
        - حساب الفرق بين الكمية الحالية والكمية الهدف
        - إذا الفرق موجب → IN
        - إذا الفرق سالب → OUT
        - تسجيل حركة موحدة عبر OperationsCoordinator
        """

        if target_qty < 0:
            raise ValueError("الكمية الهدف يجب أن تكون موجبة.")

        # جلب الرصيد الحالي من InventoryItem (لكن بدون تعديل مباشر)
        from modules.inventory.models.inventory_model import InventoryItem
        record = InventoryItem.query.filter_by(
            item_id=item_id,
            warehouse_id=warehouse_id
        ).first()

        current_qty = record.on_hand if record else 0
        diff = target_qty - current_qty

        # لا تغيير
        if diff == 0:
            return {
                "status": "no_change",
                "item_id": item_id,
                "current_qty": current_qty
            }

        abs_diff = abs(diff)

        # تحقق من صحة الكمية
        self.validation.validate_qty(abs_diff)

        # 🔥 زيادة مخزون (IN)
        if diff > 0:
            OperationsCoordinator.apply_in(
                item_id=item_id,
                warehouse_id=warehouse_id,
                qty=abs_diff,
                ref_type=reference_type,
                ref_id=reference_id,
                supplier_id=None
            )

        # 🔥 نقصان مخزون (OUT)
        else:
            OperationsCoordinator.apply_out(
                item_id=item_id,
                warehouse_id=warehouse_id,
                qty=abs_diff,
                ref_type=reference_type,
                ref_id=reference_id
            )

        return {
            "status": "corrected",
            "item_id": item_id,
            "from": current_qty,
            "to": target_qty,
            "diff": diff,
            "reason": reason
        }