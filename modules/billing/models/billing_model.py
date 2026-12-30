from datetime import datetime
from extensions import db


PLAN_PRICES = {
    "starter": 19.0,
    "growth": 49.0,
    "enterprise": 129.0,
}


class SubscriptionInvoice(db.Model):
    """فواتير اشتراك الشركات (SaaS Billing & Subscriptions)"""
    __tablename__ = "subscription_invoices"

    id = db.Column(db.Integer, primary_key=True)
    tenant_id = db.Column(db.Integer, nullable=False, index=True)

    invoice_no = db.Column(db.String(40), nullable=False, unique=True, index=True)
    plan = db.Column(db.String(40), nullable=False, default="starter")
    amount = db.Column(db.Float, nullable=False, default=0.0)
    currency = db.Column(db.String(10), nullable=False, default="USD")

    # pending | paid | overdue | cancelled
    status = db.Column(db.String(20), nullable=False, default="pending", index=True)

    period_start = db.Column(db.DateTime, default=datetime.utcnow)
    period_end = db.Column(db.DateTime, nullable=True)
    paid_at = db.Column(db.DateTime, nullable=True)

    note = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
