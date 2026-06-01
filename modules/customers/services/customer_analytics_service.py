from datetime import datetime, timedelta
from extensions import db
from modules.customers.models.customers_model import Customer
from modules.customers.models.customer_timeline_model import CustomerTimeline
from modules.sales_orders.models.sales_orders_model import SalesOrder


def build_customer_analytics(customer_id: int, tenant_id: int):
    # ------------------------------------------------------------
    # 1) بيانات العميل الأساسية
    # ------------------------------------------------------------
    customer: Customer = Customer.query.filter_by(
        id=customer_id,
        tenant_id=tenant_id
    ).first()

    if not customer:
        return {"ok": False, "error": "customer_not_found"}

    now = datetime.utcnow()

    # ------------------------------------------------------------
    # 2) مبيعات العميل (Sales Intelligence)
    # ------------------------------------------------------------
    orders = SalesOrder.query.filter_by(
        customer_id=customer_id,
        tenant_id=tenant_id
    ).all()

    orders_count = len(orders)
    total_sales = sum(o.total_amount or 0 for o in orders)

    last_order = None
    if orders:
        last_order = max(orders, key=lambda o: o.order_date or o.created_at)

    avg_order = total_sales / orders_count if orders_count else 0

    # آخر 30 يوم
    last_30_orders = [
        o for o in orders
        if (o.order_date or o.created_at)
        and (now - (o.order_date or o.created_at)).days <= 30
    ]
    last_30_total = sum(o.total_amount or 0 for o in last_30_orders)
    last_30_count = len(last_30_orders)

    # ------------------------------------------------------------
    # 3) تواصل العميل (Engagement Intelligence)
    # ------------------------------------------------------------
    timeline_items = CustomerTimeline.query.filter_by(
        customer_id=customer_id,
        tenant_id=tenant_id
    ).order_by(CustomerTimeline.created_at.desc()).all()

    timeline_count = len(timeline_items)
    last_contact = timeline_items[0] if timeline_items else None

    # آخر 30 يوم تواصل
    last_30_contacts = [
        t for t in timeline_items
        if t.created_at and (now - t.created_at).days <= 30
    ]
    last_30_contacts_count = len(last_30_contacts)

    # ------------------------------------------------------------
    # 4) Scores (0–100)
    # ------------------------------------------------------------

    # Sales Score
    sales_score = 0
    if total_sales > 0:
        sales_score = min(100, int(total_sales / 1000))

    # Engagement Score
    engagement_score = 0
    if timeline_count > 0:
        engagement_score = min(100, timeline_count * 10)

    # Recent Activity
    recent_sales_score = min(100, int(last_30_total / 500)) if last_30_total else 0
    recent_contacts_score = min(100, last_30_contacts_count * 20) if last_30_contacts_count else 0

    # Health Score (مزيج)
    health_score = int(
        0.4 * sales_score +
        0.2 * engagement_score +
        0.2 * recent_sales_score +
        0.2 * recent_contacts_score
    )

    # ------------------------------------------------------------
    # 5) مؤشرات المخاطر (Risk Indicators)
    # ------------------------------------------------------------
    risks = []

    if last_contact:
        days_since_contact = (now - last_contact.created_at).days
        if days_since_contact > 30:
            risks.append(f"لا يوجد تواصل منذ {days_since_contact} يوم")

    if last_order:
        days_since_order = (now - (last_order.order_date or last_order.created_at)).days
        if days_since_order > 60:
            risks.append(f"لا يوجد طلبات منذ {days_since_order} يوم")

    if health_score < 40:
        risks.append("مؤشر الصحة منخفض")

    if total_sales == 0:
        risks.append("لا يوجد مبيعات مسجلة")

    # ------------------------------------------------------------
    # 6) مؤشرات الفرص (Opportunity Indicators)
    # ------------------------------------------------------------
    opportunities = []

    if last_30_contacts_count >= 3:
        opportunities.append("العميل تواصل عدة مرات خلال آخر 30 يوم")

    if last_30_total > 0 and last_30_total > avg_order:
        opportunities.append("ارتفاع في قيمة الطلبات الأخيرة")

    if engagement_score > 50:
        opportunities.append("مستوى تفاعل جيد")

    # ------------------------------------------------------------
    # 7) بناء الرد النهائي
    # ------------------------------------------------------------
    return {
        "ok": True,
        "customer_id": customer_id,

        "profile": {
            "name": customer.name,
            "grade": customer.grade,
            "status": customer.status,
            "tags": customer.tags or "",
            "created_at": customer.created_at.strftime("%Y-%m-%d %H:%M") if customer.created_at else "",
        },

        "sales": {
            "total_sales": total_sales,
            "orders_count": orders_count,
            "avg_order": avg_order,
            "last_order": {
                "id": last_order.id,
                "date": (last_order.order_date or last_order.created_at).strftime("%Y-%m-%d %H:%M")
            } if last_order else None,
            "last_30_total": last_30_total,
            "last_30_count": last_30_count,
        },

        "engagement": {
            "timeline_count": timeline_count,
            "last_contact": {
                "id": last_contact.id,
                "title": last_contact.title,
                "text": last_contact.text,
                "created_at": last_contact.created_at.strftime("%Y-%m-%d %H:%M")
            } if last_contact else None,
            "last_30_contacts_count": last_30_contacts_count,
        },

        "scores": {
            "sales_score": sales_score,
            "engagement_score": engagement_score,
            "recent_sales_score": recent_sales_score,
            "recent_contacts_score": recent_contacts_score,
            "health_score": health_score,
        },

        "risks": risks,
        "opportunities": opportunities,
    }