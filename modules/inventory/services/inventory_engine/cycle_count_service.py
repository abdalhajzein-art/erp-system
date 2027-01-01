# -*- coding: utf-8 -*-
# modules/inventory/services/inventory_engine/cycle_count_service.py

from modules.inventory.services.core.operations_coordinator import OperationsCoordinator, resolve_tenant_id
from modules.inventory.services.inventory_engine.validation import ValidationEngine
from modules.inventory.models.inventory_model import InventoryItem


class CycleCountService:

    def __init__(self):
        self.validation = ValidationEngine()

    # ---------------------------------------------------------
    # جرد جزئي لعدة أصناف (Cycle Count) — عبر المنسّق الموحد
    # ---------------------------------------------------------
    def cycle_count(self, warehouse_id, items, reference_id=None, reference_type="CYCLE_COUNT",
                    tenant_id=None):
        """
        Cycle Count:
        - مقارنة الكمية الفعلية بالكمية النظامية
        - تنفيذ CC_IN / CC_OUT عبر OperationsCoordinator.execute()
        - تحديث المخزون الفعلي
        - تسجيل before/after وتكلفة كل حركة
        """
        tenant_id = resolve_tenant_id(tenant_id)
        results = []

        for entry in items:
            item_id = entry["item_id"]
            actual_qty = entry["actual_qty"]

            record = InventoryItem.query.filter_by(
                item_id=item_id,
                warehouse_id=warehouse_id,
                tenant_id=tenant_id
            ).first()

            system_qty = record.on_hand if record else 0

            if actual_qty == system_qty:
                results.append({
                    "item_id": item_id,
                    "status": "NO_CHANGE"
                })
                continue

            OperationsCoordinator.execute("cycle_count", {
                "item_id": item_id,
                "warehouse_id": warehouse_id,
                "current_qty": system_qty,
                "target_qty": actual_qty,
                "ref_type": reference_type,
                "ref_id": reference_id,
                "tenant_id": tenant_id,
            })

            results.append({
                "item_id": item_id,
                "status": "CORRECTED",
                "system_qty": system_qty,
                "actual_qty": actual_qty,
                "diff": actual_qty - system_qty
            })

        return {
            "status": "completed",
            "warehouse_id": warehouse_id,
            "results": results
        }
