# -*- coding: utf-8 -*-
"""
modules/alerts/services/smart_alerts.py — التنبيهات الذكية (المرحلة 4).

لوحة تنبيهات واحدة يشترك فيها dashboard ومركز المخزون، تصف أربع مخاطر تشغيلية
بلغة قطاع الشركة (تسميات SectorContext: nav.items / nav.inventory_hub ...):

  stockout_risk    خطر نفاد: المتاح ≤ مخزون الأمان، أو تغطية أقل من زمن التوريد،
                   أو رصيد دون الحد الأدنى المسجّل (لمن لا تاريخ استهلاك له)
  slow_turnover    بطء الدوران: بضاعة موجودة بلا صرف منذ 90 يومًا (راكدة بعد 180)
  expiry           انتهاء الصلاحية: منتهي، أو ينتهي خلال EXPIRING_SOON_DAYS —
                   من تاريخ انتهاء الصنف الصريح أو من عمره الافتراضي منذ آخر دخول
  ledger_mismatch  اختلاف الدفتر: رصيد المخزون لا يطابق سجل الحركات (كمية أو قيمة
                   أو انقطاع في سلسلة before/after) — من LedgerAuditor

كل الأرقام من المصادر الواحدة: planning.py (المعادلات) وcosting.py (التكلفة
والمدقّق). الدالة نقية من جهة الطلب: تُعطى tenant_id وتُرجع قائمة منسّقة.
"""
from datetime import date, datetime, timedelta

from sqlalchemy import func

from extensions import db
from core.dna.context import SectorContext, get_sector_context
from modules.inventory.models.inventory_model import InventoryItem
from modules.inventory.models.stock_movement_model import StockMovement
from modules.inventory.services.inventory_engine.costing import LedgerAuditor
from modules.inventory.services.inventory_engine.planning import (
    DEFAULT_LEAD_TIME_DAYS,
    DEFAULT_USAGE_WINDOW_DAYS,
    PlanningEngine,
    STATUS_BELOW_REORDER,
    STATUS_STOCKOUT_RISK,
)
from modules.items.models.items_model import Item

KIND_STOCKOUT = "stockout_risk"
KIND_SLOW = "slow_turnover"
KIND_EXPIRY = "expiry"
KIND_LEDGER = "ledger_mismatch"

SEVERITY_CRITICAL = "critical"
SEVERITY_WARNING = "warning"
SEVERITY_INFO = "info"

EXPIRING_SOON_DAYS = 30
SLOW_MOVEMENT_DAYS = 90
DEAD_MOVEMENT_DAYS = 180

KIND_LABELS = {
    KIND_STOCKOUT: "خطر النفاد",
    KIND_SLOW: "بطء الدوران",
    KIND_EXPIRY: "انتهاء الصلاحية",
    KIND_LEDGER: "اختلاف الدفتر",
}

_SEVERITY_RANK = {SEVERITY_CRITICAL: 0, SEVERITY_WARNING: 1, SEVERITY_INFO: 2}
_KIND_RANK = {KIND_LEDGER: 0, KIND_STOCKOUT: 1, KIND_EXPIRY: 2, KIND_SLOW: 3}


def _terms(sector_ctx: SectorContext) -> dict:
    """تسميات القطاع المستخدمة في الصياغة، مع تراجع عربي عام."""
    return {
        "items": sector_ctx.term("nav.items", "الأصناف"),
        "stock": sector_ctx.term("nav.inventory_hub", "المخزون"),
        "suppliers": sector_ctx.term("nav.suppliers", "الموردين"),
        "orders": sector_ctx.term("nav.purchase_orders", "أوامر الشراء"),
        "sector_name": sector_ctx.name_ar,
    }


def _qty(value) -> str:
    value = float(value or 0)
    return f"{value:,.0f}" if float(value).is_integer() else f"{value:,.2f}"


def _money(value) -> str:
    return f"{float(value or 0):,.2f}"


def _alert(kind, severity, title, message, *, item=None, item_id=None, item_name=None,
           warehouse_id=None, warehouse_name=None, href="/inventory-hub/", **metrics):
    return {
        "kind": kind,
        "kind_label": KIND_LABELS[kind],
        "severity": severity,
        "title": title,
        "message": message,
        "item_id": item.id if item is not None else item_id,
        "item_name": item.name if item is not None else item_name,
        "item_code": item.code if item is not None else None,
        "warehouse_id": warehouse_id,
        "warehouse_name": warehouse_name,
        "href": href,
        "metrics": metrics,
    }


# ============================================================
#   المصادر الأربعة
# ============================================================

