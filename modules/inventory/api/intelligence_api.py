from flask import Blueprint, request, jsonify
from rbac.middleware.access_control import permission_required
from datetime import datetime, timedelta
from extensions import db

# -------------------------------
# خدمات الذكاء
# -------------------------------
from modules.inventory.services.inventory_engine.intelligence_service import IntelligenceService
from modules.inventory.services.inventory_engine.costing import CostingEngine
from modules.inventory.services.inventory_engine.planning import PlanningEngine, DEFAULT_LEAD_TIME_DAYS

# -------------------------------
# Models الأساسية
# -------------------------------
from modules.items.models.items_model import Item
from modules.warehouses.models.warehouses_model import Warehouse
from modules.inventory.models.stock_movement_model import StockMovement

from modules.inventory.models.inventory_model import InventoryItem

# -------------------------------
# Models المبيعات (Sales Orders)
# -------------------------------
from modules.sales_orders.models.sales_orders_model import SalesOrder, SalesOrderItem
from modules.customers.models.customers_model import Customer

# -------------------------------
# Blueprint
# -------------------------------
bp = Blueprint("intelligence_api", __name__, url_prefix="/api/intelligence")

# -------------------------------
# Instances
# -------------------------------
service = IntelligenceService()          # الذكاء فقط

# ============================================================
# RESPONSE HELPERS (STANDARD + FLEXIBLE)
# ============================================================

from flask import jsonify

def response_ok(items=None, kpis=None, meta=None, **extra):
    """
    نسخة محسّنة من response_ok:
    - تحافظ على التوافق مع الأنظمة القديمة (items/kpis/meta)
    - وتسمح بإضافة حقول جديدة مثل insights بدون كسر أي API
    """
    payload = {
        "ok": True,
        "items": items or [],
        "kpis": kpis or {},
        "meta": meta or {"count": len(items or [])}
    }

    # أي حقول إضافية (مثل insights)
    if extra:
        payload.update(extra)

    return jsonify(payload)


def response_error(msg, code=400):
    return jsonify({"ok": False, "error": msg}), code


# ============================================================
# FILTERS (STANDARD)
# ============================================================

def get_filters(*names):
    data = {}
    for n in names:
        v = request.args.get(n)
        if v is not None and v != "":
            data[n] = v
    return data


# ============================================================
# MOVEMENT → JSON (STANDARD)
# ============================================================

def movement_to_json(m):
    return {
        "id": m.id,
        "item_id": m.item_id,
        "item_name": m.item.name if m.item else None,
        "warehouse_id": m.warehouse_id,
        "warehouse_name": m.warehouse.name if m.warehouse else None,
        "movement_type": m.movement_type,
        "quantity": m.quantity,
        "reference_id": m.reference_id,
        "reference_type": m.reference_type,
        "note": m.note,
        "created_at": m.created_at.isoformat(),

        # 🔥 السطر اللي يخلي مودال الذكاء يعرض الحركة
        "date": m.created_at.strftime("%Y-%m-%d %H:%M:%S"),
    }


# ============================================================
# ADVANCED FORECAST (HOLT-WINTERS + SEASONAL DECOMPOSITION)
# ============================================================
@bp.get("/forecast")
@permission_required("inventory.view")
def api_forecast():
    try:
        f = get_filters("item_id", "warehouse_id", "date_from", "date_to", "horizon")

        if "item_id" not in f or "warehouse_id" not in f:
            return response_error("item_id و warehouse_id مطلوبان")

        item_id = int(f["item_id"])
        warehouse_id = int(f["warehouse_id"])
        horizon = int(f.get("horizon", 30))

        date_from = f.get("date_from")
        date_to = f.get("date_to")

        # ============================================================
        # 1) AUTO DATE RANGE IF EMPTY
        # ============================================================
        if not date_from or not date_to:
            from datetime import datetime
            from modules.inventory.services.inventory_engine.movement import MovementService

            mv = MovementService()
            date_range = mv.get_date_range(item_id, warehouse_id)

            if date_range:
                date_from = date_range["min_date"]
                date_to = date_range["max_date"]
            else:
                # لا توجد حركات إطلاقاً → استخدم تاريخ اليوم
                today = datetime.utcnow().date()
                date_from = today
                date_to = today

        # ============================================================
        # 2) جلب البيانات التاريخية
        # ============================================================
        historical = service.forecast.get_historical_usage(
            item_id=item_id,
            warehouse_id=warehouse_id,
            date_from=date_from,
            date_to=date_to
        )

        if len(historical) < 0:
            return response_error("لا توجد بيانات كافية للتنبؤ")

        # ============================================================
        # 3) تشغيل Holt-Winters + Seasonal Decomposition
        # ============================================================
        result = service.forecast.run_advanced_forecast(
            historical=historical,
            horizon=horizon
        )

        return response_ok({
            "historical": result["historical"],
            "forecast": result["forecast"],
            "stats": result["stats"],
            "insights": result["insights"]
        })

    except Exception as e:
        return response_error(str(e), 500)


# ============================================================
# SAFETY STOCK
# ============================================================
@bp.get("/safety_stock")
@permission_required("inventory.view")
def api_safety_stock():

    try:
        f = get_filters("item_id", "warehouse_id", "days", "lead_time", "service_level")

        if "item_id" not in f or "warehouse_id" not in f:
            return response_error("item_id و warehouse_id مطلوبان")

        if "lead_time" not in f:
            return response_error("lead_time مطلوب لحساب Safety Stock")

        item_id = int(f["item_id"])
        warehouse_id = int(f["warehouse_id"])
        days = int(f.get("days", 60))
        lead_time = int(f["lead_time"])
        service_level = float(f.get("service_level", 1.65))

        std_daily = service.safety.calculate_daily_std(item_id, warehouse_id, days)

        safety_stock_value = service.safety.calculate_safety_stock(
            std_daily_usage=std_daily,
            lead_time_days=lead_time,
            service_level=service_level
        )

        return response_ok(
            items=[{
                "item_id": item_id,
                "warehouse_id": warehouse_id,
                "std_daily_usage": std_daily,
                "lead_time": lead_time,
                "service_level": service_level,
                "safety_stock": safety_stock_value
            }]
        )

    except Exception as e:
        return response_error(str(e), 500)

# ============================================================
# DEMAND PLANNING — REAL VERSION (FIXED)
# ============================================================
@bp.get("/demand_planning")
@permission_required("inventory.view")
def api_demand_planning():

    try:
        # الفلاتر الأساسية
        f = get_filters("item", "warehouse", "period")

        item = f.get("item")
        warehouse = f.get("warehouse")
        period = int(f.get("period", 30))  # افتراضي 30 يوم

        if not item or not warehouse:
            return response_error("item و warehouse مطلوبان")

        # ============================
        # 1) جلب بيانات الصنف
        # ============================
        item_obj = Item.query.get(item)
        if not item_obj:
            return response_error("الصنف غير موجود")

        # ============================
        # 2) جلب بيانات المستودع
        # ============================
        wh_obj = Warehouse.query.get(warehouse)
        if not wh_obj:
            return response_error("المستودع غير موجود")

        # ============================
        # 3) الخطة كاملة من المصدر الواحد (planning.py): استهلاك، انحراف،
        #    مخزون أمان، نقطة طلب، توقع، كمية شراء، تغطية، مركز
        # ============================
        plan = PlanningEngine.plan(
            item_obj.id, wh_obj.id, days=period,
            lead_time_days=getattr(item_obj, "lead_time_days", None) or DEFAULT_LEAD_TIME_DAYS,
        )
        daily_avg = plan["daily_usage"]
        forecast = plan["forecast"]
        available = plan["on_hand"]
        reserved = plan["reserved"]
        safety_stock = plan["safety_stock"]
        rop = plan["reorder_point"]
        gap = (forecast + safety_stock) - (available - reserved + plan["incoming"])
        suggested = plan["purchase_qty"]

        return response_ok(
            items=[{
                "item_name": item_obj.name,
                "warehouse_name": wh_obj.name,
                "forecast": round(forecast, 2),
                "available": available,
                "reserved": reserved,
                "safety_stock": safety_stock,
                "rop": rop,
                "gap": round(gap, 2),
                "suggested": round(suggested, 2),
                "daily_usage": round(daily_avg, 4),
                "days_of_supply": plan["days_of_supply"],
                "status": plan["status"]
            }],
            kpis={
                "forecast": round(forecast, 2),
                "available": available,
                "reserved": reserved,
                "safety_stock": safety_stock,
                "rop": rop,
                "status": plan["status"]
            }
        )

    except Exception as e:
        print("\n" + "="*60)
        print("Error message:", e)
        print("-"*60)
        import traceback
        traceback.print_exc()
        print("="*60 + "\n")
        return response_error(str(e), 500)
        
