# -*- coding: utf-8 -*-
# audit_service.py
# تدقيق المخزون — يفوّض إلى مدقّق الدفتر inventory_engine/costing.py (LedgerAuditor).
# قبل المرحلة 4 كان يجمع الأنواع يدويًا وينسى الحركات المعكوسة (REV_*) ويطرح
# COM سالبًا فيُحتسب مرة ثانية، فيظهر تباين وهمي أو يختفي تباين حقيقي.

from modules.inventory.services.inventory_engine.costing import LedgerAuditor
from modules.inventory.services.core.operations_coordinator import resolve_tenant_id


class AuditService:

    def __init__(self):
        pass

    # ---------------------------------------------------------
    # تحليل المخزون واكتشاف التناقضات بين الرصيد ودفتر الحركات
    # ---------------------------------------------------------
    def audit_inventory(self, warehouse_id, item_id=None):
        """يعيد لكل رصيد: الكمية الدفترية، الكمية المحسوبة من الحركات، الفرق، والحالة
        (MATCH / MISMATCH)، إضافة إلى تباين القيمة وانقطاعات سلسلة before/after."""
        auditor = LedgerAuditor(resolve_tenant_id(None))
        report = auditor.audit(warehouse_id=warehouse_id, item_id=item_id)
        items = []
        for row in report["items"]:
            items.append({
                "item_id": row["item_id"],
                "item_name": row["item_name"],
                "warehouse_id": row["warehouse_id"],
                "system_qty": row["book_qty"],
                "theoretical_qty": row["ledger_qty"],
                "difference": row["qty_difference"],
                "book_value": row["book_value"],
                "ledger_cost": row["ledger_cost"],
                "value_difference": row["value_difference"],
                "chain_broken": row["chain_broken"],
                "status": row["status"],
            })
        return {
            "status": "completed",
            "warehouse_id": warehouse_id,
            "integrity": report["status"],
            "mismatch_count": report["mismatch_count"],
            "items": items,
        }
