from dataclasses import dataclass
from typing import Optional, Tuple
from uuid import uuid4

from extensions import db
from models.inventory import InventoryItem
from models.stock_movement import StockMovement


@dataclass
class AvailabilityResult:
    ok: bool
    available_qty: float
    message: Optional[str] = None


@dataclass
class ReservationResult:
    ok: bool
    token: Optional[str] = None
    message: Optional[str] = None


class InventoryCoordinator:
    """
    محرك مخزون:
    - إدارة on_hand / reserved / incoming
    - حجز / فك حجز / تسليم / استلام PO
    """

    # -----------------------------
    # Helpers
    # -----------------------------
    def _get_or_create_record(self, item_id: int, warehouse_id: int) -> InventoryItem:
        record = InventoryItem.query.filter_by(
            item_id=item_id,
            warehouse_id=warehouse_id
        ).first()

        if not record:
            record = InventoryItem(
                item_id=item_id,
                warehouse_id=warehouse_id,
                on_hand=0,
                reserved=0,
                incoming=0,
            )
            db.session.add(record)
            db.session.flush()

        return record

    # -----------------------------
    # Availability
    # -----------------------------
    def check_availability(self, item_id: int, warehouse_id: int, requested_qty: float) -> AvailabilityResult:
        record = self._get_or_create_record(item_id, warehouse_id)
        available = record.available

        if available >= requested_qty:
            return AvailabilityResult(ok=True, available_qty=available)

        return AvailabilityResult(
            ok=False,
            available_qty=available,
            message=f"الكمية المتاحة للصنف {item_id} في المستودع {warehouse_id} هي {available} فقط."
        )

    def check_order_items(self, order) -> Tuple[bool, Optional[str]]:
        for line in order.items:
            result = self.check_availability(
                item_id=line.item_id,
                warehouse_id=order.warehouse_id,
                requested_qty=line.quantity,
            )
            if not result.ok:
                return False, result.message
        return True, None

    # -----------------------------
    # Reservation
    # -----------------------------
    def reserve_order(self, order) -> ReservationResult:
        """
        حجز كل كميات أمر البيع.
        """
        ok, message = self.check_order_items(order)
        if not ok:
            return ReservationResult(ok=False, message=message)

        token = f"RSV-{uuid4().hex[:10]}"

        for line in order.items:
            record = self._get_or_create_record(line.item_id, order.warehouse_id)
            record.reserved += line.quantity

            movement = StockMovement(
                item_id=line.item_id,
                warehouse_id=order.warehouse_id,
                movement_type="RSV",
                quantity=line.quantity,
                reference_id=order.id,
                reference_type="SO",
                reservation_token=token,
                note=f"حجز لأمر بيع رقم {order.id}",
            )
            db.session.add(movement)

        db.session.commit()
        return ReservationResult(ok=True, token=token)

    def unreserve_order(self, order) -> None:
        """
        فك حجز كل كميات أمر البيع (عند الإلغاء مثلاً).
        """
        for line in order.items:
            record = self._get_or_create_record(line.item_id, order.warehouse_id)
            record.reserved -= line.quantity

            movement = StockMovement(
                item_id=line.item_id,
                warehouse_id=order.warehouse_id,
                movement_type="URS",
                quantity=line.quantity,
                reference_id=order.id,
                reference_type="SO",
                note=f"فك حجز لأمر بيع رقم {order.id}",
            )
            db.session.add(movement)

        db.session.commit()

    # -----------------------------
    # Commit Shipment (SO Delivery)
    # -----------------------------
    def commit_shipment(self, order) -> bool:
        """
        تحويل الحجز إلى خروج فعلي:
        - reserved-- لكل صنف
        - on_hand-- لكل صنف
        """
        # تحقق أولاً
        for line in order.items:
            record = self._get_or_create_record(line.item_id, order.warehouse_id)
            if record.reserved < line.quantity or record.on_hand < line.quantity:
                return False

        # نفّذ
        for line in order.items:
            record = self._get_or_create_record(line.item_id, order.warehouse_id)
            record.reserved -= line.quantity
            record.on_hand -= line.quantity

            movement = StockMovement(
                item_id=line.item_id,
                warehouse_id=order.warehouse_id,
                movement_type="COM",
                quantity=line.quantity,
                reference_id=order.id,
                reference_type="SO",
                note=f"تسليم أمر بيع رقم {order.id}",
            )
            db.session.add(movement)

        db.session.commit()
        return True

    # -----------------------------
    # PO Receiving (INCOMING → ON_HAND)
    # -----------------------------
    def receive_po_item(self, po, line) -> None:
        """
        استلام سطر من أمر شراء:
        - on_hand++
        - حركة IN
        """
        record = self._get_or_create_record(line.item_id, po.warehouse_id)
        record.on_hand += line.quantity

        movement = StockMovement(
            item_id=line.item_id,
            warehouse_id=po.warehouse_id,
            supplier_id=po.supplier_id,
            movement_type="IN",
            quantity=line.quantity,
            reference_id=po.id,
            reference_type="PO",
            note=f"استلام أمر شراء رقم {po.po_number}",
        )
        db.session.add(movement)
        db.session.commit()