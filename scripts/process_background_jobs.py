"""Process database-backed background jobs."""
from datetime import datetime

from app import create_app
from extensions import db
from modules.jobs.models.job_model import BackgroundJob
from modules.pos.models.pos_model import PosSale


app = create_app()
with app.app_context():
    jobs = (
        BackgroundJob.query.filter_by(status="queued")
        .order_by(BackgroundJob.created_at.asc())
        .limit(100)
        .all()
    )
    processed = 0
    for job in jobs:
        job.status = "running"
        job.attempts += 1
        job.started_at = datetime.utcnow()
        try:
            if job.job_type == "pos_daily_summary":
                today = datetime.utcnow().date()
                sales = PosSale.query.filter_by(tenant_id=job.tenant_id).all()
                todays = [s for s in sales if s.created_at and s.created_at.date() == today]
                job.result = {
                    "count": len(todays),
                    "total": round(sum(float(s.total or 0) for s in todays), 2),
                }
            elif job.job_type == "stock_rebuild":
                job.result = {"tenant_id": job.tenant_id, "status": "stock_check_queued"}
            elif job.job_type == "webhook_retry":
                from modules.api_access.services.webhooks_service import deliver_webhook
                from modules.api_access.models.webhook_model import WebhookDelivery
                pending = (
                    WebhookDelivery.query.filter_by(
                        tenant_id=job.tenant_id,
                        status="retrying",
                    )
                    .limit(50)
                    .all()
                )
                delivered = sum(1 for delivery in pending if deliver_webhook(delivery))
                job.result = {"retried": len(pending), "delivered": delivered}
            else:
                raise ValueError("unsupported_job_type")
            job.status = "completed"
            job.completed_at = datetime.utcnow()
            job.error = None
        except Exception as exc:
            job.status = "failed"
            job.error = str(exc)[:500]
            job.completed_at = datetime.utcnow()
        processed += 1
    db.session.commit()
    print(f"processed={processed}")
