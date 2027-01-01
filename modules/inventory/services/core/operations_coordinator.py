# -*- coding: utf-8 -*-
"""
modules/inventory/services/core/operations_coordinator.py — المنسّق الموحّد
لعمليات المخزون.

المرحلة 4 (صرامة القلب المحاسبي والمخزني):
  • كل حركة — استلام، بيع، مرتجع، تلف، جرد، تحويل، حجز، عكس — تسجّل
    on_hand_before / on_hand_after وunit_cost / total_cost. المعادلات في
    inventory_engine/costing.py وحدها (المتوسط المتحرك).
  • tenant_id اختياري في الواجهة القديمة: إن لم يُمرَّر يُشتق من مستأجر
    الجلسة (flask.g.current_tenant_id) ولا يُقبل من العميل. المسارات التي كانت
    تستدعي بلا مستأجر (تلف، حجز، إلغاء أمر بيع، نقاط movement/*) كانت تنهار
    بـ TypeError؛ الآن تعمل بمستأجر الجلسة.
  • عكس حركة يعيد البضاعة بتكلفتها الأصلية ويؤشّر الحركة الأصلية is_reversed.
"""
from datetime import datetime
from typing import Any, Dict, Callable, Optional

from extensions import db

from modules.inventory.models.inventory_model import InventoryItem
from modules.inventory.models.stock_movement_model import StockMovement
from modules.inventory.models.stock_transfer_model import StockTransfer
from modules.inventory.services.inventory_engine.validation import ValidationEngine
from modules.inventory.services.inventory_engine.errors import InventoryErrors
from modules.inventory.services.inventory_engine.costing import CostingEngine, _num, QTY_EPSILON

# الأنواع القابلة للعكس وعكسها
REVERSIBLE_TYPES = ("IN", "OUT", "TR_IN", "TR_OUT")