# ============================================================
# RESERVATIONS — SALES ORDERS (FINAL & CORRECT)
# ============================================================
@bp.get("/reservations")
@permission_required("inventory.view")
def api_reservations():

    try:
        # الفلاتر الأساسية
        f = get_filters("item_id", "warehouse_id", "status")

        item_id = f.get("item_id")
        warehouse_id = f.get("warehouse_id")
        status = f.get("status")  # اختياري

        # ============================
        # 1) بناء الاستعلام الأساسي
        # ============================
        query = (
            db.session.query(
                SalesOrder.id.label("order_id"),
                SalesOrder.status.label("status"),
                SalesOrder.order_date.label("order_date"),
                SalesOrder.customer_id.label("customer_id"),
                SalesOrder.warehouse_id.label("warehouse_id"),
                SalesOrderItem.item_id.label("item_id"),
                SalesOrderItem.quantity.label("reserved_qty"),
                Item.name.label("item_name"),
                Warehouse.name.label("warehouse_name")
            )
            .join(SalesOrderItem, SalesOrder.id == SalesOrderItem.sales_order_id)
            .join(Item, Item.id == SalesOrderItem.item_id)
            .join(Warehouse, Warehouse.id == SalesOrder.warehouse_id)
        )

        # ============================
        # 2) تطبيق الفلاتر
        # ============================
        if item_id:
            query = query.filter(SalesOrderItem.item_id == int(item_id))

        if warehouse_id:
            query = query.filter(SalesOrder.warehouse_id == int(warehouse_id))

        if status:
            query = query.filter(SalesOrder.status == status)

        # ============================
        # 3) تنفيذ الاستعلام
        # ============================
        rows = query.all()

        # ============================
        # 4) تجهيز البيانات للإرجاع
        # ============================
        items = []
        total_reserved = 0

        for r in rows:
            total_reserved += r.reserved_qty

            # جلب اسم العميل بدون JOIN
            customer = Customer.query.get(r.customer_id)

            items.append({
                "order_id": r.order_id,
                "status": r.status,
                "order_date": r.order_date.strftime("%Y-%m-%d"),
                "customer_name": customer.name if customer else "-",
                "warehouse_name": r.warehouse_name,
                "item_name": r.item_name,
                "reserved_qty": r.reserved_qty
            })

        # ============================
        # 5) KPIs
        # ============================
        kpis = {
            "total_reservations": len(rows),
            "total_reserved_qty": total_reserved
        }

        return response_ok(items=items, kpis=kpis)

    except Exception as e:
        print("\n" + "="*60)
        print("RESERVATIONS ERROR")
        print("Error message:", e)
        print("-"*60)
        import traceback
        traceback.print_exc()
        print("="*60 + "\n")
        return response_error(str(e), 500)
        
  
# ============================================================
# REORDER POINT (ROP)
# ============================================================
@bp.get("/reorder_point")
@permission_required("inventory.view")
def api_reorder_point():

    try:
        # الفلاتر الأساسية
        f = get_filters("item_id", "warehouse_id", "days", "lead_time")

        if "item_id" not in f or "warehouse_id" not in f:
            return response_error("item_id و warehouse_id مطلوبان")

        item_id = int(f["item_id"])
        warehouse_id = int(f["warehouse_id"])
        days = int(f.get("days", 60))
        lead_time = int(f.get("lead_time", 7))

        # ============================
        # 1) حساب الاستهلاك اليومي
        # ============================
        daily_avg = service.demand.calculate_daily_avg(
            item_id=item_id,
            warehouse_id=warehouse_id,
            days=days
        )

        # ============================
        # 2) حساب Safety Stock
        # ============================
        safety_stock = service.demand.calculate_safety_stock(
            item_id=item_id,
            warehouse_id=warehouse_id
        )

        # ============================
        # 3) حساب ROP
        # ============================
        rop = service.demand.calculate_rop(
            daily_usage=daily_avg,
            lead_time=lead_time,
            safety_stock=safety_stock
        )

        # ============================
        # 4) إرجاع البيانات
        # ============================
        return response_ok(
            items=[{
                "item_id": item_id,
                "warehouse_id": warehouse_id,
                "daily_usage": round(daily_avg, 2),
                "lead_time": lead_time,
                "safety_stock": safety_stock,
                "rop": rop
            }]
        )

    except Exception as e:
        return response_error(str(e), 500)
        
                                    
# ============================================================
# MOVEMENTS — INTELLIGENCE VERSION (ENRICHED + KPIs)
# ============================================================
@bp.get("/movements")
@permission_required("inventory.view")
def api_movements():

    try:
        # -----------------------------
        # 1) قراءة الفلاتر
        # -----------------------------
        f = get_filters("item_id", "warehouse_id", "movement_type", "date_from", "date_to")

        item_id = f.get("item_id")
        warehouse_id = f.get("warehouse_id")
        movement_type = f.get("movement_type")
        date_from = f.get("date_from")
        date_to = f.get("date_to")

        # -----------------------------
        # 2) بناء الاستعلام
        # -----------------------------
        q = (
            db.session.query(
                StockMovement,
                Warehouse.name.label("warehouse_name"),
                Item.name.label("item_name"),
            )
            .join(Warehouse, Warehouse.id == StockMovement.warehouse_id)
            .join(Item, Item.id == StockMovement.item_id)
            .order_by(StockMovement.created_at.desc())
        )

        # -----------------------------
        # 3) تطبيق الفلاتر
        # -----------------------------
        if item_id:
            q = q.filter(StockMovement.item_id == int(item_id))

        if warehouse_id:
            q = q.filter(StockMovement.warehouse_id == int(warehouse_id))

        if movement_type:
            q = q.filter(StockMovement.movement_type == movement_type)

        if date_from:
            df = datetime.fromisoformat(date_from)
            q = q.filter(StockMovement.created_at >= df)

        # 🔥🔥🔥 التصحيح الذهبي — يشمل اليوم كامل
        if date_to:
            dt = datetime.fromisoformat(date_to) + timedelta(days=1)
            q = q.filter(StockMovement.created_at < dt)

        rows = q.all()

        # -----------------------------
        # 4) تجهيز items
        # -----------------------------
        items = []
        total_in = 0
        total_out = 0
        count = 0
        last_movement_date = None

        IN_TYPES = {"IN", "ADJ_IN", "CORR_IN", "CC_IN", "TR_IN", "REV_OUT", "REV_TR_OUT", "REV_CC_OUT"}
        OUT_TYPES = {"OUT", "ADJ_OUT", "CORR_OUT", "CC_OUT", "TR_OUT", "COM", "REV_IN", "REV_TR_IN", "REV_CC_IN"}

        for mv, wh_name, item_name in rows:
            count += 1

            # اتجاه الحركة
            if mv.movement_type in IN_TYPES:
                total_in += float(mv.quantity)
            elif mv.movement_type in OUT_TYPES:
                total_out += float(mv.quantity)

            # آخر حركة
            if mv.created_at:
                if not last_movement_date or mv.created_at > last_movement_date:
                    last_movement_date = mv.created_at

            items.append({
                "id": mv.id,
                "item_id": mv.item_id,
                "item_name": item_name,
                "warehouse_id": mv.warehouse_id,
                "warehouse_name": wh_name,
                "movement_type": mv.movement_type,
                "quantity": float(mv.quantity),
                "reference_type": mv.reference_type or "",
                "reference_id": mv.reference_id,
                "note": mv.note or "",
                "created_at": mv.created_at.strftime("%Y-%m-%d %H:%M"),
            })

        # -----------------------------
        # 5) KPIs
        # -----------------------------
        net = total_in - total_out

        if count == 0:
            activity_level = "NO_ACTIVITY"
        elif count < 5:
            activity_level = "LOW"
        elif count < 20:
            activity_level = "MEDIUM"
        else:
            activity_level = "HIGH"

        kpis = {
            "total_in": total_in,
            "total_out": total_out,
            "net_movement": net,
            "movements_count": count,
            "last_movement": last_movement_date.strftime("%Y-%m-%d %H:%M") if last_movement_date else None,
            "activity_level": activity_level,
        }

        # -----------------------------
        # 6) INSIGHTS
        # -----------------------------
        insights = {}

        if count == 0:
            insights["summary"] = "لا توجد أي حركات في الفترة المحددة."
        else:
            if total_out > total_in:
                insights["summary"] = "الاستهلاك أعلى من التوريد في الفترة المحددة."
            elif total_in > total_out:
                insights["summary"] = "التوريد أعلى من الاستهلاك في الفترة المحددة."
            else:
                insights["summary"] = "التوريد والاستهلاك متوازنان تقريبًا في الفترة المحددة."

        return response_ok(items=items, kpis=kpis, insights=insights)

    except Exception as e:
        return response_error(str(e), 500)


