# modules/inventory/services/inventory_engine/receiving_service.py

from modules.inventory.services.core.operations_coordinator import OperationsCoordinator
from modules.inventory.services.inventory_engine.validation import ValidationEngine


class ReceivingService:

    def __init__(self):
        self.validation = ValidationEngine()

    # ---------------------------------------------------------
    # استلام صنف من أمر شراء (PO)
    # ---------------------------------------------------------
    def receive_po_item(self, po_id, warehouse_id, item_id, qty, supplier_id=None):
        """
        استلام كمية من أمر شراء:
        - التحقق من الكمية
        - تنفيذ IN عبر محرك المخزون الموحد
        - تسجيل حركة IN مرتبطة بـ PO
        """

        # تحقق من الكمية
        self.validation.validate_qty(qty)

        # 🔥 تنفيذ الاستلام عبر محرك المخزون الموحد
        OperationsCoordinator.apply_in(
            item_id=item_id,
            warehouse_id=warehouse_id,
            qty=qty,
            ref_type="PO",
            ref_id=po_id,
            supplier_id=supplier_id,
        )

        # لا يوجد commit هنا — المعاملة الخارجية مسؤولة
        return {
            "status": "received",
            "po_id": po_id,
            "item_id": item_id,
            "qty": qty,
        }