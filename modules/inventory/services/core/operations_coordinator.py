from datetime import datetime
from typing import Any, Dict, Callable, Optional

from extensions import db

from modules.inventory.models.inventory_model import InventoryItem
from modules.inventory.models.stock_movement_model import StockMovement
from modules.inventory.models.stock_transfer_model import StockTransfer
from modules.inventory.services.inventory_engine.validation import ValidationEngine
from modules.inventory.services.inventory_engine.errors import InventoryErrors


class OperationsCoordinator:

    _validator = ValidationEngine()

    _OPERATIONS: Dict[str, Dict[str, Any]] = {
        "receiving": {"code": "RECEIVING", "label": "استلام مخزون", "direction": "IN", "immediate": True},
        "shipment": {"code": "SHIPMENT", "label": "صرف مخزون", "direction": "OUT", "immediate": True},
        "expiry_damage": {"code": "EXPIRY_DAMAGE", "label": "تلف / انتهاء صلاحية", "direction": "OUT", "immediate": True},
        "reservation": {"code": "RESERVATION", "label": "حجز مخزون", "direction": "RSV", "immediate": True},
        "unreservation": {"code": "UNRESERVATION", "label": "إلغاء حجز", "direction": "URS", "immediate": True},
        "adjustment": {"code": "ADJUSTMENT", "label": "تعديل مخزون", "direction": "MIXED", "immediate": True},
        "correction": {"code": "CORRECTION", "label": "تصحيح مخزون", "direction": "MIXED", "immediate": True},
        "cycle_count": {"code": "CYCLE_COUNT", "label": "جرد دوري", "direction": "MIXED", "immediate": True},
        "transfer": {"code": "TRANSFER", "label": "تحويل مستودعات", "direction": "TRANSFER", "immediate": True},
        "reversal": {"code": "REVERSAL", "label": "عكس حركة مخزون", "direction": "REVERSAL", "immediate": True},
    }

    _REVERSAL_MAP: Dict[str, str] = {
        "IN": "REV_OUT",
        "OUT": "REV_IN",
        "TR_IN": "REV_TR_OUT",
        "TR_OUT": "REV_TR_IN",
    }

    _before_execute_hook: Optional[Callable[[str, Dict[str, Any]], None]] = None
    _after_execute_hook: Optional[Callable[[str, Dict[str, Any], Any], None]] = None

    @classmethod
    def set_before_execute_hook(cls, fn):
        cls._before_execute_hook = fn

    @classmethod
    def set_after_execute_hook(cls, fn):
        cls._after_execute_hook = fn

    # ============================================================
    #   INVENTORY ITEM (WITH TENANT)
    # ============================================================

    @staticmethod
    def _get_or_create_inventory_item(item_id: int, warehouse_id: int, tenant_id: int) -> InventoryItem:
        item = InventoryItem.query.filter_by(
            item_id=item_id,
            warehouse_id=warehouse_id,
            tenant_id=tenant_id,
        ).first()

        if not item:
            item = InventoryItem(
                item_id=item_id,
                warehouse_id=warehouse_id,
                tenant_id=tenant_id,
                on_hand=0,
                reserved=0,
                incoming=0,
            )
            db.session.add(item)

        return item

    # ============================================================
    #   MOVEMENT CREATION (WITH TENANT)
    # ============================================================

    @staticmethod
    def _create_movement(
        *,
        item_id: int,
        warehouse_id: int,
        movement_type: str,
        quantity: float,
        reference_type: Optional[str],
        reference_id: Optional[int],
        supplier_id: Optional[int],
        note: Optional[str],
        tenant_id: int,
    ) -> StockMovement:

        movement = StockMovement(
            item_id=item_id,
            warehouse_id=warehouse_id,
            movement_type=movement_type,
            quantity=quantity,
            reference_type=reference_type,
            reference_id=reference_id,
            supplier_id=supplier_id,
            note=note,
            tenant_id=tenant_id,
            created_at=datetime.utcnow(),
        )
        db.session.add(movement)
        return movement