# ============================================================
# RECEIVING — PURCHASE RECEIPTS (IN / PO)
# ULTRA PRO VERSION — Final Build
# ============================================================
@bp.get("/receiving")
@permission_required("inventory.view")
def api_receiving():

    try:
        f = get_filters("item_id", "warehouse_id", "supplier_id", "po_id", "date_from", "date_to")

        query = StockMovement.query.filter(
            StockMovement.movement_type == "IN"
        )

        # ============================
        # Filters
        # ============================
        if "item_id" in f:
            query = query.filter(StockMovement.item_id == int(f["item_id"]))

        if "warehouse_id" in f:
            query = query.filter(StockMovement.warehouse_id == int(f["warehouse_id"]))

        if "supplier_id" in f:
            query = query.filter(StockMovement.supplier_id == int(f["supplier_id"]))

        if "po_id" in f:
            query = query.filter(
                StockMovement.reference_type == "PO",
                StockMovement.reference_id == int(f["po_id"])
            )

        if "date_from" in f:
            df = datetime.fromisoformat(f["date_from"])
            query = query.filter(StockMovement.created_at >= df)

        if "date_to" in f:
            dt = datetime.fromisoformat(f["date_to"])
            query = query.filter(StockMovement.created_at <= dt)

        rows = query.order_by(StockMovement.created_at.desc()).all()

        items = []
        total_qty = 0

        for m in rows:
            total_qty += m.quantity

            # ============================
            # SAFE FETCHES
            # ============================

            # ITEM
            item_obj = Item.query.get(m.item_id)
            item_name = item_obj.name if item_obj else "-"

            # WAREHOUSE
            wh_obj = Warehouse.query.get(m.warehouse_id)
            warehouse_name = wh_obj.name if wh_obj else "-"

            # SUPPLIER + PO
            supplier_name = "-"
            supplier_id = None
            po_date = None

            if m.reference_type == "PO" and m.reference_id:
                po = PurchaseOrder.query.get(m.reference_id)
                if po:
                    po_date = po.created_at.strftime("%Y-%m-%d %H:%M:%S")
                    supplier = Supplier.query.get(po.supplier_id)
                    if supplier:
                        supplier_name = supplier.name
                        supplier_id = supplier.id

            items.append({
                "receipt_id": m.id,
                "po_id": m.reference_id,
                "supplier_id": supplier_id,
                "supplier_name": supplier_name,
                "item_name": item_name,
                "warehouse_name": warehouse_name,
                "quantity": m.quantity,
                "date": m.created_at.strftime("%Y-%m-%d %H:%M:%S"),
                "po_date": po_date,
                "note": m.note or "-"
            })

        # KPIs
        kpis = {
            "total_receipts": len(rows),
            "total_qty": total_qty
        }

        return response_ok(items=items, kpis=kpis)

    except Exception as e:
        print("\n===== RECEIVING ERROR =====")
        print(e)
        print("===========================\n")
        return response_error("حدث خطأ غير متوقع أثناء تحليل الاستلام", 500)


# ============================================================
# SHIPMENTS — SALES DELIVERIES (SAFE VERSION)
# ============================================================
@bp.get("/shipments")
@permission_required("inventory.view")
def api_shipments():

    try:
        f = get_filters("item_id", "warehouse_id", "order_id", "date_from", "date_to")

        query = StockMovement.query.filter(
            StockMovement.movement_type == "COM"   # شحنات مكتملة
        )

        # ============================
        # Filters
        # ============================
        if "item_id" in f:
            try:
                query = query.filter(StockMovement.item_id == int(f["item_id"]))
            except Exception:
                pass

        if "warehouse_id" in f:
            try:
                query = query.filter(StockMovement.warehouse_id == int(f["warehouse_id"]))
            except Exception:
                pass

        if "order_id" in f:
            try:
                query = query.filter(
                    StockMovement.reference_type == "SO",
                    StockMovement.reference_id == int(f["order_id"])
                )
            except Exception:
                pass

        if "date_from" in f:
            try:
                df = datetime.fromisoformat(f["date_from"])
                query = query.filter(StockMovement.created_at >= df)
            except Exception:
                pass

        if "date_to" in f:
            try:
                dt = datetime.fromisoformat(f["date_to"])
                query = query.filter(StockMovement.created_at <= dt)
            except Exception:
                pass

        rows = query.order_by(StockMovement.created_at.desc()).all()

        items = []
        total_qty = 0

        for m in rows:
            total_qty += m.quantity

            # ============================
            # SAFE ITEM FETCH
            # ============================
            item_obj = Item.query.get(m.item_id)
            item_name = item_obj.name if item_obj else "-"

            # ============================
            # SAFE WAREHOUSE FETCH
            # ============================
            wh_obj = Warehouse.query.get(m.warehouse_id)
            warehouse_name = wh_obj.name if wh_obj else "-"

            # ============================
            # SAFE ORDER + CUSTOMER FETCH
            # ============================
            order = None
            customer = None

            if m.reference_type == "SO" and m.reference_id:
                order = SalesOrder.query.get(m.reference_id)

                if order and order.customer_id:
                    customer = Customer.query.get(order.customer_id)

            customer_name = customer.name if customer else "-"

            items.append({
                "shipment_id": m.id,
                "order_id": m.reference_id or "-",
                "customer_name": customer_name,
                "item_name": item_name,
                "warehouse_name": warehouse_name,
                "quantity": m.quantity,
                "date": m.created_at.strftime("%Y-%m-%d %H:%M:%S"),
                "note": m.note or "-"
            })

        # KPIs
        kpis = {
            "total_shipments": len(rows),
            "total_qty": total_qty
        }

        return response_ok(items=items, kpis=kpis)

    except Exception as e:
        print("\n===== SHIPMENTS ERROR =====")
        print(e)
        print("===========================\n")
        return response_error("حدث خطأ غير متوقع أثناء تحليل الشحنات", 500)


