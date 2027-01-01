# -*- coding: utf-8 -*-
from datetime import datetime
from extensions import db

from modules.receiving.models.receiving_header import ReceivingHeader
from modules.receiving.models.receiving_line import ReceivingLine
from modules.inventory.services.core.operations_coordinator import OperationsCoordinator


class ReceivingService:
    """مستندات الاستلام (GRN).

    المرحلة 4: التأكيد ينفّذ IN بمستأجر المستند (لا current_user.tenant_id الذي
    ينكسر أثناء انتحال مالك النظام) وبتكلفة سطر الاستلام، ثم يرحّل قيدًا محاسبيًا
    معزولًا للمستند (مدين: المخزون / دائن: الموردون) بقيمة المستند الفعلية.
    """

    # ============================================================
    #   إنشاء مستند استلام جديد — المستأجر يُشتق من أمر الشراء عند الإدراج
    # ============================================================
    @staticmethod
    def create_receiving(po_id: int, supplier_id: int | None = None, warehouse_id: int | None = None, notes=None):
        from modules.purchase_orders.models.purchase_order_model import PurchaseOrder

        order = PurchaseOrder.query.get(po_id)
        if not order:
            raise ValueError("❌ أمر الشراء غير موجود")

        header = ReceivingHeader(
            supplier_id=supplier_id or order.supplier_id,
            warehouse_id=warehouse_id or order.warehouse_id,
            po_id=po_id,
            notes=notes,
            status="draft",
            created_at=datetime.utcnow(),
        )
        db.session.add(header)
        db.session.commit()
        return header

    # ============================================================
    #   قراءة مستند
    # ============================================================
    @staticmethod
    def get_receiving(receiving_id: int):
        return ReceivingHeader.query.get(receiving_id)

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

            # السعر الأصلي من الـ PO — وسعر الاستلام يساوي ما أدخله المستخدم أو سعر أمر الشراء
            po_price = float(po_item.unit_price or 0)
            if price <= 0:
                price = po_price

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

        tenant_id = header.tenant_id
        if tenant_id is None:
            raise ValueError("❌ مستند الاستلام بلا شركة")

        # تنفيذ IN — بتكلفة سطر الاستلام وسعر أمر الشراء كمرجع
        from modules.purchase_orders.models.purchase_order_model import PurchaseOrderItem
        po_prices = {
            row.id: float(row.unit_price or 0)
            for row in PurchaseOrderItem.query.filter_by(purchase_order_id=header.po_id).all()
        }
        for line in header.lines:
            unit_cost = float(line.unit_price or 0) or po_prices.get(line.po_item_id, 0.0)
            OperationsCoordinator.apply_in(
                item_id=line.item_id,
                warehouse_id=header.warehouse_id,
                qty=line.received_qty,
                ref_type="receiving",
                ref_id=header.id,
                tenant_id=tenant_id,
                cost=unit_cost,
            )
            line.total_cost = round(float(line.received_qty) * unit_cost, 2)

        header.status = "confirmed"
        header.received_at = datetime.utcnow()
        header.total_received_qty_cache = header.total_received_qty()
        header.total_received_value = round(sum(float(ln.total_cost or 0) for ln in header.lines), 2)
        db.session.commit()

        # 🔗 قيد محاسبي معزول للمستند (المخزون / الموردون) — فشله لا يتراجع عن الاستلام
        try:
            from modules.accounting.services.posting_service import post_receiving_journal
            post_receiving_journal(header.id)
        except Exception as e:  # pragma: no cover - مسار دفاعي
            db.session.rollback()
            print(f"⚠ تعذر ترحيل قيد الاستلام رقم {header.id}: {e}")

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
            if price <= 0:
                price = po_price
            variance_amount = price - po_price
            variance_percent = (variance_amount / po_price * 100) if po_price else 0

            line = ReceivingLine(
                header_id=header.id,
                item_id=item_id or po_item.item_id,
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
