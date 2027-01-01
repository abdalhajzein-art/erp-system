"""Generate and expire subscription invoices without duplicate periods."""
from datetime import datetime, timedelta

from app import create_app
from extensions import db
from modules.billing.models.billing_model import PLAN_PRICES, SubscriptionInvoice
from modules.tenants.models.tenant_model import Tenant


app = create_app()
with app.app_context():
    now = datetime.utcnow()
    generated = 0
    overdue = 0

    for tenant in Tenant.query.filter_by(status="active").all():
        plan = (tenant.plan or "starter").lower()
        amount = PLAN_PRICES.get(plan, PLAN_PRICES["starter"])

        latest = (
            SubscriptionInvoice.query.filter_by(tenant_id=tenant.id)
            .order_by(SubscriptionInvoice.period_end.desc())
            .first()
        )
        period_start = latest.period_end if latest and latest.period_end else now
        if latest and latest.status in {"pending", "paid"} and latest.period_end and latest.period_end > now:
            continue

        existing = SubscriptionInvoice.query.filter_by(
            tenant_id=tenant.id,
            period_start=period_start,
            status="pending",
        ).first()
        if existing:
            continue

        period_end = period_start + timedelta(days=30)
        invoice_no = f"INV-{tenant.id}-{period_end.strftime('%Y%m')}-{tenant.id:04d}"
        db.session.add(SubscriptionInvoice(
            tenant_id=tenant.id,
            invoice_no=invoice_no,
            plan=plan,
            amount=round(amount, 2),
            currency="USD",
            status="pending",
            period_start=period_start,
            period_end=period_end,
            note=f"اشتراك شهري — باقة {plan}",
        ))
        generated += 1

    pending = SubscriptionInvoice.query.filter_by(status="pending").all()
    for invoice in pending:
        if invoice.period_end and invoice.period_end < now:
            invoice.status = "overdue"
            overdue += 1

    db.session.commit()
    print(f"generated={generated} overdue={overdue}")