# ============================================================
# TRANSFERS — Warehouse to Warehouse Movements (ULTRA PRO)
# ============================================================
@bp.get("/transfers")
@permission_required("inventory.view")
def api_transfers():

    try:
        from sqlalchemy import or_, and_

        # 0) قراءة الفلاتر + تنظيف المفاتيح الفارغة
        f = get_filters("item_id", "from_wh", "to_wh", "reference_id", "date_from", "date_to")
        f = {k: v for k, v in f.items() if k and v}

        # 1) منع التحليل إذا كان المستودعان نفس الشيء
        if "from_wh" in f and "to_wh" in f:
            if int(f["from_wh"]) == int(f["to_wh"]):
                return response_ok(
                    items=[],
                    kpis={
                        "total_transfers": 0,
                        "total_sent": 0,
                        "total_received": 0,
                        "net_flow": 0,
                        "sent_count": 0,
                        "received_count": 0
                    },
                    insights={"summary": "لا يمكن تحليل تحويلات بين نفس المستودع."},
                    what_if={}
                )

        # 2) TR_OUT + TR_IN فقط + JOIN
        query = (
            db.session.query(
                StockMovement,
                Warehouse.name.label("warehouse_name"),
                Item.name.label("item_name"),
            )
            .join(Warehouse, Warehouse.id == StockMovement.warehouse_id)
            .join(Item, Item.id == StockMovement.item_id)
            .filter(StockMovement.movement_type.in_(["TR_OUT", "TR_IN"]))
        )

        # 3) فلترة الصنف
        if "item_id" in f:
            query = query.filter(StockMovement.item_id == int(f["item_id"]))

        # 4) فلترة المستودعات حسب الاتجاه
        if "from_wh" in f and "to_wh" in f:
            query = query.filter(
                or_(
                    and_(StockMovement.movement_type == "TR_OUT",
                         StockMovement.warehouse_id == int(f["from_wh"])),
                    and_(StockMovement.movement_type == "TR_IN",
                         StockMovement.warehouse_id == int(f["to_wh"]))
                )
            )
        elif "from_wh" in f:
            query = query.filter(
                and_(StockMovement.movement_type == "TR_OUT",
                     StockMovement.warehouse_id == int(f["from_wh"]))
            )
        elif "to_wh" in f:
            query = query.filter(
                and_(StockMovement.movement_type == "TR_IN",
                     StockMovement.warehouse_id == int(f["to_wh"]))
            )

        # 5) فلترة المرجع
        if "reference_id" in f:
            query = query.filter(StockMovement.reference_id == int(f["reference_id"]))

        # 6) فلترة التاريخ — نفس أسلوب movements
        if "date_from" in f:
            df = datetime.fromisoformat(f["date_from"])
            query = query.filter(StockMovement.created_at >= df)

        if "date_to" in f:
            dt = datetime.fromisoformat(f["date_to"]) + timedelta(days=1)
            query = query.filter(StockMovement.created_at < dt)

        # 7) تنفيذ الاستعلام
        rows = query.order_by(StockMovement.created_at.desc()).all()

        items = []
        total_sent = 0
        total_received = 0

        for mv, wh_name, item_name in rows:

            if mv.movement_type == "TR_OUT":
                total_sent += abs(mv.quantity)   # OUT = قيمة موجبة
            else:
                total_received += mv.quantity    # IN = قيمة موجبة

            items.append({
                "id": mv.id,
                "item_id": mv.item_id,
                "item_name": item_name,
                "warehouse_id": mv.warehouse_id,
                "warehouse_name": wh_name,
                "movement_type": mv.movement_type,
                "quantity": mv.quantity,
                "reference_id": mv.reference_id or "-",
                "note": mv.note or "-",
                "date": mv.created_at.strftime("%Y-%m-%d %H:%M:%S")
            })

        # 8) KPIs — النسخة الاحترافية
        net_flow = total_received - total_sent   # صافي حقيقي

        kpis = {
            "total_transfers": len(rows),
            "total_sent": total_sent,
            "total_received": total_received,
            "net_flow": net_flow,
            "sent_count": len([x for x,_,_ in rows if x.movement_type == "TR_OUT"]),
            "received_count": len([x for x,_,_ in rows if x.movement_type == "TR_IN"])
        }

        # 9) Insights — احترافي
        if len(rows) == 0:
            insights = {"summary": "لا توجد أي تحويلات في الفترة المحددة."}
        else:
            if net_flow == 0:
                insights = {"summary": "الحركة متوازنة بين المستودعين."}
            elif net_flow > 0:
                insights = {"summary": "المستودع المستلم استفاد من صافي تدفق موجب."}
            else:
                insights = {"summary": "المستودع المرسل خسر كمية بصافي تدفق سالب."}

        # 10) What‑If Simulation — النسخة الذهبية
        what_if = {
            "increase_20": {
                "sent": round(total_sent * 1.2),
                "received": round(total_received * 1.2),
                "net_flow": round((total_received * 1.2) - (total_sent * 1.2))
            },
            "decrease_10": {
                "sent": round(total_sent * 0.9),
                "received": round(total_received * 0.9),
                "net_flow": round((total_received * 0.9) - (total_sent * 0.9))
            }
        }

        return response_ok(items=items, kpis=kpis, insights=insights, what_if=what_if)

    except Exception as e:
        import traceback
        print("🔥🔥🔥 TRANSFERS ERROR:", e)
        traceback.print_exc()
        return response_error(str(e), 500)
        
# ============================================================
# TRANSFER ITEMS — Only items that were actually transferred
# ============================================================
@bp.get("/transfer-items")
@permission_required("inventory.view")
def api_transfer_items():

    try:
        from sqlalchemy import or_, and_

        f = get_filters("from_wh", "to_wh")

        # إذا واحد منهم ناقص → رجّع قائمة فاضية
        if "from_wh" not in f or "to_wh" not in f:
            return response_ok(items=[])

        from_wh = int(f["from_wh"])
        to_wh   = int(f["to_wh"])

        # إذا المستودعين نفس الشي → هذا ليس تحويل
        if from_wh == to_wh:
            return response_ok(items=[])

        # الأساس: نريد فقط TR_OUT و TR_IN
        query = StockMovement.query.filter(
            StockMovement.movement_type.in_(["TR_OUT", "TR_IN"])
        )

        # فلترة الاتجاه الصحيح فقط
        query = query.filter(
            or_(
                and_(StockMovement.movement_type == "TR_OUT",
                     StockMovement.warehouse_id == from_wh),
                and_(StockMovement.movement_type == "TR_IN",
                     StockMovement.warehouse_id == to_wh)
            )
        )

        # نجلب الأصناف المميزة فقط
        item_ids = {m.item_id for m in query.all()}

        items = []
        for iid in item_ids:
            item = Item.query.get(iid)
            if item:
                items.append({
                    "item_id": item.id,
                    "code": item.code,
                    "name": item.name
                })

        return response_ok(items=items)

    except Exception as e:
        return response_error(str(e), 500)

