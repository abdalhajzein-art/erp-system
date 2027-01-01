# -*- coding: utf-8 -*-
"""
modules/inventory/services/inventory_engine/costing.py — المصدر الواحد لتكلفة
المخزون وتقييمه (المرحلة 4 — صرامة القلب المحاسبي والمخزني).

قبل هذا الموديول كانت كل شاشة تقيّم المخزون بطريقتها: تقرير المخزون ولوحة
التحكم بسعر البيع (base_price)، و«النظرة العامة» وABC وتحليل التقادم بسعر
الشراء الثابت (cost_price)، ولا حركة مخزنية تسجّل تكلفتها. الآن:

  • التقييم بالمتوسط المتحرك للتكلفة (avg_unit_cost على رصيد المخزون) لا بسعر
    البيع — قيمة الرصيد = الكمية × متوسط التكلفة (InventoryItem.stock_value).
  • كل حركة مخزنية تحمل unit_cost وtotal_cost (دخول بتكلفة المستند، خروج
    بالمتوسط المتحرك لحظة الحركة، عكس بالتكلفة الأصلية للحركة المعكوسة).
  • LedgerAuditor يعيد حساب الرصيد والقيمة من دفتر الحركات ويكشف أي تباين
    مع «دفتر الأستاذ» (InventoryItem) وكل انقطاع في سلسلة before/after.

قواعد الاستخدام: لا تُحسب تكلفة أو قيمة مخزون خارج هذا الموديول. من يريد
قيمة المخزون يستدعي CostingEngine، ومن يريد التحقق منها يستدعي LedgerAuditor.
"""
from collections import defaultdict
from datetime import datetime

from sqlalchemy import case, func

from extensions import db
from modules.inventory.models.inventory_model import InventoryItem
from modules.inventory.models.stock_movement_model import StockMovement
from modules.items.models.items_model import Item

# سماحية المقارنة المالية (قرشان) وسماحية الكمية (لتفادي ضجيج الفاصلة العائمة)
VALUE_EPSILON = 0.005
QTY_EPSILON = 1e-4


def _num(value) -> float:
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


# ============================================================
#   CostingEngine — معادلات التكلفة
# ============================================================

