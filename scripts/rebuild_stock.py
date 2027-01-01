import sys as _sys
import os as _os
# تمكين التشغيل من داخل مجلد scripts/ أو tools/ (الجذر هو أب المجلد الحالي)
_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))

from app import create_app, db
from modules.inventory.models.stock_movement_model import StockMovement

app = create_app()
app.app_context().push()


def rebuild_before_after(item_id=None, warehouse_id=None, from_date=None, to_date=None):
    """يعيد بناء on_hand_before/after لسجل الحركات، ثم رصيد المخزون ومتوسط تكلفته.

    المرحلة 4: الأثر على الرصيد يُشتق من نوع الحركة (StockMovement.signed_quantity)
    لا من إشارة الكمية المخزنة — فحركات OUT تُخزَّن موجبة فكان السكربت القديم
    يزيدها بدل أن ينقصها."""
    q = StockMovement.query.order_by(StockMovement.id.asc())

    if item_id is not None:
        q = q.filter(StockMovement.item_id == item_id)

    if warehouse_id is not None:
        q = q.filter(StockMovement.warehouse_id == warehouse_id)

    if from_date is not None:
        q = q.filter(StockMovement.created_at >= from_date)

    if to_date is not None:
        q = q.filter(StockMovement.created_at <= to_date)

    movements = q.all()
    print(f"Rebuilding {len(movements)} movements...")

    # cache لكل (صنف، مستودع) → الرصيد الحالي
    cache = {}

    for mv in movements:
        key = (mv.item_id, mv.warehouse_id)

        current_on_hand = cache.get(key, 0)

        # before = الرصيد قبل الحركة
        mv.on_hand_before = current_on_hand

        # after = الرصيد بعد الحركة (دخول + / خروج − / حجز 0)
        mv.on_hand_after = current_on_hand + mv.signed_quantity

        # تحديث الرصيد في الكاش
        cache[key] = mv.on_hand_after

    db.session.commit()

    # رصيد المخزون ومتوسط التكلفة من الدفتر (idempotent)
    from modules.inventory.services.inventory_engine.costing import rebuild_inventory_from_ledger

    tenants = {mv.tenant_id for mv in movements}
    for tenant_id in tenants:
        report = rebuild_inventory_from_ledger(
            tenant_id,
            item_id=item_id,
            warehouse_id=warehouse_id if warehouse_id is not None else None,
        )
        print(f"tenant {tenant_id}: rebuilt {report['rebuilt']} of {report['balances']} balances")
    db.session.commit()
    print("Done.")


if __name__ == "__main__":
    # إعادة بناء كل الحركات لكل الأصناف والمستودعات
    rebuild_before_after()
