# -*- coding: utf-8 -*-
from extensions import db
from flask_login import current_user

from modules.inventory.models.inventory_model import InventoryItem
from modules.inventory.models.stock_movement_model import StockMovement
from modules.inventory.services.core.operations_coordinator import OperationsCoordinator, resolve_tenant_id
from modules.expiry_damage.models.expiry_damage_model import ExpiryDamage


def _session_tenant_id():
    """مستأجر الجلسة (يشمل الانتحال) — لا يُقبل من العميل."""
    return resolve_tenant_id(None)


class ExpiryDamageService:

    # ---------------------------------------------------------
    # Helper: get or create inventory record (multi-tenant)
    # ---------------------------------------------------------
    def _get_record(self, item_id, warehouse_id, tenant_id):
        record = InventoryItem.query.filter_by(
            item_id=item_id,
            warehouse_id=warehouse_id,
            tenant_id=tenant_id
        ).first()

        if not record:
            record = InventoryItem(
                item_id=item_id,
                warehouse_id=warehouse_id,
                tenant_id=tenant_id,
                on_hand=0,
                reserved=0,
                incoming=0,
                avg_unit_cost=0,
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
            tenant_id=_session_tenant_id(),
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
    # Post (apply stock movement + update inventory + accounting loss)
    # ---------------------------------------------------------
    def post(self, obj: ExpiryDamage):
        """ترحيل التلف: خصم المخزون بالمتوسط المتحرك ثم قيد خسارة التلف
        (مدين: خسائر التلف والانتهاء / دائن: المخزون) بقيمة البضاعة التالفة.

        قبل المرحلة 4 كان الاستدعاء بلا tenant_id فينهار بـ TypeError فلم يُرحَّل
        أي تلف، ولم يولّد أي قيد محاسبي.
        """
        if obj.status != "APPROVED":
            raise ValueError("لا يمكن الترحيل إلا من حالة APPROVED.")

        self._get_record(obj.item_id, obj.warehouse_id, obj.tenant_id)

        # 1) خصم المخزون عبر OperationsCoordinator — بمستأجر المستند
        OperationsCoordinator.apply_out(
            item_id=obj.item_id,
            warehouse_id=obj.warehouse_id,
            qty=obj.qty,
            ref_type="EXPIRY_DAMAGE",
            ref_id=obj.id,
            note=obj.note,
            tenant_id=obj.tenant_id,
        )

        # 2) تحديث حالة السجل
        obj.status = "POSTED"
        db.session.commit()

        # 3) القيد المحاسبي — معزول بمستأجر المستند؛ فشله لا يتراجع عن حركة المخزون
        #    (يبقى قابلًا لإعادة الترحيل من /api/accounting/post/manual)
        try:
            from modules.accounting.services.posting_service import post_damage_loss_journal
            post_damage_loss_journal(obj.id)
        except Exception as e:  # pragma: no cover - مسار دفاعي
            db.session.rollback()
            print(f"⚠ تعذر ترحيل قيد تلف/انتهاء رقم {obj.id}: {e}")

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