class CostingEngine:

    # ---------------------------------------------------------
    # 1) المتوسط المتحرك عند دخول كمية
    # ---------------------------------------------------------
    @staticmethod
    def moving_average(qty_before: float, value_before: float, qty_in: float, unit_cost: float):
        """يعيد (الكمية الجديدة، القيمة الجديدة، متوسط تكلفة الوحدة الجديد).

        المتوسط المتحرك: (قيمة الرصيد + تكلفة الكمية الداخلة) ÷ (الكمية + الداخلة).
        رصيد صفري أو سالب ← المتوسط الجديد هو تكلفة الدخول نفسها.
        """
        qty_before = _num(qty_before)
        value_before = _num(value_before)
        qty_in = _num(qty_in)
        unit_cost = _num(unit_cost)
        if qty_in <= 0:
            raise ValueError("كمية الدخول يجب أن تكون أكبر من الصفر")
        if unit_cost < 0:
            raise ValueError("تكلفة الوحدة لا يمكن أن تكون سالبة")

        new_qty = qty_before + qty_in
        new_value = value_before + qty_in * unit_cost
        if new_qty <= QTY_EPSILON:
            return new_qty, max(new_value, 0.0), unit_cost
        if new_value < 0:
            # لا معنى لرصيد بقيمة سالبة: يُثبَّت المتوسط على صفر ويُترك التباين
            # ليكتشفه المدقّق بدل اختراع قيمة.
            return new_qty, 0.0, 0.0
        return new_qty, new_value, new_value / new_qty

    # ---------------------------------------------------------
    # 2) تكلفة الخروج بالمتوسط المتحرك
    # ---------------------------------------------------------
    @staticmethod
    def issue_cost(qty: float, avg_unit_cost: float) -> float:
        """تكلفة كمية تصرف من الرصيد = الكمية × متوسط التكلفة لحظة الحركة."""
        return round(_num(qty) * _num(avg_unit_cost), 2)

    # ---------------------------------------------------------
    # 3) تكلفة الوحدة لحركة دخول
    # ---------------------------------------------------------
    @staticmethod
    def receipt_unit_cost(explicit_cost, item_avg_cost=None, item_cost_price=None) -> float:
        """تكلفة دخول الوحدة بترتيب الأولوية:
        التكلفة الصريحة في المستند ← متوسط تكلفة الصنف القائم ← سعر الشراء
        المسجّل للصنف ← صفر. لا يُستخدم سعر البيع أبدًا."""
        explicit = _num(explicit_cost)
        if explicit > 0:
            return explicit
        if explicit < 0:
            raise ValueError("تكلفة الوحدة لا يمكن أن تكون سالبة")
        for candidate in (item_avg_cost, item_cost_price):
            if _num(candidate) > 0:
                return _num(candidate)
        return 0.0

    # ---------------------------------------------------------
    # 4) تكلفة الوحدة للتقييم (للاستعلامات المجتمعة)
    # ---------------------------------------------------------
    @staticmethod
    def valuation_unit_cost(avg_unit_cost, item_cost_price) -> float:
        """متوسط التكلفة إن وُجد، وإلا سعر الشراء (صنف لم يُستلم بعد عبر المستندات)."""
        avg = _num(avg_unit_cost)
        return avg if avg > 0 else _num(item_cost_price)

    @staticmethod
    def valuation_expression():
        """تعبير SQL لتكلفة تقييم الوحدة: متوسط التكلفة إن > 0 وإلا سعر الشراء."""
        avg = func.coalesce(InventoryItem.avg_unit_cost, 0)
        cost = func.coalesce(Item.cost_price, 0)
        return case((avg > 0, avg), else_=cost)

    @classmethod
    def inventory_value(cls, tenant_id: int, warehouse_id=None, item_id=None) -> float:
        """قيمة المخزون بالتكلفة لشركة (اختياريًا مستودع/صنف)."""
        query = (
            db.session.query(func.sum(InventoryItem.on_hand * cls.valuation_expression()))
            .join(Item, Item.id == InventoryItem.item_id)
            .filter(InventoryItem.tenant_id == tenant_id, Item.tenant_id == tenant_id)
        )
        if warehouse_id:
            query = query.filter(InventoryItem.warehouse_id == warehouse_id)
        if item_id:
            query = query.filter(InventoryItem.item_id == item_id)
        return round(_num(query.scalar()), 2)

    @classmethod
    def valuation_rows(cls, tenant_id: int, warehouse_id=None):
        """صفوف (item_id, warehouse_id, on_hand, unit_cost, value) للتقييم والتصنيفات."""
        unit_cost = cls.valuation_expression().label("unit_cost")
        query = (
            db.session.query(InventoryItem.item_id, InventoryItem.warehouse_id, InventoryItem.on_hand, unit_cost)
            .join(Item, Item.id == InventoryItem.item_id)
            .filter(InventoryItem.tenant_id == tenant_id, Item.tenant_id == tenant_id)
        )
        if warehouse_id:
            query = query.filter(InventoryItem.warehouse_id == warehouse_id)
        rows = []
        for item_id, warehouse_id_, on_hand, cost in query.all():
            rows.append({
                "item_id": item_id,
                "warehouse_id": warehouse_id_,
                "on_hand": _num(on_hand),
                "unit_cost": _num(cost),
                "value": round(_num(on_hand) * _num(cost), 2),
            })
        return rows

    # ---------------------------------------------------------
    # 5) إعادة تشغيل التكلفة من الدفتر
    # ---------------------------------------------------------
    @staticmethod
    def replay(movements, opening_qty=0.0, opening_value=0.0):
        """يعيد تشغيل سلسلة حركات (بترتيب id) ويعيد (الكمية، القيمة، المتوسط، أخطاء).

        نفس قواعد المنسّق: الدخول بتكلفة الحركة، الخروج بالمتوسط الحالي.
        حركة خروج بتكلفة مرصّدة لا تطابق المتوسط يُسجَّل تباينها في errors.
        """
        qty = _num(opening_qty)
        value = _num(opening_value)
        avg = (value / qty) if qty > QTY_EPSILON and value > 0 else 0.0
        errors = []
        for mv in sorted(movements, key=lambda m: m.id):
            movement_qty = abs(_num(mv.quantity))
            if mv.movement_type in StockMovement.INBOUND_TYPES:
                qty, value, avg = CostingEngine.moving_average(qty, value, movement_qty, _num(mv.unit_cost))
            elif mv.movement_type in StockMovement.OUTBOUND_TYPES:
                expected = CostingEngine.issue_cost(movement_qty, avg)
                recorded = _num(mv.total_cost)
                if recorded > 0 and abs(expected - recorded) > VALUE_EPSILON:
                    errors.append({
                        "movement_id": mv.id,
                        "recorded_cost": recorded,
                        "replayed_cost": expected,
                    })
                value -= expected
                qty -= movement_qty
                if qty <= QTY_EPSILON:
                    qty = max(qty, 0.0)
                    value = 0.0
        return qty, value, avg, errors


# ============================================================
#   LedgerAuditor — مدقّق الدفتر
# ============================================================

