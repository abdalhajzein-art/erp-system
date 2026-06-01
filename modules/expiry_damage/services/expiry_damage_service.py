from extensions import db
from flask_login import current_user

from modules.inventory.models.inventory_model import InventoryItem
from modules.inventory.models.stock_movement_model import StockMovement
from modules.inventory.services.core.operations_coordinator import OperationsCoordinator
from modules.expiry_damage.models.expiry_damage_model import ExpiryDamage


class ExpiryDamageService:

    # ---------------------------------------------------------
    # Helper: get or create inventory record (multi-tenant)
    # ---------------------------------------------------------
    def _get_record(self, item_id, warehouse_id):
        record = InventoryItem.query.filter_by(
            item_id=item_id,
            warehouse_id=warehouse_id,
            tenant_id=current_user.tenant_id
        ).first()

        if not record:
            record = InventoryItem(
                item_id=item_id,
                warehouse_id=warehouse_id,
                tenant_id=current_user.tenant_id,
                on_hand=0,
                reserved=0,
                incoming=0
            )
            db.session.add(record)

        return record

    # ---------------------------------------------------------
    # Create
    # ---------------------------------------------------------
    def create(self, item_id, warehouse_id, qty, reason, note=None):
        if qty <= 0:
            raise ValueError("الكمية يجب أن تكون موجبة.")

        reason = (reason or "").upper()
        if reason not in ["EXPIRY", "DAMAGE"]:
            raise ValueError("السبب يجب أن يكون EXPIRY أو DAMAGE.")

        obj = ExpiryDamage(
            item_id=item_id,
            warehouse_id=warehouse_id,
            qty=qty,
            reason=reason,
            note=note,
            tenant_id=current_user.tenant_id,
            status="DRAFT"
        )
        db.session.add(obj)
        db.session.commit()
        return obj

    # ---------------------------------------------------------
    # Approve
    # ---------------------------------------------------------
    def approve(self, obj: ExpiryDamage):
        if obj.status != "DRAFT":
            raise ValueError("لا يمكن اعتماد سجل غير موجود في حالة DRAFT.")
        obj.status = "APPROVED"
        db.session.commit()
        return obj

    # ---------------------------------------------------------
    # Post (apply stock movement + update inventory)
    # ---------------------------------------------------------
    def post(self, obj: ExpiryDamage):
        if obj.status != "APPROVED":
            raise ValueError("لا يمكن الترحيل إلا من حالة APPROVED.")

        record = self._get_record(obj.item_id, obj.warehouse_id)

        # -----------------------------------------------------
        # 1) خصم المخزون عبر OperationsCoordinator
        # -----------------------------------------------------
        OperationsCoordinator.apply_out(
            item_id=obj.item_id,
            warehouse_id=obj.warehouse_id,
            qty=obj.qty,
            ref_type="EXPIRY_DAMAGE",
            ref_id=obj.id,
            note=obj.note
        )

        # -----------------------------------------------------
        # 2) تحديث حالة السجل
        # -----------------------------------------------------
        obj.status = "POSTED"
        db.session.commit()

        return obj

    # ---------------------------------------------------------
    # Cancel
    # ---------------------------------------------------------
    def cancel(self, obj: ExpiryDamage):
        if obj.status not in ["DRAFT", "APPROVED"]:
            raise ValueError("لا يمكن إلغاء سجل مرحّل.")
        obj.status = "CANCELLED"
        db.session.commit()
        return obj