# ============================================================
    #   LOW LEVEL OPERATIONS (WITH TENANT)
    # ============================================================

    @staticmethod
    def _ensure_positive_qty(qty, msg):
        if qty is None or qty <= 0:
            raise ValueError(msg)

    @staticmethod
    def _ensure_sufficient_on_hand(item, qty, msg):
        if item.on_hand < qty:
            raise ValueError(msg)

    @staticmethod
    def _ensure_sufficient_reserved(item, qty, msg):
        if item.reserved < qty:
            raise ValueError(msg)

    @classmethod
    def _apply_in(cls, *, item_id, warehouse_id, qty, movement_type, ref_type, ref_id, supplier_id=None, note=None, tenant_id=None):

        cls._ensure_positive_qty(qty, "❌ الكمية المستلمة يجب أن تكون أكبر من الصفر")

        item = cls._get_or_create_inventory_item(item_id, warehouse_id, tenant_id)

        before = item.on_hand
        item.on_hand += qty
        item.updated_at = datetime.utcnow()
        after = item.on_hand

        mv = cls._create_movement(
            item_id=item_id,
            warehouse_id=warehouse_id,
            movement_type=movement_type,
            quantity=qty,
            reference_type=ref_type,
            reference_id=ref_id,
            supplier_id=supplier_id,
            note=note,
            tenant_id=tenant_id,
        )

        mv.on_hand_before = before
        mv.on_hand_after = after

        return item

    @classmethod
    def _apply_out(cls, *, item_id, warehouse_id, qty, movement_type, ref_type, ref_id, note, tenant_id):

        cls._ensure_positive_qty(qty, "❌ الكمية المصروفة يجب أن تكون أكبر من الصفر")

        item = cls._get_or_create_inventory_item(item_id, warehouse_id, tenant_id)

        cls._validator.validate_negative_stock_policy(item, -qty)
        cls._ensure_sufficient_on_hand(item, qty, "❌ لا يمكن صرف كمية أكبر من الرصيد الفعلي")

        before = item.on_hand

        # خصم فعلي من المستودع
        item.on_hand -= qty

        # خصم من المحجوز
        if item.reserved >= qty:
            item.reserved -= qty
        elif item.reserved > 0:
            item.reserved = 0

        # 🔥 خصم من المخصص للشحن
        if (item.allocated_for_shipping or 0) >= qty:
            item.allocated_for_shipping -= qty
        else:
            item.allocated_for_shipping = 0

        item.updated_at = datetime.utcnow()
        after = item.on_hand

        mv = cls._create_movement(
            item_id=item_id,
            warehouse_id=warehouse_id,
            movement_type=movement_type,
            quantity=qty,
            reference_type=ref_type,
            reference_id=ref_id,
            supplier_id=None,
            note=note,
            tenant_id=tenant_id,
        )

        mv.on_hand_before = before
        mv.on_hand_after = after

        return item

    @classmethod
    def _apply_rsv(cls, *, item_id, warehouse_id, qty, movement_type, ref_type, ref_id, note, tenant_id):

        cls._ensure_positive_qty(qty, "❌ الكمية المحجوزة يجب أن تكون أكبر من الصفر")

        item = cls._get_or_create_inventory_item(item_id, warehouse_id, tenant_id)

        if item.available < qty:
            raise ValueError(InventoryErrors.RESERVATION_EXCEEDS_AVAILABLE)

        item.reserved += qty
        item.updated_at = datetime.utcnow()

        cls._create_movement(
            item_id=item_id,
            warehouse_id=warehouse_id,
            movement_type=movement_type,
            quantity=qty,
            reference_type=ref_type,
            reference_id=ref_id,
            supplier_id=None,
            note=note,
            tenant_id=tenant_id,
        )

        return item

    @classmethod
    def _apply_urs(cls, *, item_id, warehouse_id, qty, movement_type, ref_type, ref_id, note, tenant_id):

        cls._ensure_positive_qty(qty, "❌ الكمية الملغاة يجب أن تكون أكبر من الصفر")

        item = cls._get_or_create_inventory_item(item_id, warehouse_id, tenant_id)
        cls._ensure_sufficient_reserved(item, qty, "❌ لا يمكن إلغاء حجز أكثر من المحجوز")

        item.reserved -= qty
        item.updated_at = datetime.utcnow()

        cls._create_movement(
            item_id=item_id,
            warehouse_id=warehouse_id,
            movement_type=movement_type,
            quantity=-qty,
            reference_type=ref_type,
            reference_id=ref_id,
            supplier_id=None,
            note=note,
            tenant_id=tenant_id,
        )

        return item

    @classmethod
    def _apply_com(cls, *, item_id, warehouse_id, qty, movement_type, ref_type, ref_id, note, tenant_id):

        cls._ensure_positive_qty(qty, "❌ الكمية المسلّمة يجب أن تكون أكبر من الصفر")

        item = cls._get_or_create_inventory_item(item_id, warehouse_id, tenant_id)
        cls._ensure_sufficient_reserved(item, qty, "❌ لا يمكن تسليم كمية أكبر من المحجوز")

        item.reserved -= qty
        item.on_hand -= qty
        item.updated_at = datetime.utcnow()

        cls._create_movement(
            item_id=item_id,
            warehouse_id=warehouse_id,
            movement_type=movement_type,
            quantity=-qty,
            reference_type=ref_type,
            reference_id=ref_id,
            supplier_id=None,
            note=note,
            tenant_id=tenant_id,
        )

        return item

    # ============================================================
    #   TRANSFER (WITH TENANT)
    # ============================================================

    @classmethod
    def _apply_transfer(cls, *, item_id, from_warehouse_id, to_warehouse_id, qty, ref_type, ref_id, note, tenant_id):

        cls._ensure_positive_qty(qty, "❌ الكمية المحوّلة يجب أن تكون أكبر من الصفر")

        if from_warehouse_id == to_warehouse_id:
            raise ValueError(InventoryErrors.TRANSFER_SAME_WAREHOUSE)

        transfer = StockTransfer(
            item_id=item_id,
            from_warehouse_id=from_warehouse_id,
            to_warehouse_id=to_warehouse_id,
            quantity=qty,
            note=note or "تحويل مخزون",
            tenant_id=tenant_id,
            created_at=datetime.utcnow(),
        )
        db.session.add(transfer)
        db.session.flush()

        cls._apply_out(
            item_id=item_id,
            warehouse_id=from_warehouse_id,
            qty=qty,
            movement_type="TR_OUT",
            ref_type=ref_type or "TRANSFER",
            ref_id=transfer.id,
            note=note,
            tenant_id=tenant_id,
        )

        cls._apply_in(
            item_id=item_id,
            warehouse_id=to_warehouse_id,
            qty=qty,
            movement_type="TR_IN",
            ref_type=ref_type or "TRANSFER",
            ref_id=transfer.id,
            note=note,
            tenant_id=tenant_id,
        )

        return transfer

    # ============================================================
    #   REVERSAL (WITH TENANT)
    # ============================================================

    @classmethod
    def reverse_movement(cls, *, movement_id, reason, tenant_id):

        movement = StockMovement.query.filter_by(id=movement_id, tenant_id=tenant_id).first()
        if not movement:
            raise ValueError("❌ الحركة غير موجودة.")

        # منع العكس المزدوج — إذا للحركة REV سابق
        existing_rev = StockMovement.query.filter_by(
            reference_type="REV",
            reference_id=movement_id,
            tenant_id=tenant_id
        ).first()
        if existing_rev:
            raise ValueError("❌ تم عكس هذه الحركة مسبقًا ولا يمكن عكسها مرة أخرى.")

        original_type = movement.movement_type

        cls._validator.validate_reversal_policy(movement)

        NON_REVERSIBLE = {"ADJ_IN", "ADJ_OUT", "CORR_IN", "CORR_OUT", "CC_IN", "CC_OUT", "COM", "RSV", "URS"}

        if original_type in NON_REVERSIBLE:
            raise ValueError(InventoryErrors.REVERSAL_NOT_ALLOWED)

        if original_type not in cls._REVERSAL_MAP:
            raise ValueError(InventoryErrors.REVERSAL_NOT_ALLOWED)

        reverse_type = cls._REVERSAL_MAP[original_type]
        qty = abs(movement.quantity)

        item_id = movement.item_id
        warehouse_id = movement.warehouse_id

        ref_type = "REV"
        ref_id = movement.id

        note = reason or f"Reversal of movement #{movement.id}"

        if original_type in ("IN", "TR_IN"):
            return cls._apply_out(
                item_id=item_id,
                warehouse_id=warehouse_id,
                qty=qty,
                movement_type=reverse_type,
                ref_type=ref_type,
                ref_id=ref_id,
                note=note,
                tenant_id=tenant_id,
            )

        elif original_type in ("OUT", "TR_OUT"):
            return cls._apply_in(
                item_id=item_id,
                warehouse_id=warehouse_id,
                qty=qty,
                movement_type=reverse_type,
                ref_type=ref_type,
                ref_id=ref_id,
                note=note,
                tenant_id=tenant_id,
            )

        else:
            raise ValueError(InventoryErrors.REVERSAL_NOT_ALLOWED)

    # ============================================================
    #   EXECUTOR (WITH TENANT)
    # ============================================================

    @classmethod
    def execute(cls, operation, payload):

        tenant_id = payload["tenant_id"]

        if cls._before_execute_hook:
            cls._before_execute_hook(operation, payload)

        if operation == "receiving":
            result = cls._apply_in(
                item_id=payload["item_id"],
                warehouse_id=payload["warehouse_id"],
                qty=payload["qty"],
                movement_type="IN",
                ref_type=payload.get("ref_type"),
                ref_id=payload.get("ref_id"),
                supplier_id=payload.get("supplier_id"),
                note=payload.get("note"),
                tenant_id=tenant_id,
            )

        elif operation in ("shipment", "expiry_damage"):
            result = cls._apply_out(
                item_id=payload["item_id"],
                warehouse_id=payload["warehouse_id"],
                qty=payload["qty"],
                movement_type="OUT",
                ref_type=payload.get("ref_type"),
                ref_id=payload.get("ref_id"),
                note=payload.get("note"),
                tenant_id=tenant_id,
            )

        elif operation == "reservation":
            result = cls._apply_rsv(
                item_id=payload["item_id"],
                warehouse_id=payload["warehouse_id"],
                qty=payload["qty"],
                movement_type="RSV",
                ref_type=payload.get("ref_type"),
                ref_id=payload.get("ref_id"),
                note=payload.get("note"),
                tenant_id=tenant_id,
            )

        elif operation == "unreservation":
            result = cls._apply_urs(
                item_id=payload["item_id"],
                warehouse_id=payload["warehouse_id"],
                qty=payload["qty"],
                movement_type="URS",
                ref_type=payload.get("ref_type"),
                ref_id=payload.get("ref_id"),
                note=payload.get("note"),
                tenant_id=tenant_id,
            )

        elif operation == "adjustment":
            qty = payload["qty"]

            if qty > 0:
                result = cls._apply_in(
                    item_id=payload["item_id"],
                    warehouse_id=payload["warehouse_id"],
                    qty=qty,
                    movement_type="ADJ_IN",
                    ref_type="ADJUST",
                    ref_id=None,
                    supplier_id=payload.get("supplier_id"),
                    note=payload.get("note"),
                    tenant_id=tenant_id,
                )
            else:
                result = cls._apply_out(
                    item_id=payload["item_id"],
                    warehouse_id=payload["warehouse_id"],
                    qty=abs(qty),
                    movement_type="ADJ_OUT",
                    ref_type="ADJUST",
                    ref_id=None,
                    note=payload.get("note"),
                    tenant_id=tenant_id,
                )

        elif operation in ("correction", "cycle_count"):

            if operation == "cycle_count":
                item = cls._get_or_create_inventory_item(
                    item_id=payload["item_id"],
                    warehouse_id=payload["warehouse_id"],
                    tenant_id=tenant_id,
                )
                current_qty = item.on_hand
            else:
                current_qty = payload["current_qty"]

            target_qty = payload["target_qty"]

            if operation == "correction":
                cls._validator.validate_correction_policy(
                    current_qty=current_qty,
                    target_qty=target_qty,
                    # قبول reason (مثل عملية العكس) مع بقاء note للتوافق الخلفي
                    reason=payload.get("reason") or payload.get("note"),
                )
            else:
                cls._validator.validate_cycle_count_policy(
                    current_qty=current_qty,
                    target_qty=target_qty,
                )

            diff = target_qty - current_qty

            if diff == 0:
                result = None

            elif diff > 0:
                movement_type = "CORR_IN" if operation == "correction" else "CC_IN"
                result = cls._apply_in(
                    item_id=payload["item_id"],
                    warehouse_id=payload["warehouse_id"],
                    qty=diff,
                    movement_type=movement_type,
                    ref_type=payload.get("ref_type"),
                    ref_id=payload.get("ref_id"),
                    supplier_id=payload.get("supplier_id"),
                    note=payload.get("note"),
                    tenant_id=tenant_id,
                )

            else:
                movement_type = "CORR_OUT" if operation == "correction" else "CC_OUT"
                result = cls._apply_out(
                    item_id=payload["item_id"],
                    warehouse_id=payload["warehouse_id"],
                    qty=abs(diff),
                    movement_type=movement_type,
                    ref_type=payload.get("ref_type"),
                    ref_id=payload.get("ref_id"),
                    note=payload.get("note"),
                    tenant_id=tenant_id,
                )

        elif operation == "transfer":
            result = cls._apply_transfer(
                item_id=payload["item_id"],
                from_warehouse_id=payload["from_warehouse_id"],
                to_warehouse_id=payload["to_warehouse_id"],
                qty=payload["qty"],
                ref_type=payload.get("ref_type"),
                ref_id=payload.get("ref_id"),
                note=payload.get("note"),
                tenant_id=tenant_id,
            )

        elif operation == "reversal":
            result = cls.reverse_movement(
                movement_id=payload["movement_id"],
                reason=payload.get("reason"),
                tenant_id=tenant_id,
            )

        else:
            raise ValueError(f"عملية غير مدعومة حاليًا: {operation}")

        if cls._after_execute_hook:
            cls._after_execute_hook(operation, payload, result)

        return result

    # ============================================================
    #   LEGACY PUBLIC API (WITH TENANT)
    # ============================================================

    @staticmethod
    def apply_in(item_id, warehouse_id, qty, ref_type, ref_id, tenant_id, cost=None, supplier_id=None):
        return OperationsCoordinator._apply_in(
            item_id=item_id,
            warehouse_id=warehouse_id,
            qty=qty,
            movement_type="IN",
            ref_type=ref_type,
            ref_id=ref_id,
            supplier_id=supplier_id,
            note=None,
            tenant_id=tenant_id,
        )

    @staticmethod
    def apply_out(item_id, warehouse_id, qty, ref_type, ref_id, tenant_id):
        return OperationsCoordinator._apply_out(
            item_id=item_id,
            warehouse_id=warehouse_id,
            qty=qty,
            movement_type="OUT",
            ref_type=ref_type,
            ref_id=ref_id,
            note=None,
            tenant_id=tenant_id,
        )

    @staticmethod
    def apply_rsv(item_id, warehouse_id, qty, ref_type, ref_id, tenant_id):
        return OperationsCoordinator._apply_rsv(
            item_id=item_id,
            warehouse_id=warehouse_id,
            qty=qty,
            movement_type="RSV",
            ref_type=ref_type,
            ref_id=ref_id,
            note=None,
            tenant_id=tenant_id,
        )

    @staticmethod
    def apply_urs(item_id, warehouse_id, qty, ref_type, ref_id, tenant_id):
        return OperationsCoordinator._apply_urs(
            item_id=item_id,
            warehouse_id=warehouse_id,
            qty=qty,
            movement_type="URS",
            ref_type=ref_type,
            ref_id=ref_id,
            note=None,
            tenant_id=tenant_id,
        )

    @staticmethod
    def apply_com(item_id, warehouse_id, qty, ref_type, ref_id, tenant_id):
        return OperationsCoordinator._apply_com(
            item_id=item_id,
            warehouse_id=warehouse_id,
            qty=qty,
            movement_type="COM",
            ref_type=ref_type,
            ref_id=ref_id,
            note=None,
            tenant_id=tenant_id,
        )

    @staticmethod
    def apply_transfer(item_id, from_warehouse_id, to_warehouse_id, qty, tenant_id, ref_type="TRANSFER", ref_id=None):
        return OperationsCoordinator._apply_transfer(
            item_id=item_id,
            from_warehouse_id=from_warehouse_id,
            to_warehouse_id=to_warehouse_id,
            qty=qty,
            ref_type=ref_type,
            ref_id=ref_id,
            note=None,
            tenant_id=tenant_id,
        )