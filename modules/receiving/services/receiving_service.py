from datetime import datetime
from extensions import db

from modules.receiving.models.receiving_header import ReceivingHeader
from modules.receiving.models.receiving_line import ReceivingLine
from modules.inventory.services.core.operations_coordinator import OperationsCoordinator


class ReceivingService:

    # ============================================================
    #   إنشاء مستند استلام جديد
    # ============================================================
    @staticmethod
    def create_receiving(supplier_id: int, warehouse_id: int, po_id: int, notes=None):
        header = ReceivingHeader(
            supplier_id=supplier_id,
            warehouse_id=warehouse_id,
            po_id=po_id,
            notes=notes,
            status="draft",
            created_at=datetime.utcnow(),
        )
        db.session.add(header)
        db.session.commit()
        return header

    # ============================================================
    #   إضافة سطور (واجهة الاستلام)
    # ============================================================
    @staticmethod
    def add_lines(receiving_id: int, lines_data: list[dict]):
        header = ReceivingHeader.query.get(receiving_id)
        if not header:
            raise ValueError("❌ مستند الاستلام غير موجود")

        if not header.is_draft:
            raise ValueError("❌ لا يمكن تعديل مستند غير مسودّة")

        from modules.purchase_orders.models.purchase_order_model import PurchaseOrderItem
        po_items = PurchaseOrderItem.query.filter_by(purchase_order_id=header.po_id).all()
        po_map = {item.item_id: item for item in po_items}

        for payload in lines_data:
            item_id = payload.get("item_id")
            qty = float(payload.get("received_qty") or payload.get("quantity") or 0)
            price = float(payload.get("unit_price") or 0)

            if qty <= 0:
                continue

            po_item = po_map.get(item_id)
            if not po_item:
                raise ValueError(f"❌ لا يوجد سطر PO لهذا الصنف item_id={item_id}")

            # السعر الأصلي من الـ PO
            po_price = float(po_item.unit_price or 0)

            # حساب الفروقات
            variance_amount = price - po_price
            variance_percent = (variance_amount / po_price * 100) if po_price else 0

            line = ReceivingLine(
                header_id=header.id,
                item_id=item_id,
                po_item_id=po_item.id,
                received_qty=qty,
                unit_price=price,
                po_unit_price=po_price,
                variance_amount=variance_amount,
                variance_percent=variance_percent,
                created_at=datetime.utcnow(),
            )
            db.session.add(line)

        db.session.commit()
        return header

    # ============================================================
    #   تأكيد الاستلام
    # ============================================================
    @staticmethod
    def confirm_receiving(receiving_id: int, lines_data: list[dict] | None = None):
        from flask_login import current_user

        header = ReceivingHeader.query.get(receiving_id)
        if not header:
            raise ValueError("❌ مستند الاستلام غير موجود")

        if not header.is_draft:
            raise ValueError("❌ لا يمكن تأكيد مستند غير مسودّة")

        # إذا السكربت الثاني مرّر lines_data → نضيفها الآن
        if lines_data:
            ReceivingService._add_lines_internal(header, lines_data)

        if not header.lines:
            raise ValueError("❌ لا يمكن تأكيد مستند بدون سطور")

        ReceivingService._validate_over_receiving(header)

        # تنفيذ IN
        for line in header.lines:
            OperationsCoordinator.apply_in(
                item_id=line.item_id,
                warehouse_id=header.warehouse_id,
                qty=line.received_qty,
                ref_type="receiving",
                ref_id=header.id,
                tenant_id=current_user.tenant_id,
            )

        header.status = "confirmed"
        header.received_at = datetime.utcnow()
        db.session.commit()
        return header

    # ============================================================
    #   دوال داخلية
    # ============================================================
    @staticmethod
    def _add_lines_internal(header, lines_data):
        from modules.purchase_orders.models.purchase_order_model import PurchaseOrderItem
        po_items = PurchaseOrderItem.query.filter_by(purchase_order_id=header.po_id).all()
        po_map = {item.id: item for item in po_items}

        for payload in lines_data:
            po_item_id = payload.get("po_item_id")
            item_id = payload.get("item_id")
            qty = float(payload.get("received_qty") or payload.get("quantity") or 0)
            price = float(payload.get("unit_price") or 0)

            if qty <= 0:
                continue

            po_item = po_map.get(po_item_id)
            if not po_item:
                raise ValueError("❌ لا يوجد سطر PO مطابق")

            po_price = float(po_item.unit_price or 0)
            variance_amount = price - po_price
            variance_percent = (variance_amount / po_price * 100) if po_price else 0

            line = ReceivingLine(
                header_id=header.id,
                item_id=item_id,
                po_item_id=po_item_id,
                received_qty=qty,
                unit_price=price,
                po_unit_price=po_price,
                variance_amount=variance_amount,
                variance_percent=variance_percent,
                created_at=datetime.utcnow(),
            )
            db.session.add(line)

        db.session.commit()

    @staticmethod
    def _validate_over_receiving(header):
        from modules.purchase_orders.models.purchase_order_model import PurchaseOrderItem

        po_items = PurchaseOrderItem.query.filter_by(purchase_order_id=header.po_id).all()
        po_map = {item.id: item for item in po_items}

        for line in header.lines:
            po_item = po_map.get(line.po_item_id)
            if not po_item:
                raise ValueError("❌ لا يوجد سطر PO مطابق")

            ordered = float(po_item.quantity or 0)

            prev_received = sum(
                l.received_qty
                for h in header.purchase_order.receiving_headers
                for l in h.lines
                if h.status == "confirmed" and l.po_item_id == po_item.id
            )

            if prev_received + line.received_qty > ordered:
                raise ValueError(
                    f"❌ استلام زائد! المطلوب: {ordered}, المستلم سابقًا: {prev_received}, الجديد: {line.received_qty}"
                )