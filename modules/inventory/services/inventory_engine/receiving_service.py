# -*- coding: utf-8 -*-
# modules/inventory/services/inventory_engine/receiving_service.py

from modules.inventory.services.core.operations_coordinator import OperationsCoordinator
from modules.inventory.services.inventory_engine.validation import ValidationEngine


class ReceivingService:

    def __init__(self):
        self.validation = ValidationEngine()

    # ---------------------------------------------------------
    # استلام صنف من أمر شراء (PO) — tenant_id اختياري (مستأجر الجلسة عند غيابه)
    # ---------------------------------------------------------
    def receive_po_item(self, po_id, warehouse_id, item_id, qty, supplier_id=None,
                        tenant_id=None, unit_cost=None):
        """
        استلام كمية من أمر شراء:
        - التحقق من الكمية
        - تنفيذ IN عبر محرك المخزون الموحد (بتكلفة سطر أمر الشراء)
        - تسجيل حركة IN مرتبطة بـ PO
        """
        self.validation.validate_qty(qty)

        OperationsCoordinator.apply_in(
            item_id=item_id,
            warehouse_id=warehouse_id,
            qty=qty,
            ref_type="PO",
            ref_id=po_id,
            supplier_id=supplier_id,
            tenant_id=tenant_id,
            cost=unit_cost,
        )

        # لا يوجد commit هنا — المعاملة الخارجية مسؤولة
        return {
            "status": "received",
            "po_id": po_id,
            "item_id": item_id,
            "qty": qty,
        }

    # ---------------------------------------------------------
    # استلام عدة أصناف لأمر شراء (الجسر الشرائي) — كان مستدعى ولا وجود له
    # ---------------------------------------------------------
    def commit_receiving(self, order_id, warehouse_id, items, tenant_id=None):
        """ينفّذ IN لكل صنف بتكلفة سطر أمر الشراء. items: [{"item_id", "qty", "unit_cost"?}]"""
        from modules.purchase_orders.models.purchase_order_model import PurchaseOrder, PurchaseOrderItem

        order = PurchaseOrder.query.get(order_id)
        if not order:
            raise ValueError(f"أمر الشراء #{order_id} غير موجود")

        prices = {
            row.item_id: float(row.unit_price or 0)
            for row in PurchaseOrderItem.query.filter_by(purchase_order_id=order.id).all()
        }
        results = []
        for line in items or []:
            item_id = line.get("item_id") if isinstance(line, dict) else line.item_id
            qty = float((line.get("qty") if isinstance(line, dict) else line.qty) or 0)
            unit_cost = line.get("unit_cost") if isinstance(line, dict) else None
            results.append(
                self.receive_po_item(
                    po_id=order.id,
                    warehouse_id=warehouse_id,
                    item_id=item_id,
                    qty=qty,
                    supplier_id=order.supplier_id,
                    tenant_id=tenant_id or order.tenant_id,
                    unit_cost=prices.get(item_id, unit_cost) if unit_cost is None else unit_cost,
                )
            )
        return {"status": "received", "po_id": order.id, "lines": results}