def resolve_tenant_id(tenant_id=None) -> int:
    """مستأجر العملية: الصريح من المستند، وإلا مستأجر الجلسة، وإلا خطأ.

    لا يُقبل مستأجر من حمولة العميل: المتصل إما يمرّر مستأجر مستنده (الذي قرئه
    عبر فلتر العزل) أو لا يمرّر شيئًا فيُشتق من سياق الطلب.
    """
    if tenant_id is not None:
        return int(tenant_id)
    try:
        from flask import g, has_request_context
        from flask_login import current_user

        if has_request_context():
            session_tenant = getattr(g, "current_tenant_id", None)
            if session_tenant is None and getattr(current_user, "is_authenticated", False):
                session_tenant = getattr(current_user, "tenant_id", None)
            if session_tenant is not None:
                return int(session_tenant)
    except Exception:
        pass
    raise ValueError("لا يوجد سياق شركة لتنفيذ عملية المخزون")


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
                avg_unit_cost=0,
            )
            db.session.add(item)

        # رصيد قديم أُنشئ قبل عمود التكلفة: قيمة NULL تُعامَل صفرًا
        if item.avg_unit_cost is None:
            item.avg_unit_cost = 0.0

        return item

    # ============================================================
    #   MOVEMENT CREATION (WITH TENANT)
    # ============================================================

    @staticmethod
    def _item_for_tenant(item_id: int, tenant_id: int):
        """الصنف يجب أن يخص شركة العملية — لا حركة على صنف مستأجر آخر.

        (رصيد مخزون معلّق لا يحمّل علاقته بالصنف تلقائيًا، لذا يُقرأ صراحة.)
        """
        from modules.items.models.items_model import Item

        item = db.session.get(Item, item_id)
        if item is None or int(item.tenant_id) != int(tenant_id):
            raise ValueError("❌ الصنف غير موجود في هذه الشركة")
        return item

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
        on_hand_before: float,
        on_hand_after: float,
        unit_cost: float = 0.0,
        total_cost: float = 0.0,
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
            on_hand_before=on_hand_before,
            on_hand_after=on_hand_after,
            unit_cost=unit_cost,
            total_cost=total_cost,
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

    # ---------------------------------------------------------
    # دخول (IN) — بالمتوسط المتحرك
    # ---------------------------------------------------------
    @classmethod
    def _apply_in(cls, *, item_id, warehouse_id, qty, movement_type, ref_type, ref_id,
                  supplier_id=None, note=None, tenant_id=None, unit_cost=None):
        cls._ensure_positive_qty(qty, "❌ الكمية المستلمة يجب أن تكون أكبر من الصفر")
        tenant_id = resolve_tenant_id(tenant_id)
        item = cls._get_or_create_inventory_item(item_id, warehouse_id, tenant_id)

        before = _num(item.on_hand)
        before_value = before * _num(item.avg_unit_cost)
        # تكلفة الدخول: صريحة من المستند، وإلا متوسط الصنف، وإلا سعر الشراء (لا سعر البيع)
        item_cost_price = _num(getattr(cls._item_for_tenant(item_id, tenant_id), "cost_price", None))
        cost = CostingEngine.receipt_unit_cost(unit_cost, _num(item.avg_unit_cost), item_cost_price)

        after, _value, avg = CostingEngine.moving_average(before, before_value, qty, cost)
        item.on_hand = after
        item.avg_unit_cost = avg
        item.updated_at = datetime.utcnow()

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
            on_hand_before=before,
            on_hand_after=after,
            unit_cost=cost,
            total_cost=CostingEngine.issue_cost(qty, cost),
        )
        return item

    # ---------------------------------------------------------
    # خروج (OUT) — بالمتوسط المتحرك (أو بتكلفة صريحة لعكس دخول)
    # ---------------------------------------------------------
    @classmethod
    def _apply_out(cls, *, item_id, warehouse_id, qty, movement_type, ref_type, ref_id, note,
                   tenant_id=None, at_cost=None):
        cls._ensure_positive_qty(qty, "❌ الكمية المصروفة يجب أن تكون أكبر من الصفر")
        tenant_id = resolve_tenant_id(tenant_id)
        item = cls._get_or_create_inventory_item(item_id, warehouse_id, tenant_id)

        cls._validator.validate_negative_stock_policy(item, -qty)
        cls._ensure_sufficient_on_hand(item, qty, "❌ لا يمكن صرف كمية أكبر من الرصيد الفعلي")

        before = _num(item.on_hand)

        # التكلفة: المتوسط المتحرك لحظة الصرف، أو التكلفة الأصلية عند عكس دخول
        before_value = before * _num(item.avg_unit_cost)
        if at_cost is not None:
            cost = _num(at_cost)
        else:
            cost = _num(item.avg_unit_cost)
        total_cost = CostingEngine.issue_cost(qty, cost)

        # خصم فعلي من المستودع
        after = before - qty
        item.on_hand = after
        remaining_value = before_value - total_cost
        if after <= QTY_EPSILON:
            item.on_hand = max(after, 0.0)
            # نفاد الرصيد: يبقى المتوسط مرجعًا للتكلفة التالية لكن قيمة الرصيد صفر
        elif remaining_value > 0:
            item.avg_unit_cost = remaining_value / after
        else:
            item.avg_unit_cost = 0.0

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
            on_hand_before=before,
            on_hand_after=item.on_hand,
            unit_cost=cost,
            total_cost=total_cost,
        )

        return item

    # ---------------------------------------------------------
    # حجز / فك حجز / تسليم من المحجوز
    # ---------------------------------------------------------
    @classmethod
    def _apply_rsv(cls, *, item_id, warehouse_id, qty, movement_type, ref_type, ref_id, note, tenant_id=None):
        cls._ensure_positive_qty(qty, "❌ الكمية المحجوزة يجب أن تكون أكبر من الصفر")
        tenant_id = resolve_tenant_id(tenant_id)
        item = cls._get_or_create_inventory_item(item_id, warehouse_id, tenant_id)

        if item.available < qty:
            raise ValueError(InventoryErrors.RESERVATION_EXCEEDS_AVAILABLE)

        before = _num(item.on_hand)
        item.reserved = _num(item.reserved) + qty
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
            on_hand_before=before,
            on_hand_after=before,
            unit_cost=0.0,
            total_cost=0.0,
        )

        return item

    @classmethod
    def _apply_urs(cls, *, item_id, warehouse_id, qty, movement_type, ref_type, ref_id, note, tenant_id=None):
        cls._ensure_positive_qty(qty, "❌ الكمية الملغاة يجب أن تكون أكبر من الصفر")
        tenant_id = resolve_tenant_id(tenant_id)
        item = cls._get_or_create_inventory_item(item_id, warehouse_id, tenant_id)
        cls._ensure_sufficient_reserved(item, qty, "❌ لا يمكن إلغاء حجز أكثر من المحجوز")

        before = _num(item.on_hand)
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
            on_hand_before=before,
            on_hand_after=before,
            unit_cost=0.0,
            total_cost=0.0,
        )

        return item

    @classmethod
    def _apply_com(cls, *, item_id, warehouse_id, qty, movement_type, ref_type, ref_id, note, tenant_id=None):
        cls._ensure_positive_qty(qty, "❌ الكمية المسلّمة يجب أن تكون أكبر من الصفر")
        tenant_id = resolve_tenant_id(tenant_id)
        item = cls._get_or_create_inventory_item(item_id, warehouse_id, tenant_id)
        cls._ensure_sufficient_reserved(item, qty, "❌ لا يمكن تسليم كمية أكبر من المحجوز")

        before = _num(item.on_hand)
        before_value = before * _num(item.avg_unit_cost)
        cost = _num(item.avg_unit_cost)
        total_cost = CostingEngine.issue_cost(qty, cost)

        item.reserved -= qty
        after = before - qty
        item.on_hand = after
        remaining_value = before_value - total_cost
        if after <= QTY_EPSILON:
            item.on_hand = max(after, 0.0)
        elif remaining_value > 0:
            item.avg_unit_cost = remaining_value / after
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
            on_hand_before=before,
            on_hand_after=item.on_hand,
            unit_cost=cost,
            total_cost=total_cost,
        )

        return item

    # ============================================================
    #   TRANSFER (WITH TENANT) — التكلفة تنتقل مع البضاعة
    # ============================================================

    @classmethod
    def _apply_transfer(cls, *, item_id, from_warehouse_id, to_warehouse_id, qty, ref_type, ref_id, note,
                        tenant_id=None):
        cls._ensure_positive_qty(qty, "❌ الكمية المحوّلة يجب أن تكون أكبر من الصفر")
        tenant_id = resolve_tenant_id(tenant_id)

        if from_warehouse_id == to_warehouse_id:
            raise ValueError(InventoryErrors.TRANSFER_SAME_WAREHOUSE)

        source = cls._get_or_create_inventory_item(item_id, from_warehouse_id, tenant_id)
        if source.on_hand < qty:
            raise ValueError("❌ لا يمكن تحويل كمية أكبر من الرصيد الفعلي")
        # تكلفة التحويل = متوسط المستودع المصدر (تبقى مع البضاعة في الوجهة)
        transfer_cost = _num(source.avg_unit_cost)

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
            unit_cost=transfer_cost if transfer_cost > 0 else None,
        )

        return transfer

    # ============================================================
    #   REVERSAL (WITH TENANT)
    # ============================================================

    @classmethod
    def reverse_movement(cls, *, movement_id, reason, tenant_id=None):
        tenant_id = resolve_tenant_id(tenant_id)

        movement = StockMovement.query.filter_by(id=movement_id, tenant_id=tenant_id).first()
        if not movement:
            raise ValueError("❌ الحركة غير موجودة.")

        # منع العكس المزدوج — إذا للحركة REV سابق
        existing_rev = StockMovement.query.filter_by(
            reference_type="REV",
            reference_id=movement.id,
            tenant_id=tenant_id
        ).first()
        if existing_rev or movement.is_reversed:
            raise ValueError("❌ تم عكس هذه الحركة مسبقًا ولا يمكن عكسها مرة أخرى.")

        original_type = movement.movement_type

        cls._validator.validate_reversal_policy(movement)

        if original_type not in cls._REVERSAL_MAP:
            raise ValueError(InventoryErrors.REVERSAL_NOT_ALLOWED)

        reverse_type = cls._REVERSAL_MAP[original_type]
        qty = abs(_num(movement.quantity))
        if qty <= 0:
            raise ValueError(InventoryErrors.REVERSAL_NOT_ALLOWED)

        item_id = movement.item_id
        warehouse_id = movement.warehouse_id

        ref_type = "REV"
        ref_id = movement.id

        note = reason or f"Reversal of movement #{movement.id}"

        # تكلفة العكس = التكلفة الأصلية للحركة المعكوسة (تعيد الدفتر لحالته)
        original_unit_cost = _num(movement.unit_cost) if _num(movement.quantity) else 0.0
        if original_unit_cost <= 0 and qty > 0:
            original_unit_cost = round(_num(movement.total_cost) / qty, 6)

        if original_type in ("IN", "TR_IN"):
            result = cls._apply_out(
                item_id=item_id,
                warehouse_id=warehouse_id,
                qty=qty,
                movement_type=reverse_type,
                ref_type=ref_type,
                ref_id=ref_id,
                note=note,
                tenant_id=tenant_id,
                at_cost=original_unit_cost,
            )

        elif original_type in ("OUT", "TR_OUT"):
            result = cls._apply_in(
                item_id=item_id,
                warehouse_id=warehouse_id,
                qty=qty,
                movement_type=reverse_type,
                ref_type=ref_type,
                ref_id=ref_id,
                note=note,
                tenant_id=tenant_id,
                unit_cost=original_unit_cost,
            )

        else:
            raise ValueError(InventoryErrors.REVERSAL_NOT_ALLOWED)

        movement.is_reversed = True
        movement.reversed_at = datetime.utcnow()

        return result

    # ============================================================
    #   EXECUTOR (WITH TENANT)
    # ============================================================

    @classmethod
    def execute(cls, operation, payload):
        if not isinstance(payload, dict):
            raise ValueError("حمولة العملية يجب أن تكون قاموسًا")

        # المستأجر: من المستند فقط — النقاط تستمدّه من الجلسة ولا تمرّره من العميل
        tenant_id = resolve_tenant_id(payload.get("tenant_id"))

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
                unit_cost=payload.get("unit_cost", payload.get("cost")),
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
                    unit_cost=payload.get("unit_cost", payload.get("cost")),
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
                    unit_cost=payload.get("unit_cost", payload.get("cost")),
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
    #   LEGACY PUBLIC API — tenant_id اختياري (يُشتق من الجلسة عند غيابه)
    # ============================================================

    @staticmethod
    def apply_in(item_id, warehouse_id, qty, ref_type, ref_id, tenant_id=None, cost=None, supplier_id=None):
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
            unit_cost=cost,
        )

    @staticmethod
    def apply_out(item_id, warehouse_id, qty, ref_type, ref_id, tenant_id=None, note=None, at_cost=None):
        return OperationsCoordinator._apply_out(
            item_id=item_id,
            warehouse_id=warehouse_id,
            qty=qty,
            movement_type="OUT",
            ref_type=ref_type,
            ref_id=ref_id,
            note=note,
            tenant_id=tenant_id,
            at_cost=at_cost,
        )

    @staticmethod
    def apply_rsv(item_id, warehouse_id, qty, ref_type, ref_id, tenant_id=None):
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
    def apply_urs(item_id, warehouse_id, qty, ref_type, ref_id, tenant_id=None):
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
    def apply_com(item_id, warehouse_id, qty, ref_type, ref_id, tenant_id=None):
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
    def apply_transfer(item_id, from_warehouse_id, to_warehouse_id, qty, tenant_id=None,
                       ref_type="TRANSFER", ref_id=None, note=None):
        return OperationsCoordinator._apply_transfer(
            item_id=item_id,
            from_warehouse_id=from_warehouse_id,
            to_warehouse_id=to_warehouse_id,
            qty=qty,
            ref_type=ref_type,
            ref_id=ref_id,
            note=note,
            tenant_id=tenant_id,
        )
