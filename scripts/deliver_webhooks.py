"""Send pending/retrying webhook deliveries.

Run periodically, for example every minute:
  python scripts/deliver_webhooks.py
"""
from datetime import datetime

from app import create_app
from extensions import db
from sqlalchemy import or_
from modules.api_access.models.webhook_model import WebhookDelivery
from modules.api_access.services.webhooks_service import deliver_webhook


app = create_app()
with app.app_context():
    now = datetime.utcnow()
    deliveries = (
        WebhookDelivery.query.filter(
            WebhookDelivery.status.in_(["pending", "retrying"]),
        )
        .filter(
            or_(
                WebhookDelivery.next_retry_at.is_(None),
                WebhookDelivery.next_retry_at <= now,
            )
        )
        .order_by(WebhookDelivery.created_at.asc())
        .limit(100)
        .all()
    )
    processed = 0
    delivered = 0
    for delivery in deliveries:
        processed += 1
        delivered += 1 if deliver_webhook(delivery, now) else 0
    print(f"processed={processed} delivered={delivered}")
