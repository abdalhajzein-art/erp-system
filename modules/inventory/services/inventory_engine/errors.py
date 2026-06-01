# errors.py
# طبقة الأخطاء الموحدة لمحرك المخزون
# الهدف: توحيد جميع الأخطاء في مكان واحد لسهولة الصيانة والاستخدام

class InventoryErrors:

    # ---------------------------------------------------------
    # أخطاء عامة
    # ---------------------------------------------------------
    INVALID_QTY = "INVALID_QTY"
    EMPTY_ORDER = "EMPTY_ORDER"
    ITEM_NOT_FOUND = "ITEM_NOT_FOUND"
    WAREHOUSE_NOT_FOUND = "WAREHOUSE_NOT_FOUND"

    # ---------------------------------------------------------
    # مخزون
    # ---------------------------------------------------------
    INSUFFICIENT_STOCK = "INSUFFICIENT_STOCK"
    NEGATIVE_STOCK_NOT_ALLOWED = "NEGATIVE_STOCK_NOT_ALLOWED"

    # ---------------------------------------------------------
    # الحجز (Reservation)
    # ---------------------------------------------------------
    ALREADY_RESERVED = "ALREADY_RESERVED"
    ALREADY_UNRESERVED = "ALREADY_UNRESERVED"
    RESERVATION_FAILED = "RESERVATION_FAILED"
    RESERVATION_EXCEEDS_AVAILABLE = "RESERVATION_EXCEEDS_AVAILABLE"

    # ---------------------------------------------------------
    # الشحن والاستلام
    # ---------------------------------------------------------
    ALREADY_SHIPPED = "ALREADY_SHIPPED"
    ALREADY_RECEIVED = "ALREADY_RECEIVED"
    OVER_RECEIVING_NOT_ALLOWED = "OVER_RECEIVING_NOT_ALLOWED"

    # ---------------------------------------------------------
    # التحويل بين المستودعات
    # ---------------------------------------------------------
    TRANSFER_SAME_WAREHOUSE = "TRANSFER_SAME_WAREHOUSE"
    TRANSFER_NOT_ALLOWED = "TRANSFER_NOT_ALLOWED"

    # ---------------------------------------------------------
    # الجرد (Cycle Count)
    # ---------------------------------------------------------
    CYCLE_COUNT_NOT_ALLOWED = "CYCLE_COUNT_NOT_ALLOWED"

    # ---------------------------------------------------------
    # التصحيح (Correction)
    # ---------------------------------------------------------
    CORRECTION_REQUIRES_REASON = "CORRECTION_REQUIRES_REASON"

    # ---------------------------------------------------------
    # العكس (Reversal)
    # ---------------------------------------------------------
    REVERSAL_NOT_ALLOWED = "REVERSAL_NOT_ALLOWED"
    ALREADY_REVERSED = "ALREADY_REVERSED"
    COST_LAYER_NOT_FOUND = "COST_LAYER_NOT_FOUND"

    # ---------------------------------------------------------
    # حالة الصنف والمستودع
    # ---------------------------------------------------------
    ITEM_BLOCKED = "ITEM_BLOCKED"
    WAREHOUSE_FROZEN = "WAREHOUSE_FROZEN"

    # ---------------------------------------------------------
    # المستندات
    # ---------------------------------------------------------
    DOCUMENT_ALREADY_PROCESSED = "DOCUMENT_ALREADY_PROCESSED"