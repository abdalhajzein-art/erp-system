from extensions import db
from flask_login import current_user

from modules.inventory.models.inventory_model import InventoryItem
from modules.inventory.services.core.operations_coordinator import OperationsCoordinator, resolve_tenant_id
from modules.inventory.services.inventory_engine.validation import ValidationEngine

from modules.cycle_count.models.cycle_count_header_model import CycleCountHeader
from modules.cycle_count.models.cycle_count_line_model import CycleCountLine


class CycleCountService:

    def __init__(self):
        self.validation = ValidationEngine()

    @staticmethod
    def _tenant_id():
        """مستأجر الجلسة (يشمل الانتحال) — لا يُقبل من العميل."""
        return resolve_tenant_id(None)

    # ---------------------------------------------------------
    # Create header
    # ---------------------------------------------------------
    def create_header(self, warehouse_id, note=None):
        header = CycleCountHeader(
            warehouse_id=warehouse_id,
            note=note,
            status="DRAFT",
            counted_by=getattr(current_user, "id", None),
            tenant_id=self._tenant_id()
        )
        db.session.add(header)
        db.session.commit()
        return header

    # ---------------------------------------------------------
    # Add line
    # ---------------------------------------------------------
    def add_line(self, header: CycleCountHeader, item_id, counted_qty):

        record = InventoryItem.query.filter_by(
            item_id=item_id,
            warehouse_id=header.warehouse_id,
            tenant_id=self._tenant_id()
        ).first()

        system_qty = record.on_hand if record else 0
        diff = counted_qty - system_qty

        line = CycleCountLine(
            header_id=header.id,
            item_id=item_id,
            system_qty=system_qty,
            counted_qty=counted_qty,
            diff=diff,
            status="DRAFT",
            tenant_id=self._tenant_id()
        )

        db.session.add(line)

        if header.status == "DRAFT":
            header.status = "IN_PROGRESS"

        db.session.commit()
        return line

    # ---------------------------------------------------------
    # Update counted qty
    # ---------------------------------------------------------
    def update_line(self, line: CycleCountLine, counted_qty):
        header = line.header

        if header.status not in ["DRAFT", "IN_PROGRESS"]:
            raise ValueError("لا يمكن تعديل الأصناف بعد اعتماد الجرد.")

        system_qty = line.system_qty
        diff = counted_qty - system_qty

        line.counted_qty = counted_qty
        line.diff = diff

        if header.status == "DRAFT":
            header.status = "IN_PROGRESS"

        db.session.commit()
        return line

    # ---------------------------------------------------------
    # Approve header
    # ---------------------------------------------------------
    def approve(self, header: CycleCountHeader):
        if header.status not in ["DRAFT", "IN_PROGRESS"]:
            raise ValueError("لا يمكن اعتماد جرد في هذه الحالة.")

        if len(header.lines) == 0:
            raise ValueError("لا يوجد أصناف في الجرد.")

        header.status = "APPROVED"
        db.session.commit()
        return header

    # ---------------------------------------------------------
    # Post (generate corrections)
    # ---------------------------------------------------------
    def post(self, header: CycleCountHeader):
        """ترحيل الجرد: كل سطر بفرق يُصحَّح عبر المنسّق الموحد (CC_IN / CC_OUT)
        بتكلفة المتوسط المتحرك وتسجيل before/after. كان يستدعي دوال create/
        approve/post غير موجودة على CorrectionService فكان الترحيل ينهار."""
        if header.status != "APPROVED":
            raise ValueError("لا يمكن الترحيل إلا من حالة APPROVED.")

        tenant_id = header.tenant_id or self._tenant_id()

        for line in header.lines:
            if line.diff == 0:
                line.status = "POSTED"
                continue

            record = InventoryItem.query.filter_by(
                item_id=line.item_id,
                warehouse_id=header.warehouse_id,
                tenant_id=tenant_id,
            ).first()
            # الكمية الدفترية الآن (قد تغيّرت بعد الجرد): الفرق يُحسب منها
            system_qty = float(record.on_hand or 0) if record else 0.0
            counted_qty = float(line.counted_qty or 0)

            OperationsCoordinator.execute("cycle_count", {
                "item_id": line.item_id,
                "warehouse_id": header.warehouse_id,
                "current_qty": system_qty,
                "target_qty": counted_qty,
                "ref_type": "CYCLE_COUNT",
                "ref_id": header.id,
                "note": f"Cycle Count #{header.id} line #{line.id}",
                "tenant_id": tenant_id,
            })

            line.status = "POSTED"

        header.status = "POSTED"
        db.session.commit()

        return header

    # ---------------------------------------------------------
    # Cancel header
    # ---------------------------------------------------------
    def cancel(self, header: CycleCountHeader):
        if header.status == "POSTED":
            raise ValueError("لا يمكن إلغاء جرد مرحّل.")

        header.status = "CANCELLED"
        db.session.commit()
        return header