# ============================================================
# ADJUSTMENTS — Stock Adjustments Intelligence (ONLY ADJ_IN / ADJ_OUT)
# ============================================================
@bp.get("/adjustments")
def api_adjustments():
    warehouse_id = request.args.get("warehouse_id", type=int)
    item_id = request.args.get("item_id", type=int)
    reference_id = request.args.get("reference_id")
    date_from = request.args.get("date_from")
    date_to = request.args.get("date_to")

    from datetime import datetime, timedelta

    # ============================
    # BASE QUERY (OUTER JOINS)
    # ============================
    q = db.session.query(
        StockMovement,
        Warehouse.name.label("warehouse_name"),
        Item.name.label("item_name"),
    ).outerjoin(
        Warehouse, Warehouse.id == StockMovement.warehouse_id
    ).outerjoin(
        Item, Item.id == StockMovement.item_id
    ).filter(
        StockMovement.movement_type.in_(["ADJ_IN", "ADJ_OUT"])
    )

    # ============================
    # FILTERS (SAFE CHECKS)
    # ============================
    if warehouse_id is not None:
        q = q.filter(StockMovement.warehouse_id == warehouse_id)

    if item_id is not None:
        q = q.filter(StockMovement.item_id == item_id)

    if reference_id:
        q = q.filter(StockMovement.reference_id == reference_id)

    # -----------------------------
    # FIX: Convert date strings to datetime
    # -----------------------------
    if date_from:
        try:
            dt_from = datetime.strptime(date_from, "%Y-%m-%d")
            q = q.filter(StockMovement.created_at >= dt_from)
        except Exception:
            pass

    if date_to:
        try:
            dt_to = datetime.strptime(date_to, "%Y-%m-%d") + timedelta(days=1)
            q = q.filter(StockMovement.created_at < dt_to)
        except Exception:
            pass

    # ============================
    # EXECUTE
    # ============================
    rows = q.order_by(StockMovement.created_at.desc()).all()

    items = []
    total_in = 0
    total_out = 0

    for mv, wh_name, item_name in rows:
        qty = float(mv.quantity)

        if mv.movement_type == "ADJ_IN":
            total_in += qty
        elif mv.movement_type == "ADJ_OUT":
            total_out += qty

        items.append({
            "date": mv.created_at.strftime("%Y-%m-%d %H:%M"),
            "item_name": item_name,
            "warehouse_name": wh_name,
            "movement_type": mv.movement_type,
            "quantity": qty,
            "reference_type": mv.reference_type,
            "reference_id": mv.reference_id,
            "note": mv.note or "",
        })

    # ============================
    # KPIs
    # ============================
    kpis = {
        "total_adjustments": len(rows),
        "total_adj_in": total_in,
        "total_adj_out": total_out,
        "net_adjustment": total_in + total_out,
    }

    return jsonify({"ok": True, "items": items, "kpis": kpis})
    
    
# ============================================================
# CORRECTIONS — Stock Corrections Intelligence (CORR_IN / CORR_OUT)
# ============================================================
@bp.get("/corrections")
def api_intelligence_corrections():

    warehouse_id = request.args.get("warehouse_id", type=int)
    item_id = request.args.get("item_id", type=int)
    reference_id = request.args.get("reference_id")
    reference_type = request.args.get("reference_type")
    date_from = request.args.get("date_from")
    date_to = request.args.get("date_to")

    from datetime import datetime, timedelta

    # ============================
    # BASE QUERY
    # ============================
    q = db.session.query(
        StockMovement,
        Warehouse.name.label("warehouse_name"),
        Item.name.label("item_name"),
    ).outerjoin(
        Warehouse, Warehouse.id == StockMovement.warehouse_id
    ).outerjoin(
        Item, Item.id == StockMovement.item_id
    ).filter(
        StockMovement.movement_type.in_(["CORR_IN", "CORR_OUT"])
    )

    # ============================
    # FILTERS
    # ============================
    if warehouse_id is not None:
        q = q.filter(StockMovement.warehouse_id == warehouse_id)

    if item_id is not None:
        q = q.filter(StockMovement.item_id == item_id)

    if reference_id:
        q = q.filter(StockMovement.reference_id == reference_id)

    if reference_type:
        q = q.filter(StockMovement.reference_type == reference_type)

    if date_from:
        try:
            dt_from = datetime.strptime(date_from, "%Y-%m-%d")
            q = q.filter(StockMovement.created_at >= dt_from)
        except Exception:
            pass

    if date_to:
        try:
            dt_to = datetime.strptime(date_to, "%Y-%m-%d") + timedelta(days=1)
            q = q.filter(StockMovement.created_at < dt_to)
        except Exception:
            pass

# ============================
    # EXECUTE
    # ============================
    rows = q.order_by(StockMovement.created_at.asc()).all()

    items = []
    total_in = 0
    total_out = 0

    # Opening / Closing (باستخدام on_hand_before / on_hand_after)
    opening_stock = None
    closing_stock = None

    for idx, (mv, wh_name, item_name) in enumerate(rows):
        qty = float(mv.quantity)

        if mv.movement_type == "CORR_IN":
            total_in += qty
        elif mv.movement_type == "CORR_OUT":
            total_out += qty

        # Opening Stock = أول on_hand_before موجود
        if opening_stock is None:
            opening_stock = mv.on_hand_before if mv.on_hand_before is not None else "—"

        # Closing Stock = آخر on_hand_after موجود
        closing_stock = mv.on_hand_after if mv.on_hand_after is not None else "—"

        items.append({
            "date": mv.created_at.strftime("%Y-%m-%d %H:%M"),
            "item_name": item_name,
            "warehouse_name": wh_name,
            "movement_type": mv.movement_type,
            "quantity": qty,
            "reference_type": mv.reference_type,
            "reference_id": mv.reference_id,
            "note": mv.note or "",
        })

# ============================
    # KPIs (Corrected)
    # ============================

    # Total Volume = |IN| + |OUT|
    total_volume = abs(total_in) + abs(total_out)

    # Net Change = IN - OUT  (OUT is negative, so IN + OUT)
    net_change = total_in + total_out

    kpis = {
        "opening_stock": opening_stock,
        "closing_stock": closing_stock,
        "total_corrections": len(rows),
        "total_corr_in": total_in,
        "total_corr_out": total_out,
        "total_volume": total_volume,
        "net_change": net_change,
    }

    return jsonify({"ok": True, "items": items, "kpis": kpis})

# ============================================================
# CORRECTIONS ENGINE — Apply Stock Correction
# ============================================================
@bp.post("/corrections/apply")
@permission_required("inventory.correct")
def api_apply_correction():

    try:
        data = request.get_json()

        item_id = data.get("item_id")
        warehouse_id = data.get("warehouse_id")
        target_qty = data.get("target_qty")
        reason = data.get("reason", "تصحيح مخزون")
        reference_id = data.get("reference_id")
        reference_type = data.get("reference_type")

        if not item_id or not warehouse_id or target_qty is None:
            return response_error("item_id, warehouse_id, target_qty مطلوبة", 400)

        service = CorrectionService()
        result = service.correct_stock(
            item_id=item_id,
            warehouse_id=warehouse_id,
            target_qty=target_qty,
            reason=reason,
            reference_id=reference_id,
            reference_type=reference_type
        )

        return response_ok(result=result)

    except Exception as e:
        return response_error(str(e), 500)
        
        
