# validation.py
# طبقة التحقق الرسمية لمحرك المخزون

from modules.inventory.services.inventory_engine.errors import InventoryErrors


class ValidationEngine:

    # ---------------------------------------------------------
    # 1) التحقق من الكمية
    # ---------------------------------------------------------
    def validate_qty(self, qty):
        if qty == 0:
            raise ValueError(InventoryErrors.INVALID_QTY)

    # ---------------------------------------------------------
    # 2) سياسة منع المخزون السالب
    # ---------------------------------------------------------
    def validate_negative_stock_policy(self, inv_item, qty):
        """
        يمنع خروج كمية أكبر من المتوفر.
        ينطبق على:
        - OUT
        - SHIPMENT
        - TRANSFER OUT
        - ADJUSTMENT السالبة
        - CORRECTION السالبة
        """
        if qty < 0:
            required = abs(qty)
            if inv_item.on_hand < required:
                raise ValueError(InventoryErrors.INSUFFICIENT_STOCK)

    # ---------------------------------------------------------
    # 3) سياسة التحويل بين المستودعات
    # ---------------------------------------------------------
    def validate_transfer_policy(self, source_wh, target_wh):
        if source_wh.id == target_wh.id:
            raise ValueError(InventoryErrors.TRANSFER_SAME_WAREHOUSE)

        if source_wh.is_frozen:
            raise ValueError(InventoryErrors.WAREHOUSE_FROZEN)

        if target_wh.is_frozen:
            raise ValueError(InventoryErrors.WAREHOUSE_FROZEN)

    # ---------------------------------------------------------
    # 4) سياسة الجرد (Cycle Count)
    # ---------------------------------------------------------
    def validate_cycle_count_policy(self, current_qty, target_qty):
        if target_qty < 0:
            raise ValueError(InventoryErrors.CYCLE_COUNT_NOT_ALLOWED)

    # ---------------------------------------------------------
    # 5) سياسة التصحيح (Correction)
    # ---------------------------------------------------------
    def validate_correction_policy(self, current_qty, target_qty, reason):
        if reason is None or reason.strip() == "":
            raise ValueError(InventoryErrors.CORRECTION_REQUIRES_REASON)

        if target_qty < 0:
            raise ValueError(InventoryErrors.INVALID_QTY)

    # ---------------------------------------------------------
    # 6) سياسة العكس (Reversal)
    # ---------------------------------------------------------
    def validate_reversal_policy(self, movement):
        if movement.movement_type not in ["IN", "OUT", "TR_IN", "TR_OUT"]:
            raise ValueError(InventoryErrors.REVERSAL_NOT_ALLOWED)

        if movement.is_reversed:
            raise ValueError(InventoryErrors.ALREADY_REVERSED)

    # ---------------------------------------------------------
    # 7) حالة الصنف
    # ---------------------------------------------------------
    def validate_item_state(self, item):
        if item.is_blocked:
            raise ValueError(InventoryErrors.ITEM_BLOCKED)

    # ---------------------------------------------------------
    # 8) حالة المستودع
    # ---------------------------------------------------------
    def validate_warehouse_state(self, warehouse):
        if warehouse.is_frozen:
            raise ValueError(InventoryErrors.WAREHOUSE_FROZEN)

    # ---------------------------------------------------------
    # 9) التحقق من توفر الكمية (للطلبات)
    # ---------------------------------------------------------
    def check_availability(self, record, qty):
        if record.on_hand < qty:
            raise ValueError(InventoryErrors.INSUFFICIENT_STOCK)

    # ---------------------------------------------------------
    # 10) التحقق من وجود أصناف في الطلب
    # ---------------------------------------------------------
    def check_order_items(self, items):
        if not items or len(items) == 0:
            raise ValueError(InventoryErrors.EMPTY_ORDER)