from extensions import db
from modules.reservations.models.reservations_model import Reservation, STATUS_ACTIVE, STATUS_CANCELLED
from modules.sales_orders.models.sales_orders_model import SalesOrderItem
from modules.inventory.services.core.operations_coordinator import OperationsCoordinator


class ReservationService:

    def create_reservation(self, order_item_id, qty, tenant_id):
        order_item = SalesOrderItem.query.get(order_item_id)
        if not order_item:
            raise ValueError("❌ سطر أمر البيع غير موجود")

        if qty <= 0:
            raise ValueError("❌ الكمية يجب أن تكون أكبر من الصفر")

        if order_item.remaining_qty < qty:
            raise ValueError("❌ الكمية المطلوبة للحجز أكبر من الكمية المتبقية في الطلب")

        warehouse_id = order_item.sales_order.warehouse_id
        item_id = order_item.item_id

        # Apply reservation to inventory
        OperationsCoordinator.apply_rsv(
            item_id=item_id,
            warehouse_id=warehouse_id,
            qty=qty,
            ref_type="SO_ITEM",
            ref_id=order_item_id,
            tenant_id=tenant_id or order_item.sales_order.tenant_id,
        )

        reservation = Reservation(
            order_item_id=order_item_id,
            item_id=item_id,
            warehouse_id=warehouse_id,
            qty=qty,
            status=STATUS_ACTIVE,
            tenant_id=tenant_id
        )

        db.session.add(reservation)
        return reservation

    def cancel_reservation(self, reservation_id):
        reservation = Reservation.query.get(reservation_id)
        if not reservation:
            raise ValueError("❌ الحجز غير موجود")

        if reservation.status == STATUS_CANCELLED:
            return reservation

        # Reverse reservation in inventory
        OperationsCoordinator.apply_urs(
            item_id=reservation.item_id,
            warehouse_id=reservation.warehouse_id,
            qty=reservation.qty,
            ref_type="SO_ITEM",
            ref_id=reservation.order_item_id,
            tenant_id=reservation.tenant_id,
        )

        reservation.status = STATUS_CANCELLED
        return reservation

    def get_reservations_by_order(self, order_id):
        return Reservation.query.join(SalesOrderItem).filter(
            SalesOrderItem.sales_order_id == order_id
        ).all()

    def get_reservations_by_item(self, item_id):
        return Reservation.query.filter_by(item_id=item_id).all()

    def get_total_reserved(self, item_id, warehouse_id):
        q = db.session.query(
            db.func.sum(Reservation.qty)
        ).filter(
            Reservation.item_id == item_id,
            Reservation.warehouse_id == warehouse_id,
            Reservation.status == STATUS_ACTIVE
        ).scalar()

        return q or 0.0