# ============================================================
# CYCLE COUNT — Inventory Accuracy Analysis (ONLY CC_IN / CC_OUT)
# ============================================================
@bp.get("/cycle_count")
@permission_required("inventory.view")
def api_cycle_count():

    try:
        from datetime import datetime, timedelta

        # ============================
        # FILTERS
        # ============================
        f = get_filters("item_id", "warehouse_id", "reference_id",
                        "reference_type", "date_from", "date_to")

        # ============================
        # BASE QUERY
        # ============================
        q = db.session.query(
            StockMovement,
            Warehouse.name.label("warehouse_name"),
            Item.name.label("item_name"),
        ).outerjoin(
            Warehouse, Warehouse.id == StockMovement.warehouse_id
        ).outerjoin(
            Item, Item.id == StockMovement.item_id
        ).filter(
            StockMovement.movement_type.in_(["CC_IN", "CC_OUT"])
        )

        # ============================
        # APPLY FILTERS
        # ============================
        if "item_id" in f:
            q = q.filter(StockMovement.item_id == int(f["item_id"]))

        if "warehouse_id" in f:
            q = q.filter(StockMovement.warehouse_id == int(f["warehouse_id"]))

        if "reference_id" in f:
            q = q.filter(StockMovement.reference_id == int(f["reference_id"]))

        if "reference_type" in f:
            q = q.filter(StockMovement.reference_type == f["reference_type"])

        # ---- FIXED DATE RANGE ----
        if "date_from" in f:
            try:
                df = datetime.strptime(f["date_from"], "%Y-%m-%d")
                q = q.filter(StockMovement.created_at >= df)
            except Exception:
                pass

        if "date_to" in f:
            try:
                dt = datetime.strptime(f["date_to"], "%Y-%m-%d") + timedelta(days=1)
                q = q.filter(StockMovement.created_at < dt)
            except Exception:
                pass

        # ============================
        # EXECUTE
        # ============================
        rows = q.order_by(StockMovement.created_at.desc()).all()

        items = []
        total_over = 0
        total_short = 0

        # ============================
        # PROCESS ROWS
        # ============================
        for mv, wh_name, item_name in rows:

            variance = float(mv.quantity) * (1 if mv.movement_type == "CC_IN" else -1)

            if variance > 0:
                total_over += variance
            elif variance < 0:
                total_short += abs(variance)

            items.append({
                "date": mv.created_at.strftime("%Y-%m-%d %H:%M"),
                "item_name": item_name,
                "warehouse_name": wh_name,
                "movement_type": mv.movement_type,
                "quantity": mv.quantity,
                "variance": variance,
                "reference_type": mv.reference_type or "-",
                "reference_id": mv.reference_id or "-",
                "note": mv.note or "-",
            })

        # ============================
        # KPIs
        # ============================
        total = len(rows)

        # accuracy = always 0% because only mismatches produce movements
        accuracy = 0 if total == 0 else 0

        kpis = {
            "total_counted": total,
            "accuracy": accuracy,
            "total_over": total_over,
            "total_short": total_short,
            "net_variance": total_over - total_short
        }

        return response_ok(items=items, kpis=kpis)

    except Exception as e:
        return response_error(str(e), 500)

# ============================================================
# REVERSALS — Professional Intelligence Engine (Aligned with ERP Law)
# ============================================================
@bp.get("/reversals")
@permission_required("inventory.view")
def api_reversals():
    try:
        from datetime import datetime, timedelta

        # ============================
        # FILTERS
        # ============================
        f = get_filters("item_id", "warehouse_id", "movement_id",
                        "date_from", "date_to")

        item_id = f.get("item_id")
        warehouse_id = f.get("warehouse_id")
        movement_id = f.get("movement_id")
        date_from = f.get("date_from")
        date_to = f.get("date_to")

        # ============================
        # BASE QUERY (REVERSALS ONLY)
        # ============================
        q = db.session.query(
            StockMovement,
            Warehouse.name.label("warehouse_name"),
            Item.name.label("item_name")
        ).outerjoin(
            Warehouse, Warehouse.id == StockMovement.warehouse_id
        ).outerjoin(
            Item, Item.id == StockMovement.item_id
        ).filter(
            StockMovement.movement_type.like("REV_%")
        )

        # ============================
        # APPLY FILTERS
        # ============================
        if item_id:
            q = q.filter(StockMovement.item_id == int(item_id))

        if warehouse_id:
            q = q.filter(StockMovement.warehouse_id == int(warehouse_id))

        if movement_id:
            q = q.filter(StockMovement.reference_id == int(movement_id))

        if date_from:
            df = datetime.fromisoformat(date_from)
            q = q.filter(StockMovement.created_at >= df)

        if date_to:
            dt = datetime.fromisoformat(date_to) + timedelta(days=1)
            q = q.filter(StockMovement.created_at < dt)

        # ============================
        # EXECUTE
        # ============================
        rows = q.order_by(StockMovement.created_at.desc()).all()

        items = []
        anomalies = []
        top_reversed = []

        # KPIs (بعد التصحيح)
        total_movements = len(rows)
        total_reversed_qty = 0
        total_original_qty = 0
        reversible_count = 0
        invalid_reversals = 0
        repeated_reversals = 0

        # ============================
        # PROCESS EACH REVERSAL
        # ============================
        for mv, wh_name, item_name in rows:

            qty = float(mv.quantity)

            # 🔥 نجمع فقط الحركات الظاهرة (ضمن المستودع والفترة)
            total_reversed_qty += qty

            # Fetch original movement
            original = StockMovement.query.get(mv.reference_id)

            original_qty = None
            original_type = None
            original_date = None
            delta_days = None

            if original:
                reversible_count += 1
                original_qty = float(original.quantity)
                original_type = original.movement_type
                original_date = original.created_at.strftime("%Y-%m-%d %H:%M") if original.created_at else None

                # 🔥 نجمع فقط الأصل إذا كان ضمن المستودع المفلتر
                if warehouse_id and original.warehouse_id == int(warehouse_id):
                    total_original_qty += original_qty

            # ============================
            # ANOMALY DETECTION
            # ============================
            anomaly_list = []

            if not original:
                anomaly_list.append("MISSING_ORIGINAL")

            if original:
                if original.movement_type in ("IN", "TR_IN") and not mv.movement_type.endswith("OUT"):
                    anomaly_list.append("INVALID_DIRECTION")

                if original.movement_type in ("OUT", "TR_OUT") and not mv.movement_type.endswith("IN"):
                    anomaly_list.append("INVALID_DIRECTION")

            if original and abs(original_qty) != abs(qty):
                anomaly_list.append("QTY_MISMATCH")

            rev_count = StockMovement.query.filter(
                StockMovement.reference_id == mv.reference_id,
                StockMovement.movement_type.like("REV_%")
            ).count()

            if rev_count > 1:
                anomaly_list.append("REPEATED_REVERSAL")
                repeated_reversals += 1

            if original and original.created_at and mv.created_at:
                delta = mv.created_at - original.created_at
                delta_days = delta.days
                if delta.days > 30:
                    anomaly_list.append("LATE_REVERSAL")

            if abs(qty) > 10000:
                anomaly_list.append("SUSPICIOUS_QTY")

            if anomaly_list:
                anomalies.append({
                    "movement_id": mv.id,
                    "quantity": qty,
                    "type": ", ".join(anomaly_list)
                })

            # ============================
            # BUILD ITEM ENTRY
            # ============================
            items.append({
                "movement_id": mv.id,
                "date": mv.created_at.strftime("%Y-%m-%d %H:%M"),
                "item_id": mv.item_id,
                "item_name": item_name,
                "warehouse_id": mv.warehouse_id,
                "warehouse_name": wh_name,
                "movement_type": mv.movement_type,
                "quantity": qty,
                "reference_id": mv.reference_id,
                "status": "OK" if not anomaly_list else "ANOMALY",
                "original_movement_type": original_type,
                "original_quantity": original_qty,
                "original_date": original_date,
                "delta_days": delta_days,
            })

            top_reversed.append({
                "movement_id": mv.id,
                "quantity": qty
            })

        # ============================
        # KPIs (بعد التصحيح)
        # ============================
        net_reversal = total_reversed_qty

        accuracy = 0
        if reversible_count > 0:
            accuracy = round(
                ((reversible_count - invalid_reversals - repeated_reversals) / reversible_count) * 100,
                2
            )

        kpis = {
            "total_movements": total_movements,
            "reversible_count": reversible_count,
            "reversed_count": total_movements,
            "total_original_qty": total_original_qty,
            "total_reversed_qty": total_reversed_qty,
            "net_reversal": net_reversal,
            "invalid_reversals": invalid_reversals,
            "repeated_reversals": repeated_reversals,
            "accuracy": accuracy
        }

        # ============================
        # INSIGHTS
        # ============================
        insights = {
            "top_reversed": sorted(top_reversed, key=lambda x: abs(x["quantity"]), reverse=True)[:5],
            "anomalies": anomalies
        }

        if total_movements == 0:
            insights["summary"] = "لا توجد أي حركات عكس في الفترة المحددة."
        else:
            if invalid_reversals > 0:
                insights["summary"] = "تم رصد حركات عكس بدون حركة أصلية مرتبطة، يُنصح بالمراجعة."
            elif repeated_reversals > 0:
                insights["summary"] = "تم رصد حركات عكس مكررة لنفس الحركة الأصلية."
            else:
                insights["summary"] = "حركات العكس تبدو منسجمة مع الحركات الأصلية من حيث الكمية والاتجاه."

        return response_ok(items=items, kpis=kpis, insights=insights)

    except Exception as e:
        return response_error(str(e), 500)

