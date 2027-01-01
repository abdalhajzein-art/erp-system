from datetime import datetime
from extensions import db

from modules.shipments.models.shipments_model import ShipmentHeader, ShipmentLine
from modules.inventory.services.core.operations_coordinator import OperationsCoordinator


class ShipmentService:
    @staticmethod
    def _get_header(shipment_id: int, tenant_id: int = None) -> ShipmentHeader:
        q = ShipmentHeader.query.filter_by(id=shipment_id)
        if tenant_id is not None:
            q = q.filter_by(tenant_id=tenant_id)
        return q.first()

    # ============================================================
    #   إنشاء مستند شحن جديد
    # ============================================================
    @staticmethod
    def create_shipment(customer_id: int, warehouse_id: int, tenant_id: int, note: str = None) -> ShipmentHeader:
        from modules.warehouses.models.warehouses_model import Warehouse

        warehouse = Warehouse.query.filter_by(id=warehouse_id, tenant_id=tenant_id).first()
        if not warehouse:
            raise ValueError("المستودع غير موجود أو خارج نطاق الشركة")

        header = ShipmentHeader(
            customer_id=customer_id,
            warehouse_id=warehouse_id,
            tenant_id=tenant_id,
            status="draft",
            note=note,
            created_at=datetime.utcnow(),
        )

        db.session.add(header)
        db.session.commit()
        return header

    # ============================================================
    #   إضافة سطور الشحن
    # ============================================================
    @staticmethod
    def add_lines(shipment_id: int, lines_data: list[dict], tenant_id: int = None) -> ShipmentHeader:
        header = ShipmentService._get_header(shipment_id, tenant_id)
        if not header:
            raise ValueError("❌ مستند الشحن غير موجود")

        if not header.is_draft:
            raise ValueError("❌ لا يمكن تعديل مستند غير مسودّة")

        if not lines_data or not isinstance(lines_data, list):
            raise ValueError("❌ لا توجد بيانات صالحة لإضافة السطور")

        any_line_created = False

        for payload in lines_data:
            try:
                item_id = int(payload.get("item_id") or 0)
                qty = float(payload.get("quantity") or 0)
                unit = payload.get("unit")
                price = float(payload.get("unit_price") or 0)
                so_item_id = payload.get("sales_order_item_id")
            except Exception:
                raise ValueError("❌ بيانات السطر غير صالحة")

            if qty <= 0:
                continue

            line = ShipmentLine(
                header_id=header.id,
                item_id=item_id,
                quantity=qty,
                unit=unit,
                unit_price=price,
                sales_order_item_id=so_item_id,
                created_at=datetime.utcnow(),
            )

            db.session.add(line)
            any_line_created = True

        if not any_line_created:
            raise ValueError("❌ لا توجد أي سطور صالحة للإضافة")

        db.session.commit()
        return header

    # ============================================================
    #   تأكيد الشحن (OUT — من المحجوز والمخصص للشحن)
    # ============================================================
    @staticmethod
    def confirm_shipment(shipment_id: int, tenant_id: int = None) -> ShipmentHeader:
        header = ShipmentService._get_header(shipment_id, tenant_id)
        if not header:
            raise ValueError("❌ مستند الشحن غير موجود")

        if not header.is_draft:
            raise ValueError("❌ لا يمكن تأكيد مستند غير مسودّة")

        if not header.lines:
            raise ValueError("❌ لا يمكن تأكيد مستند بدون سطور")

        # تنفيذ OUT لكل سطر — استهلاك من المحجوز والمخصص للشحن
        for line in header.lines:
            OperationsCoordinator.apply_out(
                item_id=line.item_id,
                warehouse_id=header.warehouse_id,
                qty=line.quantity,
                ref_type="shipment",
                ref_id=header.id,
                tenant_id=header.tenant_id,
            )

        header.status = "confirmed"
        header.confirmed_at = datetime.utcnow()

        db.session.commit()
        return header

    # ============================================================
    #   إلغاء الشحن
    # ============================================================
    @staticmethod
    def cancel_shipment(shipment_id: int, tenant_id: int = None) -> ShipmentHeader:
        header = ShipmentService._get_header(shipment_id, tenant_id)
        if not header:
            raise ValueError("❌ مستند الشحن غير موجود")

        if header.is_confirmed:
            raise ValueError("❌ لا يمكن إلغاء مستند تم تأكيده")

        header.status = "cancelled"
        db.session.commit()
        return header

    # ============================================================
    #   جلب مستند شحن
    # ============================================================
    @staticmethod
    def get_shipment(shipment_id: int, tenant_id: int = None) -> ShipmentHeader:
        return ShipmentService._get_header(shipment_id, tenant_id)