from datetime import datetime

from flask import Blueprint, g, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from extensions import db
from modules.jobs.models.job_model import BackgroundJob


jobs_bp = Blueprint(
    "jobs",
    __name__,
    url_prefix="/jobs",
    template_folder="../templates",
)


def _tenant_id():
    return getattr(g, "current_tenant_id", None) or getattr(current_user, "tenant_id", None)


@jobs_bp.route("/")
@login_required
def index():
    tenant_id = _tenant_id()
    jobs = (
        BackgroundJob.query.filter_by(tenant_id=tenant_id)
        .order_by(BackgroundJob.created_at.desc())
        .limit(100)
        .all()
        if tenant_id
        else []
    )
    return render_template("jobs/index.html", jobs=jobs)


@jobs_bp.post("/api/enqueue")
@login_required
def enqueue():
    tenant_id = _tenant_id()
    payload = request.get_json(silent=True) or {}
    job_type = str(payload.get("job_type") or "").strip()
    if job_type not in {"stock_rebuild", "pos_daily_summary", "webhook_retry"}:
        return jsonify(error="unsupported_job_type"), 400
    job = BackgroundJob(
        tenant_id=tenant_id,
        job_type=job_type,
        payload={key: value for key, value in payload.items() if key != "job_type"},
    )
    db.session.add(job)
    db.session.commit()
    return jsonify(ok=True, job_id=job.id, status=job.status), 201