# ============================================================
# REVERSALS — APPLY REVERSAL
# ============================================================
@bp.post("/reversals/apply")
@permission_required("inventory.reverse")
def api_apply_reversal():

    try:
        data = request.get_json()

        movement_id = data.get("movement_id")
        reason = data.get("reason", "عكس حركة مخزون")

        if not movement_id:
            return response_error("movement_id مطلوب", 400)

        service = ReversalService()
        result = service.reverse_movement(
            movement_id=movement_id,
            reason=reason
        )

        return response_ok(result=result)

    except Exception as e:
        return response_error(str(e), 500)
        
# ============================================================
# AGING — CONTRACT V1 (UIE MODAL ENGINE)
# ============================================================

@bp.get("/aging")
@permission_required("inventory.view")
def api_aging():

    try:
        f = get_filters("item_id", "warehouse_id", "on_hand", "unit_cost")

        if not all(k in f for k in ["item_id", "warehouse_id", "on_hand", "unit_cost"]):
            return response_error("item_id و warehouse_id و on_hand و unit_cost مطلوبة")

        result = service.aging.calculate_item_aging(
            item_id=int(f["item_id"]),
            warehouse_id=int(f["warehouse_id"]),
            on_hand=float(f["on_hand"]),
            unit_cost=float(f["unit_cost"])
        )

        return jsonify({
            "ok": True,
            "item": result
        })

    except Exception as e:
        import traceback
        traceback.print_exc()
        return response_error(str(e), 500)



# ============================================================
# WAREHOUSE ITEMS — FOR AGING ENGINE
# ============================================================

@bp.get("/warehouse-items-aging")
@permission_required("inventory.view")
def api_warehouse_items_aging():

    try:
        warehouse_id = request.args.get("warehouse_id")
        if not warehouse_id:
            return response_error("warehouse_id مطلوب")

        warehouse_id = int(warehouse_id)

        rows = (
            db.session.query(
                Item.id.label("item_id"),
                Item.code,
                Item.name,
                InventoryItem.on_hand,
                CostingEngine.valuation_expression().label("unit_cost")
            )
            .join(
                InventoryItem,
                (InventoryItem.item_id == Item.id) &
                (InventoryItem.warehouse_id == warehouse_id)
            )
            .order_by(Item.code.asc())
            .all()
        )

        items = []
        for item_id, code, name, on_hand, unit_cost in rows:
            items.append({
                "item_id": item_id,
                "code": code,
                "name": name,
                "on_hand": on_hand or 0,
                "unit_cost": unit_cost or 0
            })

        return response_ok(items=items)

    except Exception as e:
        return response_error(str(e), 500)
        

# ============================================================
# ABC ANALYSIS — النسخة النهائية المصحّحة
# ============================================================
@bp.post("/abc")
@permission_required("inventory.view")
def api_abc():

    try:
        # -------------------------------------------------------
        # 1) استقبال JSON من الطلب
        # -------------------------------------------------------
        data = request.get_json()

        if not data:
            return response_error("البيانات المرسلة غير صالحة", 400)

        warehouse_id = data.get("warehouse_id")
        items = data.get("items")

        # -------------------------------------------------------
        # 2) التحقق من المدخلات
        # -------------------------------------------------------
        if not warehouse_id:
            return response_error("warehouse_id مطلوب", 400)

        if not items:
            return response_error("items مطلوب كـ JSON Array", 400)

        if not isinstance(items, list):
            return response_error("صيغة items غير صحيحة — يجب أن يكون Array", 400)

        # -------------------------------------------------------
        # 3) تنفيذ تحليل ABC
        # -------------------------------------------------------
        classified = service.abc.classify(items)

        # -------------------------------------------------------
        # 4) إرجاع النتيجة
        # -------------------------------------------------------
        return response_ok(items=classified)

    except Exception as e:
        return response_error(str(e), 500)

# ============================================================
# GET WAREHOUSE ITEMS FOR ABC ANALYSIS
# ============================================================

@bp.get("/warehouse-items")
@permission_required("inventory.view")
def api_get_warehouse_items():

    try:
        f = get_filters("warehouse_id")

        if "warehouse_id" not in f:
            return response_error("warehouse_id مطلوب")

        warehouse_id = int(f["warehouse_id"])

        # -------------------------------------------------------
        # 1) جلب كل الأصناف من جدول Item
        # -------------------------------------------------------
        rows = (
            db.session.query(
                Item.id.label("item_id"),
                Item.code,
                Item.name,
                CostingEngine.valuation_expression().label("unit_cost"),
                InventoryItem.on_hand
            )
            .outerjoin(
                InventoryItem,
                (InventoryItem.item_id == Item.id) &
                (InventoryItem.warehouse_id == warehouse_id)
            )
            .order_by(Item.code.asc())
            .all()
        )

        result = []

        # -------------------------------------------------------
        # 2) حساب الاستهلاك السنوي لكل صنف — المرحلة 6: استعلام مجمّع واحد
        #    لكل أصناف المستودع بدل استعلام لكل صنف (N+1)
        # -------------------------------------------------------
        from sqlalchemy import func as _func

        usage_rows = []
        item_ids = [row[0] for row in rows]
        if item_ids:
            usage_rows = (
                db.session.query(
                    StockMovement.item_id.label("item_id"),
                    _func.sum(_func.abs(StockMovement.quantity)).label("annual_usage"),
                    _func.count(StockMovement.id).label("movement_count"),
                    _func.max(StockMovement.created_at).label("last_movement"),
                )
                .filter(
                    StockMovement.item_id.in_(item_ids),
                    StockMovement.warehouse_id == warehouse_id,
                    StockMovement.movement_type.in_(["OUT", "COM"]),
                    StockMovement.created_at >= (datetime.utcnow() - timedelta(days=365))
                )
                .group_by(StockMovement.item_id)
                .all()
            )
        usage_by_item = {row.item_id: row for row in usage_rows}

        for item_id, code, name, unit_cost, on_hand in rows:

            usage = usage_by_item.get(item_id)
            annual_usage = float(usage.annual_usage or 0) if usage else 0
            movement_count = int(usage.movement_count or 0) if usage else 0

            last_movement = usage.last_movement.isoformat() if usage and usage.last_movement else None

            # 🔥 أهم سطر: حساب القيمة السنوية
            annual_value = (annual_usage or 0) * (unit_cost or 0)

            result.append({
                "item_id": item_id,
                "code": code,
                "name": name,
                "unit_cost": unit_cost or 0,
                "on_hand": on_hand or 0,
                "annual_usage": annual_usage,
                "annual_value": annual_value,
                "movement_count": movement_count,
                "last_movement": last_movement
            })

        return response_ok(items=result)

    except Exception as e:
        return response_error(str(e), 500)
        