class LedgerAuditor:
    """يقارن رصيد المخزون (الدفتر: InventoryItem) بسجل الحركات (الأستاذ: StockMovement).

    لكل (صنف، مستودع):
      ledger_qty    = Σ آثار الحركات على الرصيد (دخول + / خروج −)
      ledger_cost   = Σ تكلفة الحركات
      book_qty      = InventoryItem.on_hand
      book_value    = on_hand × avg_unit_cost
      chain_broken  = عدد المواضع التي لا يتطابق فيها on_hand_before لحركة مع
                      on_hand_after للحركة السابقة (أو حركة افتتاحية لا تبدأ من صفر)
    الحالة MATCH أو MISMATCH.
    """

    def __init__(self, tenant_id):
        if not tenant_id:
            raise ValueError("مدقّق الدفتر يحتاج شركة محددة")
        self.tenant_id = int(tenant_id)

    # ---------------------------------------------------------
    # تجميع الحركات
    # ---------------------------------------------------------
    def _movement_query(self, warehouse_id=None, item_id=None):
        query = db.session.query(StockMovement).filter(StockMovement.tenant_id == self.tenant_id)
        if warehouse_id:
            query = query.filter(StockMovement.warehouse_id == warehouse_id)
        if item_id:
            query = query.filter(StockMovement.item_id == item_id)
        return query

    @staticmethod
    def _signed_expressions():
        """(أثر الكمية، أثر التكلفة): الدخول موجب والخروج سالب، والحجز صفر."""
        inbound = StockMovement.movement_type.in_(StockMovement.INBOUND_TYPES)
        outbound = StockMovement.movement_type.in_(StockMovement.OUTBOUND_TYPES)
        cost = func.coalesce(StockMovement.total_cost, 0)
        return (
            case((inbound, func.abs(StockMovement.quantity)), (outbound, -func.abs(StockMovement.quantity)), else_=0.0),
            case((inbound, cost), (outbound, -cost), else_=0.0),
        )

    def audit(self, warehouse_id=None, item_id=None, check_chain=True) -> dict:
        signed_qty, signed_cost = self._signed_expressions()
        aggregated = (
            self._movement_query(warehouse_id, item_id)
            .with_entities(
                StockMovement.item_id.label("item_id"),
                StockMovement.warehouse_id.label("warehouse_id"),
                func.sum(signed_qty).label("ledger_qty"),
                func.sum(signed_cost).label("ledger_cost"),
                func.max(StockMovement.created_at).label("last_movement_at"),
            )
            .group_by(StockMovement.item_id, StockMovement.warehouse_id)
            .all()
        )

        ledger = {
            (row.item_id, row.warehouse_id): {
                "ledger_qty": _num(row.ledger_qty),
                "ledger_cost": round(_num(row.ledger_cost), 2),
                "last_movement_at": row.last_movement_at,
            }
            for row in aggregated
        }

        book_query = InventoryItem.query.filter(InventoryItem.tenant_id == self.tenant_id)
        if warehouse_id:
            book_query = book_query.filter(InventoryItem.warehouse_id == warehouse_id)
        if item_id:
            book_query = book_query.filter(InventoryItem.item_id == item_id)
        book = {(row.item_id, row.warehouse_id): row for row in book_query.all()}

        keys = set(ledger) | set(book)
        chain_issues = self._chain_issues(warehouse_id, item_id) if (check_chain and keys) else {}
        items_meta = self._items_meta({k[0] for k in keys})
        warehouses_meta = self._warehouses_meta({k[1] for k in keys})

        results = []
        for key in keys:
            entry = ledger.get(key, {"ledger_qty": 0.0, "ledger_cost": 0.0, "last_movement_at": None})
            record = book.get(key)
            book_qty = _num(record.on_hand) if record else 0.0
            book_value = round(book_qty * (_num(record.avg_unit_cost) if record else 0.0), 2)
            qty_diff = round(book_qty - entry["ledger_qty"], 6)
            value_diff = round(book_value - entry["ledger_cost"], 2)
            broken = int(chain_issues.get(key, 0))
            mismatch = abs(qty_diff) > QTY_EPSILON or abs(value_diff) > VALUE_EPSILON or broken > 0
            results.append({
                "item_id": key[0],
                "item_name": items_meta.get(key[0], {}).get("name", "—"),
                "item_code": items_meta.get(key[0], {}).get("code", ""),
                "warehouse_id": key[1],
                "warehouse_name": warehouses_meta.get(key[1], "—"),
                "book_qty": book_qty,
                "ledger_qty": round(entry["ledger_qty"], 6),
                "book_value": book_value,
                "ledger_cost": entry["ledger_cost"],
                "qty_difference": qty_diff,
                "value_difference": value_diff,
                "chain_broken": broken,
                "last_movement_at": entry["last_movement_at"],
                "status": "MISMATCH" if mismatch else "MATCH",
            })
        results.sort(key=lambda r: (r["status"] != "MISMATCH", r["item_id"], r["warehouse_id"]))

        mismatches = [r for r in results if r["status"] == "MISMATCH"]
        return {
            "tenant_id": self.tenant_id,
            "items": results,
            "total": len(results),
            "mismatch_count": len(mismatches),
            "mismatches": mismatches,
            "status": "MISMATCH" if mismatches else "MATCH",
            "checked_at": datetime.utcnow(),
        }

    # ---------------------------------------------------------
    # سلسلة before/after
    # ---------------------------------------------------------
    def _chain_issues(self, warehouse_id=None, item_id=None) -> dict:
        """عدد انقطاعات السلسلة لكل (صنف، مستودع) عبر LAG على on_hand_after.

        الحركات القديمة (قبل المرحلة 4) بلا before/after تُستثنى من الفحص.
        """
        on_hand_after = func.lag(StockMovement.on_hand_after).over(
            partition_by=(StockMovement.item_id, StockMovement.warehouse_id),
            order_by=StockMovement.id,
        ).label("prev_after")
        try:
            rows = (
                self._movement_query(warehouse_id, item_id)
                .filter(StockMovement.on_hand_before.isnot(None), StockMovement.on_hand_after.isnot(None))
                .with_entities(
                    StockMovement.item_id, StockMovement.warehouse_id,
                    StockMovement.on_hand_before, on_hand_after,
                )
                .all()
            )
        except Exception:
            # محرك لا يدعم دوال النافذة: فحص السلسلة اختياري ولا يوقف التدقيق
            db.session.rollback()
            return {}
        issues = defaultdict(int)
        for item_id_, warehouse_id_, before, prev_after in rows:
            if prev_after is None:
                if abs(_num(before)) > QTY_EPSILON:
                    issues[(item_id_, warehouse_id_)] += 1
            elif abs(_num(prev_after) - _num(before)) > QTY_EPSILON:
                issues[(item_id_, warehouse_id_)] += 1
        return issues

    # ---------------------------------------------------------
    # بيانات الأسماء
    # ---------------------------------------------------------
    def _items_meta(self, item_ids):
        if not item_ids:
            return {}
        rows = Item.query.filter(Item.tenant_id == self.tenant_id, Item.id.in_(item_ids)).all()
        return {row.id: {"name": row.name, "code": row.code} for row in rows}

    def _warehouses_meta(self, warehouse_ids):
        from modules.warehouses.models.warehouses_model import Warehouse

        if not warehouse_ids:
            return {}
        rows = Warehouse.query.filter(Warehouse.tenant_id == self.tenant_id, Warehouse.id.in_(warehouse_ids)).all()
        return {row.id: row.name for row in rows}


