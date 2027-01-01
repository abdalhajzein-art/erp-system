from datetime import datetime
from extensions import db
from flask_login import current_user

from modules.purchase_orders.models.purchase_return_model import (
    PurchaseReturnHeader,
    PurchaseReturnLine,
)

from modules.purchase_orders.models.purchase_order_model import (
    PurchaseOrder,
    PurchaseOrderItem,
)

from modules.inventory.services.core.operations_coordinator import OperationsCoordinator


class PurchaseReturnService:

    # ============================================================
    #   إنشاء مستند مرتجع جديد
    # ============================================================
    @staticmethod
    def create_return(po_id: int, supplier_id: int, warehouse_id: int, reason=None, notes=None):

        po = PurchaseOrder.query.get(po_id)
        if not po:
            raise ValueError("❌ أمر الشراء غير موجود")

        header = PurchaseReturnHeader(
            tenant_id=po.tenant_id,
            po_id=po_id,
            supplier_id=supplier_id,
            warehouse_id=warehouse_id,
            reason=reason,
            notes=notes,
            status="draft",
            created_at=datetime.utcnow(),
            created_by_id=current_user.id,
        )

        db.session.add(header)
        db.session.commit()
        return header

    # ============================================================
    #   إضافة سطور (payload فيه item_id)
    # ============================================================
    @staticmethod
    def add_lines(return_id: int, lines_data: list[dict]):
        header = PurchaseReturnHeader.query.get(return_id)
        if not header:
            raise ValueError("❌ مستند المرتجع غير موجود")

        if not header.is_draft:
            raise ValueError("❌ لا يمكن تعديل مستند غير مسودّة")

        po_items = PurchaseOrderItem.query.filter_by(purchase_order_id=header.po_id).all()
        po_map = {item.item_id: item.id for item in po_items}

        for payload in lines_data:
            item_id = payload.get("item_id")
            qty = float(payload.get("returned_qty") or payload.get("quantity") or 0)
            price = float(payload.get("unit_price") or 0)

            if qty <= 0:
                continue

            po_item_id = po_map.get(item_id)
            if not po_item_id:
                raise ValueError(f"❌ لا يوجد سطر PO لهذا الصنف item_id={item_id}")

            line = PurchaseReturnLine(
                tenant_id=header.tenant_id,
                header_id=header.id,
                item_id=item_id,
                po_item_id=po_item_id,
                returned_qty=qty,
                unit_price=price,
                created_at=datetime.utcnow(),
            )
            db.session.add(line)

        db.session.commit()
        return header

    # ============================================================
    #   تأكيد المرتجع
    # ============================================================
    @staticmethod
    def confirm_return(return_id: int, lines_data: list[dict] | None = None):
        header = PurchaseReturnHeader.query.get(return_id)
        if not header:
            raise ValueError("❌ مستند المرتجع غير موجود")

        if not header.is_draft:
            raise ValueError("❌ لا يمكن تأكيد مستند غير مسودّة")

        if lines_data:
            PurchaseReturnService._add_lines_internal(header, lines_data)

        if not header.lines:
            raise ValueError("❌ لا يمكن تأكيد مستند بدون سطور")

        PurchaseReturnService._validate_over_return(header)

        # تنفيذ OUT
        for line in header.lines:
            OperationsCoordinator.apply_out(
                item_id=line.item_id,
                warehouse_id=header.warehouse_id,
                qty=line.returned_qty,
                ref_type="purchase_return",
                ref_id=header.id,
                tenant_id=header.tenant_id,   # ← أهم سطر
            )

        header.status = "confirmed"
        header.confirmed_at = datetime.utcnow()
        header.confirmed_by_id = current_user.id

        db.session.commit()

        # 🔗 قيد محاسبي معزول للمرتجع (مدين: الموردون / دائن: المخزون) بقيمة
        # البضاعة المرتجعة بالتكلفة (من حركة الصرف المرتبطة)؛ فشله لا يتراجع عن الحركة
        try:
            from modules.accounting.services.posting_service import post_purchase_return_journal
            post_purchase_return_journal(header.id)
        except Exception as e:  # pragma: no cover - مسار دفاعي
            db.session.rollback()
            print(f"⚠ تعذر ترحيل قيد مرتجع الشراء رقم {header.id}: {e}")

        return header

    # ============================================================
    #   دوال داخلية — payload فيه po_item_id فقط
    # ============================================================
    @staticmethod
    def _add_lines_internal(header, lines_data):
        po_items = PurchaseOrderItem.query.filter_by(purchase_order_id=header.po_id).all()
        po_map = {item.id: item for item in po_items}

        for payload in lines_data:
            po_item_id = payload.get("po_item_id")
            qty = float(payload.get("returned_qty") or 0)
            price = float(payload.get("unit_price") or 0)

            if qty <= 0:
                continue

            po_item = po_map.get(po_item_id)
            if not po_item:
                raise ValueError("❌ لا يوجد سطر PO مطابق")

            line = PurchaseReturnLine(
                tenant_id=header.tenant_id,
                header_id=header.id,
                po_item_id=po_item_id,
                item_id=po_item.item_id,
                returned_qty=qty,
                unit_price=price or float(po_item.unit_price or 0),
                created_at=datetime.utcnow(),
            )
            db.session.add(line)

        db.session.commit()

    # ============================================================
    #   تحقق من المرتجع الزائد
    # ============================================================
    @staticmethod
    def _validate_over_return(header):

        po_items = PurchaseOrderItem.query.filter_by(purchase_order_id=header.po_id).all()
        po_map = {item.id: item for item in po_items}

        prev_received_map = {}
        for recv_header in header.purchase_order.receiving_headers:
            if recv_header.status != "confirmed":
                continue
            for l in recv_header.lines:
                prev_received_map[l.po_item_id] = prev_received_map.get(l.po_item_id, 0) + l.received_qty

        prev_return_map = {}
        for ret_header in header.purchase_order.return_headers:
            if ret_header.status != "confirmed":
                continue
            for l in ret_header.lines:
                prev_return_map[l.po_item_id] = prev_return_map.get(l.po_item_id, 0) + l.returned_qty

        for line in header.lines:
            po_item = po_map.get(line.po_item_id)
            if not po_item:
                raise ValueError("❌ لا يوجد سطر PO مطابق")

            received_total = float(prev_received_map.get(po_item.id, 0))
            returned_total = float(prev_return_map.get(po_item.id, 0))
            new_return = float(line.returned_qty)

            if returned_total + new_return > received_total:
                raise ValueError(
                    f"❌ مرتجع زائد! المستلم: {received_total}, المرتجع سابقًا: {returned_total}, الجديد: {new_return}"
                )