def _balance_records(tenant_id, on_hand_only=False):
    """أرصدة الشركة مع الصنف والمستودع محمّلين مسبقًا (المرحلة 6): استعلام واحد
    بدل استعلام لكل صف لكل من inv.item و inv.warehouse.name."""
    from sqlalchemy.orm import joinedload

    query = (
        InventoryItem.query
        .options(joinedload(InventoryItem.item), joinedload(InventoryItem.warehouse))
        .filter(InventoryItem.tenant_id == tenant_id)
    )
    if on_hand_only:
        query = query.filter(InventoryItem.on_hand > 0)
    return query.all()


def _stockout_alerts(tenant_id, terms, limit, today, records=None):
    alerts = []
    if records is None:
        records = _balance_records(tenant_id)
    # المرحلة 6: خطط كل الأرصدة في استعلام واحد بدل استعلامين لكل رصيد (N+1)
    plans = PlanningEngine.plan_many(
        records,
        days=DEFAULT_USAGE_WINDOW_DAYS, lead_time_days=DEFAULT_LEAD_TIME_DAYS,
        tenant_id=tenant_id, end=today,
    )
    for inv in records:
        plan = plans[(inv.item_id, inv.warehouse_id)]
        item = inv.item
        warehouse_name = inv.warehouse.name if inv.warehouse else "—"
        available = plan["available"]

        if plan["daily_usage"] <= 0:
            # لا تاريخ استهلاك: الحد الأدنى المسجّل هو المرجع
            min_qty = float(inv.min_quantity or 0)
            if min_qty > 0 and float(inv.on_hand or 0) < min_qty:
                alerts.append(_alert(
                    KIND_STOCKOUT, SEVERITY_WARNING,
                    f"خطر نفاد {terms['items']}",
                    f"«{item.name if item else inv.item_id}» في {warehouse_name}: الرصيد {_qty(inv.on_hand)} "
                    f"دون الحد الأدنى المسجّل {_qty(min_qty)}.",
                    item=item, warehouse_id=inv.warehouse_id, warehouse_name=warehouse_name,
                    on_hand=plan["on_hand"], available=available, min_quantity=min_qty,
                ))
            continue

        if plan["status"] == STATUS_STOCKOUT_RISK:
            days = plan["days_of_supply"]
            cover = f"يكفي {days} يومًا" if days is not None else "لا يكفي يومًا"
            alerts.append(_alert(
                KIND_STOCKOUT, SEVERITY_CRITICAL,
                f"خطر نفاد {terms['items']}",
                f"«{item.name if item else inv.item_id}» في {warehouse_name}: المتاح {_qty(available)} "
                f"{cover} وزمن التوريد {plan['lead_time_days']} يومًا — نقطة إعادة الطلب "
                f"{_qty(plan['reorder_point'])}، يُقترح شراء {_qty(plan['purchase_qty'])}.",
                item=item, warehouse_id=inv.warehouse_id, warehouse_name=warehouse_name,
                available=available, days_of_supply=days, reorder_point=plan["reorder_point"],
                purchase_qty=plan["purchase_qty"], daily_usage=plan["daily_usage"],
            ))
        elif plan["status"] == STATUS_BELOW_REORDER:
            alerts.append(_alert(
                KIND_STOCKOUT, SEVERITY_WARNING,
                f"دون نقطة إعادة الطلب — {terms['items']}",
                f"«{item.name if item else inv.item_id}» في {warehouse_name}: المتاح {_qty(available)} "
                f"أقل من نقطة إعادة الطلب {_qty(plan['reorder_point'])} (مخزون الأمان "
                f"{_qty(plan['safety_stock'])})، يُقترح شراء {_qty(plan['purchase_qty'])}.",
                item=item, warehouse_id=inv.warehouse_id, warehouse_name=warehouse_name,
                available=available, reorder_point=plan["reorder_point"],
                purchase_qty=plan["purchase_qty"], daily_usage=plan["daily_usage"],
            ))
    return alerts


def _last_movement_dates(tenant_id, outbound_only=False):
    """آخر حركة صرف لكل (صنف، مستودع) — أو آخر حركة من أي نوع."""
    query = (
        db.session.query(
            StockMovement.item_id, StockMovement.warehouse_id,
            func.max(StockMovement.created_at).label("last_at"),
        )
        .filter(StockMovement.tenant_id == tenant_id)
    )
    if outbound_only:
        query = query.filter(StockMovement.movement_type.in_(("OUT", "COM")))
    return {(r.item_id, r.warehouse_id): r.last_at for r in query.group_by(
        StockMovement.item_id, StockMovement.warehouse_id).all()}


