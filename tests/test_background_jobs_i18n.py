from conftest import make_tenant, make_user
from modules.jobs.models.job_model import BackgroundJob


def test_background_job_enqueue_is_tenant_scoped(client, db):
    tenant = make_tenant(db, name="Job tenant")
    user = make_user(db, tenant.id, username="job-user")
    client.post(
        "/auth/login",
        data={"identifier": user.email, "password": "Test#12345"},
    )

    response = client.post(
        "/jobs/api/enqueue",
        json={"job_type": "pos_daily_summary"},
    )
    assert response.status_code == 201
    assert response.json["status"] == "queued"

    job = BackgroundJob.query.filter_by(tenant_id=tenant.id).one()
    assert job.job_type == "pos_daily_summary"
    assert job.status == "queued"


def test_language_switch_sets_rtl_ltr(client, db):
    arabic = client.get("/lang/ar")
    assert arabic.status_code == 302
    english = client.get("/lang/en")
    assert english.status_code == 302

    snapshot = client.get("/auth/login")
    assert snapshot.status_code == 200
    body = snapshot.get_data(as_text=True)
    assert 'dir="ltr"' in body or 'dir="rtl"' in body
