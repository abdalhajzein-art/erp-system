from datetime import datetime
from extensions import db
from flask_login import current_user

from modules.sales_orders.models.sales_return_model import (
    SalesReturnHeader,
    SalesReturnLine,
)

from modules.sales_orders.models.sales_orders_model import (
    SalesOrder,
    SalesOrderItem,
)

from modules.inventory.services.core.operations_coordinator import OperationsCoordinator


class SalesReturnService:

# ============================================================
    #   إنشاء مستند مرتجع جديد
    # ============================================================
    @staticmethod
    def create_return(so_id: int, customer_id: int, warehouse_id: int, reason=None, notes=None):

        so = SalesOrder.query.get(so_id)
        if not so:
            raise ValueError("❌ أمر البيع غير موجود")

        header = SalesReturnHeader(
            tenant_id=so.tenant_id,
            so_id=so_id,
            customer_id=customer_id,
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
        header = SalesReturnHeader.query.get(return_id)
        if not header:
            raise ValueError("❌ مستند المرتجع غير موجود")

        if not header.is_draft:
            raise ValueError("❌ لا يمكن تعديل مستند غير مسودّة")

        # جلب سطور الـ SO
        so_items = SalesOrderItem.query.filter_by(sales_order_id=header.so_id).all()
        so_map = {item.item_id: item.id for item in so_items}

        for payload in lines_data:
            item_id = payload.get("item_id")
            qty = float(payload.get("returned_qty") or payload.get("quantity") or 0)
            price = float(payload.get("unit_price") or 0)

            if qty <= 0:
                continue

            so_item_id = so_map.get(item_id)
            if not so_item_id:
                raise ValueError(f"❌ لا يوجد سطر SO لهذا الصنف item_id={item_id}")

            line = SalesReturnLine(
                header_id=header.id,
                item_id=item_id,
                so_item_id=so_item_id,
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
        header = SalesReturnHeader.query.get(return_id)
        if not header:
            raise ValueError("❌ مستند المرتجع غير موجود")

        if not header.is_draft:
            raise ValueError("❌ لا يمكن تأكيد مستند غير مسودّة")

        # إذا في payload للسطور نضيفها الآن
        if lines_data:
            SalesReturnService._add_lines_internal(header, lines_data)

        if not header.lines:
            raise ValueError("❌ لا يمكن تأكيد مستند بدون سطور")

        # تحقق من المرتجع الزائد
        SalesReturnService._validate_over_return(header)

       # تنفيذ IN (رجوع بضاعة من العميل للمستودع) — بتكلفة سطر المرتجع
        for line in header.lines:
            OperationsCoordinator.apply_in(
                tenant_id=header.tenant_id,
                item_id=line.item_id,
                warehouse_id=header.warehouse_id,
                qty=line.returned_qty,
                ref_type="sales_return",
                ref_id=header.id,
                cost=line.unit_price,
            )

        header.status = "confirmed"
        header.confirmed_at = datetime.utcnow()
        header.confirmed_by_id = current_user.id

        db.session.commit()

        # 🔗 قيد محاسبي معزول للمرتجع (مدين: إيرادات المبيعات / دائن: العملاء)
        # بمستأجر المستند؛ فشله لا يتراجع عن حركة المخزون
        try:
            from modules.accounting.services.posting_service import post_sales_return_journal
            post_sales_return_journal(header.id)
        except Exception as e:  # pragma: no cover - مسار دفاعي
            db.session.rollback()
            print(f"⚠ تعذر ترحيل قيد مرتجع البيع رقم {header.id}: {e}")

        return header

    # ============================================================
    #   دوال داخلية — payload فيه so_item_id فقط
    # ============================================================
    @staticmethod
    def _add_lines_internal(header: SalesReturnHeader, lines_data: list[dict]):
        so_items = SalesOrderItem.query.filter_by(sales_order_id=header.so_id).all()
        so_map = {item.id: item for item in so_items}

        for payload in lines_data:
            so_item_id = payload.get("so_item_id")
            qty = float(payload.get("returned_qty") or 0)
            price = float(payload.get("unit_price") or 0)

            if qty <= 0:
                continue

            so_item = so_map.get(so_item_id)
            if not so_item:
                raise ValueError("❌ لا يوجد سطر SO مطابق")

            line = SalesReturnLine(
                header_id=header.id,
                so_item_id=so_item_id,
                item_id=so_item.item_id,
                returned_qty=qty,
                unit_price=price or float(so_item.unit_price or 0),
                created_at=datetime.utcnow(),
            )
            db.session.add(line)

        db.session.commit()

    # ============================================================
    #   تحقق من المرتجع الزائد (لا يمكن إرجاع أكثر مما شُحن)
    # ============================================================
    @staticmethod
    def _validate_over_return(header: SalesReturnHeader):
        """
        لا يمكن إرجاع أكثر مما تم شحنه.
        """
        so_items = SalesOrderItem.query.filter_by(sales_order_id=header.so_id).all()
        so_map = {item.id: item for item in so_items}

        # حساب الشحن السابق (من ShipmentLine)
        shipped_map = {}
        for ship_header in header.sales_order.shipments:
            if ship_header.status != "confirmed":
                continue
            for l in ship_header.lines:
                if l.sales_order_item_id:
                    shipped_map[l.sales_order_item_id] = shipped_map.get(l.sales_order_item_id, 0) + float(l.quantity)

        # حساب المرتجع السابق
        prev_return_map = {}
        for ret_header in header.sales_order.return_headers:
            if ret_header.status != "confirmed":
                continue
            for l in ret_header.lines:
                prev_return_map[l.so_item_id] = prev_return_map.get(l.so_item_id, 0) + float(l.returned_qty)

        # تحقق من كل سطر جديد
        for line in header.lines:
            so_item = so_map.get(line.so_item_id)
            if not so_item:
                raise ValueError("❌ لا يوجد سطر SO مطابق")

            shipped_total = float(shipped_map.get(so_item.id, 0))
            returned_total = float(prev_return_map.get(so_item.id, 0))
            new_return = float(line.returned_qty)

            if returned_total + new_return > shipped_total:
                raise ValueError(
                    f"❌ مرتجع زائد! المشحون: {shipped_total}, المرتجع سابقًا: {returned_total}, الجديد: {new_return}"
                )