def _slow_alerts(tenant_id, terms, today, records=None):
    alerts = []
    last_out = _last_movement_dates(tenant_id, outbound_only=True)
    last_any = _last_movement_dates(tenant_id, outbound_only=False)
    if records is None:
        records = _balance_records(tenant_id, on_hand_only=True)
    for inv in records:
        key = (inv.item_id, inv.warehouse_id)
        last = last_out.get(key) or last_any.get(key)
        if last is None:
            days_idle = None
        else:
            days_idle = (today - last.date()).days
        if days_idle is not None and days_idle < SLOW_MOVEMENT_DAYS:
            continue
        item = inv.item
        warehouse_name = inv.warehouse.name if inv.warehouse else "—"
        value = round(float(inv.on_hand or 0) * float(inv.avg_unit_cost or 0), 2)
        dead = days_idle is None or days_idle >= DEAD_MOVEMENT_DAYS
        idle_text = "بلا أي حركة" if days_idle is None else f"{days_idle} يومًا بلا صرف"
        alerts.append(_alert(
            KIND_SLOW, SEVERITY_CRITICAL if dead else SEVERITY_WARNING,
            f"{'مخزون راكد' if dead else 'بطء دوران'} {terms['items']}",
            f"«{item.name if item else inv.item_id}» في {warehouse_name}: {idle_text}، "
            f"الكمية {_qty(inv.on_hand)} بقيمة {_money(value)}.",
            item=item, warehouse_id=inv.warehouse_id, warehouse_name=warehouse_name,
            on_hand=inv.on_hand, value=value, days_idle=days_idle,
        ))
    return alerts


def _last_inbound_dates(tenant_id):
    query = (
        db.session.query(
            StockMovement.item_id, StockMovement.warehouse_id,
            func.max(StockMovement.created_at).label("last_in"),
        )
        .filter(
            StockMovement.tenant_id == tenant_id,
            StockMovement.movement_type.in_(StockMovement.INBOUND_TYPES),
        )
    )
    return {(r.item_id, r.warehouse_id): r.last_in for r in query.group_by(
        StockMovement.item_id, StockMovement.warehouse_id).all()}


def _expiry_alerts(tenant_id, terms, today, records=None):
    """انتهاء الصلاحية: تاريخ الصنف الصريح، أو عمره الافتراضي منذ آخر دخول."""
    alerts = []
    items = Item.query.filter(
        Item.tenant_id == tenant_id,
        Item.status == "active",
    ).all()
    expiring_items = [it for it in items if it.expiry_date or it.shelf_life_days]
    if not expiring_items:
        return alerts

    last_in = _last_inbound_dates(tenant_id)
    if records is None:
        records = _balance_records(tenant_id, on_hand_only=True)
    by_item = {}
    for inv in records:
        by_item.setdefault(inv.item_id, []).append(inv)

    for item in expiring_items:
        balances = by_item.get(item.id)
        if not balances:
            continue
        for inv in balances:
            expiry = item.expiry_date
            if expiry is None and item.shelf_life_days:
                received_at = last_in.get((item.id, inv.warehouse_id))
                if received_at is None:
                    continue
                expiry = received_at.date() + timedelta(days=int(item.shelf_life_days))
            if expiry is None:
                continue

            days_left = (expiry - today).days
            if days_left >= EXPIRING_SOON_DAYS:
                continue

            warehouse_name = inv.warehouse.name if inv.warehouse else "—"
            if days_left < 0:
                alerts.append(_alert(
                    KIND_EXPIRY, SEVERITY_CRITICAL,
                    f"انتهاء صلاحية {terms['items']}",
                    f"«{item.name}» في {warehouse_name}: انتهت الصلاحية في {expiry.isoformat()} "
                    f"(منذ {-days_left} يومًا) — الكمية {_qty(inv.on_hand)}.",
                    item=item, warehouse_id=inv.warehouse_id, warehouse_name=warehouse_name,
                    on_hand=inv.on_hand, expiry_date=expiry.isoformat(), days_left=days_left,
                    href="/items",
                ))
            else:
                when = "اليوم" if days_left == 0 else f"بعد {days_left} يومًا"
                alerts.append(_alert(
                    KIND_EXPIRY, SEVERITY_WARNING,
                    f"انتهاء صلاحية {terms['items']}",
                    f"«{item.name}» في {warehouse_name}: تنتهي الصلاحية في {expiry.isoformat()} "
                    f"({when}) — الكمية {_qty(inv.on_hand)}.",
                    item=item, warehouse_id=inv.warehouse_id, warehouse_name=warehouse_name,
                    on_hand=inv.on_hand, expiry_date=expiry.isoformat(), days_left=days_left,
                    href="/items",
                ))
    return alerts