# ============================================================
# SIMPLE WAREHOUSE ITEMS — USING InventoryItem (THE REAL STOCK)
# ============================================================
@bp.get("/warehouse-items-simple")
@permission_required("inventory.view")
def api_warehouse_items_simple():

    try:
        warehouse_id = request.args.get("warehouse_id", type=int)
        if not warehouse_id:
            return response_error("warehouse_id مطلوب")

        # نجلب كل أصناف هذا المستودع من جدول InventoryItem
        rows = (
            db.session.query(
                InventoryItem.item_id,
                InventoryItem.on_hand,
                Item.code,
                Item.name
            )
            .join(Item, Item.id == InventoryItem.item_id)
            .filter(InventoryItem.warehouse_id == warehouse_id)
            .order_by(Item.code.asc())
            .all()
        )

        items = [
            {
                "item_id": r.item_id,
                "code": r.code,
                "name": r.name,
                "on_hand": r.on_hand or 0
            }
            for r in rows
        ]

        return response_ok(items=items)

    except Exception as e:
        return response_error(str(e), 500)

# ============================================================
# OVERVIEW — Full Dashboard API
# ============================================================
@bp.get("/overview")
@permission_required("inventory.view")
def api_overview():

    try:
        # -------------------------------------------------------
        # 1) جلب رقم المستودع
        # -------------------------------------------------------
        warehouse_id = request.args.get("warehouse_id", type=int)

        if not warehouse_id:
            return response_error("warehouse_id is required", 400)

        # -------------------------------------------------------
        # 2) جلب البيانات من الـ Service
        # -------------------------------------------------------
        summary = service.get_overview_summary(warehouse_id)

        # -------------------------------------------------------
        # 3) تجهيز الاستجابة
        # -------------------------------------------------------
        response = {
            "kpis": summary.get("kpis", {}),

            "abc": summary.get("abc", {
                "countA": 0, "countB": 0, "countC": 0,
                "valueA": 0, "valueB": 0, "valueC": 0,
                "a_percent": 0, "b_percent": 0, "c_percent": 0
            }),

            "aging": summary.get("aging", {
                "bucket_0_30": 0,
                "bucket_31_90": 0,
                "bucket_91_180": 0,
                "bucket_181_plus": 0
            }),

            "movement": summary.get("movement", {
                "dead_stock": 0,
                "slow_moving": 0,
                "fast_moving": 0
            }),

            "safety": summary.get("safety", {
                "below_safety": 0,
                "critical": 0
            }),

            "forecast": summary.get("forecast", {
                "accuracy": 0,
                "error": 0
            }),

            "top_items": summary.get("top_items", {
                "by_value": [],
                "by_movement": [],
                "by_aging": []
            }),

            "trends": summary.get("trends", {
                "months": [],
                "stock_values": []
            }),

            "insights": summary.get("insights", {
                "value_insight": "",
                "movement_insight": ""
            })
        }

        return response_ok(**response)

    except Exception as e:
        return response_error(str(e), 500)
        
# ============================================================
# ITEMS BASIC — For Smart Search in Intelligence Modules
# ============================================================
@bp.get("/items-basic")
@permission_required("inventory.view")
def api_items_basic():

    try:
        warehouse_id = request.args.get("warehouse_id")
        if not warehouse_id:
            return response_error("warehouse_id مطلوب")

        warehouse_id = int(warehouse_id)

        rows = (
            db.session.query(
                Item.id.label("item_id"),
                Item.code,
                Item.name,
                InventoryItem.on_hand
            )
            .outerjoin(
                InventoryItem,
                (InventoryItem.item_id == Item.id) &
                (InventoryItem.warehouse_id == warehouse_id)
            )
            .order_by(Item.code.asc())
            .all()
        )

        data = [{
            "item_id": item_id,
            "code": code,
            "name": name,
            "on_hand": on_hand or 0
        } for item_id, code, name, on_hand in rows]

        return response_ok(items=data)

    except Exception as e:
        return response_error(str(e), 500)
        
# ============================================================
# AUDIT — Inventory Audit & Anomaly Detection
# ============================================================
from flask import request, jsonify
from rbac.middleware.access_control import permission_required
from sqlalchemy import func

# الخدمات
from modules.inventory.services.inventory_engine.audit_service import AuditService

# الموديلات



# ============================================================
# RESPONSE HELPERS (STANDARD + FLEXIBLE)
# ============================================================
def response_ok(items=None, kpis=None, meta=None, **extra):
    """
    نسخة محسّنة:
    - تحافظ على التوافق مع الأنظمة القديمة (items/kpis/meta)
    - وتسمح بإضافة حقول جديدة مثل insights بدون كسر أي API
    """
    payload = {
        "ok": True,
        "items": items or [],
        "kpis": kpis or {},
        "meta": meta or {"count": len(items or [])}
    }

    # أي حقول إضافية (مثل insights)
    if extra:
        payload.update(extra)

    return jsonify(payload)


def response_error(msg, code=400):
    return jsonify({"ok": False, "error": msg}), code


# ============================================================
# AUDIT API
# ============================================================
@bp.get("/audit")
@permission_required("inventory.view")
def api_audit():

    try:
        warehouse_id = request.args.get("warehouse_id", type=int)
        item_id = request.args.get("item_id", type=int)

        if not warehouse_id:
            return response_error("warehouse_id is required", 400)

        # ------------------------------------------------------------
        # CORE AUDIT LOGIC
        # ------------------------------------------------------------
        service = AuditService()
        core = service.audit_inventory(warehouse_id, item_id)
        items = core["items"]

        # ------------------------------------------------------------
        # KPIs
        # ------------------------------------------------------------
        total = len(items)
        mismatched = sum(1 for i in items if i["status"] == "MISMATCH")
        matched = total - mismatched

        total_over = sum(i["difference"] for i in items if i["difference"] > 0)
        total_short = sum(abs(i["difference"]) for i in items if i["difference"] < 0)

        accuracy = (matched / total * 100) if total > 0 else 0

        kpis = {
            "total_items": total,
            "matched_items": matched,
            "mismatched_items": mismatched,
            "accuracy": round(accuracy, 2),
            "total_over": total_over,
            "total_short": total_short,
            "net_variance": total_over - total_short
        }

        # ------------------------------------------------------------
        # ANOMALIES
        # ------------------------------------------------------------
        anomalies = []

        # 1) OUT بدون IN
        out_without_in = (
            StockMovement.query
            .filter_by(warehouse_id=warehouse_id)
            .filter(StockMovement.movement_type.in_(["OUT", "ADJ_OUT", "TR_OUT"]))
            .all()
        )

        for m in out_without_in:
            total_in = (
                StockMovement.query
                .filter_by(item_id=m.item_id, warehouse_id=warehouse_id)
                .filter(StockMovement.movement_type.in_(["IN", "ADJ_IN", "TR_IN"]))
                .with_entities(func.sum(StockMovement.quantity))
                .scalar() or 0
            )

            if total_in == 0:
                anomalies.append({
                    "type": "OUT_WITHOUT_IN",
                    "item_id": m.item_id,
                    "warehouse_id": warehouse_id,
                    "quantity": m.quantity,
                    "date": m.created_at.strftime("%Y-%m-%d %H:%M:%S")
                })

        # 2) OUT أكبر من المخزون (negative balance)
        for i in items:
            if i["difference"] < 0:
                anomalies.append({
                    "type": "NEGATIVE_BALANCE",
                    "item_id": i["item_id"],
                    "warehouse_id": warehouse_id,
                    "difference": i["difference"]
                })

        # ------------------------------------------------------------
        # INSIGHTS
        # ------------------------------------------------------------
        insights = {
            "top_mismatched_items": sorted(
                [i for i in items if i["status"] == "MISMATCH"],
                key=lambda x: abs(x["difference"]),
                reverse=True
            )[:5],

            "anomaly_count": len(anomalies),
            "anomalies": anomalies
        }

        # ------------------------------------------------------------
        # FINAL RESPONSE
        # ------------------------------------------------------------
        return response_ok(items=items, kpis=kpis, insights=insights)

    except Exception as e:
        return response_error(str(e), 500)