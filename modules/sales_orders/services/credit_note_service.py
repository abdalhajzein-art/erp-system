from datetime import datetime
from extensions import db
from flask_login import current_user

from modules.sales_orders.models.credit_note_model import (
    CreditNoteHeader,
    CreditNoteLine,
)

from modules.sales_orders.models.sales_orders_model import SalesOrderItem
from modules.sales_orders.models.sales_return_model import SalesReturnHeader, SalesReturnLine


class CreditNoteService:

    # ============================================================
    #   إنشاء مستند Credit Note جديد
    # ============================================================
    @staticmethod
    def create_credit_note(tenant_id: int, so_id: int, customer_id: int,
                           return_id: int | None = None,
                           reason=None, notes=None):

        header = CreditNoteHeader(
            tenant_id=tenant_id,
            so_id=so_id,
            customer_id=customer_id,
            return_id=return_id,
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
    #   إضافة سطور
    # ============================================================
    @staticmethod
    def add_lines(header_id: int, lines_data: list[dict]):
        header = CreditNoteHeader.query.get(header_id)
        if not header:
            raise ValueError("❌ مستند Credit Note غير موجود")

        if not header.is_draft:
            raise ValueError("❌ لا يمكن تعديل مستند غير مسودّة")

        for payload in lines_data:
            so_item_id = payload.get("so_item_id")
            qty = float(payload.get("qty") or 0)
            unit_price = float(payload.get("unit_price") or 0)
            return_line_id = payload.get("return_line_id")

            if qty <= 0:
                continue

            so_item = SalesOrderItem.query.get(so_item_id)
            if not so_item:
                raise ValueError("❌ لا يوجد سطر SO مطابق")

            line = CreditNoteLine(
                header_id=header.id,
                so_item_id=so_item_id,
                return_line_id=return_line_id,
                item_id=so_item.item_id,
                qty=qty,
                unit_price=unit_price,
                total=qty * unit_price,
                created_at=datetime.utcnow(),
            )

            db.session.add(line)

        db.session.commit()
        CreditNoteService._recalculate_total(header.id)
        return header

    # ============================================================
    #   تأكيد المستند
    # ============================================================
    @staticmethod
    def confirm_credit_note(header_id: int):
        header = CreditNoteHeader.query.get(header_id)
        if not header:
            raise ValueError("❌ مستند Credit Note غير موجود")

        if not header.is_draft:
            raise ValueError("❌ لا يمكن تأكيد مستند غير مسودّة")

        if not header.lines:
            raise ValueError("❌ لا يمكن تأكيد مستند بدون سطور")

        header.status = "confirmed"
        header.confirmed_at = datetime.utcnow()
        header.confirmed_by_id = current_user.id

        db.session.commit()
        return header

    # ============================================================
    #   إعادة حساب الإجمالي
    # ============================================================
    @staticmethod
    def _recalculate_total(header_id: int):
        header = CreditNoteHeader.query.get(header_id)
        if not header:
            return

        header.total_amount = sum((l.total or 0) for l in header.lines)
        db.session.commit()