def _ledger_alerts(tenant_id, terms):
    alerts = []
    report = LedgerAuditor(tenant_id).audit()
    for row in report["mismatches"]:
        parts = []
        if abs(row["qty_difference"]) > 1e-4:
            parts.append(f"كمية الدفتر {_qty(row['book_qty'])} مقابل {_qty(row['ledger_qty'])} في سجل الحركات")
        if abs(row["value_difference"]) > 0.005:
            parts.append(f"قيمة الدفتر {_money(row['book_value'])} مقابل {_money(row['ledger_cost'])}")
        if row["chain_broken"]:
            parts.append(f"انقطاع في سلسلة الأرصدة قبل/بعد في {row['chain_broken']} موضعًا")
        if not parts:
            continue
        alerts.append(_alert(
            KIND_LEDGER, SEVERITY_CRITICAL,
            f"اختلاف دفتر {terms['stock']}",
            f"«{row['item_name']}» في {row['warehouse_name']}: " + "، ".join(parts) + ".",
            item_id=row["item_id"], item_name=row["item_name"],
            warehouse_id=row["warehouse_id"], warehouse_name=row["warehouse_name"],
            href="/inventory-hub/",
            qty_difference=row["qty_difference"], value_difference=row["value_difference"],
            chain_broken=row["chain_broken"],
        ))
    return alerts


# ============================================================
#   الواجهة العامة
# ============================================================

def build_smart_alerts(tenant_id, limit=12, sector_ctx=None, today: date = None) -> dict:
    """يجمع تنبيهات الشركة مرتبة: الأشد خطورة أولًا ثم اختلاف الدفتر فالنفاد فالصلاحية
    فالدوران. يُرجع {"alerts": [...], "summary": {...}, "sector": {...}, "generated_at"}.
    """
    if not tenant_id:
        raise ValueError("التنبيهات تحتاج شركة محددة")
    tenant_id = int(tenant_id)
    today = today or datetime.utcnow().date()

    if sector_ctx is None:
        from modules.tenants.models.tenant_model import Tenant

        sector_ctx = get_sector_context(db.session.get(Tenant, tenant_id))
    terms = _terms(sector_ctx)

    # المرحلة 6: تُقرأ الأرصدة مرة واحدة (مع الصنف والمستودع) وتُشارك بين المصادر
    # بدل تحميل كل الأرصدة ثلاث مرات واستعلام لكل صف
    all_records = _balance_records(tenant_id)
    positive_records = [inv for inv in all_records if float(inv.on_hand or 0) > 0]

    sources = (
        (_ledger_alerts, (tenant_id, terms), {}),
        (_stockout_alerts, (tenant_id, terms, limit, today), {"records": all_records}),
        (_expiry_alerts, (tenant_id, terms, today), {"records": positive_records}),
        (_slow_alerts, (tenant_id, terms, today), {"records": positive_records}),
    )
    alerts = []
    errors = []
    for func, args, kwargs in sources:
        try:
            alerts.extend(func(*args, **kwargs))
        except Exception as exc:  # مصدر يفشل لا يُسقط اللوحة
            db.session.rollback()
            errors.append({"source": func.__name__, "error": str(exc)})

    alerts.sort(key=lambda a: (_SEVERITY_RANK.get(a["severity"], 9), _KIND_RANK.get(a["kind"], 9),
                               -(a["metrics"].get("value_difference") or 0)))
    summary = {
        "total": len(alerts),
        "critical": sum(1 for a in alerts if a["severity"] == SEVERITY_CRITICAL),
        "warning": sum(1 for a in alerts if a["severity"] == SEVERITY_WARNING),
        "info": sum(1 for a in alerts if a["severity"] == SEVERITY_INFO),
        "by_kind": {kind: sum(1 for a in alerts if a["kind"] == kind) for kind in KIND_LABELS},
        "shown": min(len(alerts), limit),
        "hidden": max(len(alerts) - limit, 0),
    }
    return {
        "alerts": alerts[:limit],
        "summary": summary,
        "sector": {
            "code": sector_ctx.code,
            "name_ar": sector_ctx.name_ar,
            "is_known": sector_ctx.is_known,
            "items_label": terms["items"],
            "stock_label": terms["stock"],
        },
        "errors": errors,
        "generated_at": datetime.utcnow().isoformat(timespec="seconds"),
    }