# ============================================================
#   Repair — إعادة بناء رصيد وتكلفة من الدفتر
# ============================================================

def rebuild_inventory_from_ledger(tenant_id: int, item_id=None, warehouse_id=None) -> dict:
    """يعيد بناء on_hand وavg_unit_cost لكل رصيد من سجل الحركات (إصلاح تباين).

    idempotent: الرصيد المطابق لا يتغيّر. يعيد تقريرًا بالأعداد فقط.
    """
    query = StockMovement.query.filter(StockMovement.tenant_id == tenant_id)
    if item_id:
        query = query.filter(StockMovement.item_id == item_id)
    if warehouse_id:
        query = query.filter(StockMovement.warehouse_id == warehouse_id)

    grouped = defaultdict(list)
    for mv in query.order_by(StockMovement.id.asc()).all():
        grouped[(mv.item_id, mv.warehouse_id)].append(mv)

    repaired = 0
    for (item_id_, warehouse_id_), movements in grouped.items():
        record = InventoryItem.query.filter_by(
            item_id=item_id_, warehouse_id=warehouse_id_, tenant_id=tenant_id
        ).first()
        if record is None:
            record = InventoryItem(
                item_id=item_id_, warehouse_id=warehouse_id_, tenant_id=tenant_id,
                on_hand=0, reserved=0, incoming=0, avg_unit_cost=0,
            )
            db.session.add(record)

        qty, value, avg, errors = CostingEngine.replay(movements)
        if (abs(_num(record.on_hand) - qty) > QTY_EPSILON
                or abs(_num(record.avg_unit_cost) - avg) > VALUE_EPSILON
                or errors):
            record.on_hand = qty
            record.avg_unit_cost = avg
            record.updated_at = datetime.utcnow()
            repaired += 1
    return {"rebuilt": repaired, "balances": len(grouped)}
