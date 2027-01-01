from conftest import make_tenant, make_user
from modules.billing.models.billing_model import PaymentIntent, SubscriptionInvoice
from modules.projects.models.project_model import Project, ProjectTask


def test_project_creation_and_task_tenant_scope(client, db):
    tenant = make_tenant(db, name="Project tenant")
    user = make_user(db, tenant.id, username="project-user")
    client.post(
        "/auth/login",
        data={"identifier": user.email, "password": "Test#12345"},
    )

    created = client.post(
        "/projects/create",
        data={"name": "Digital Expansion", "code": "DX-01", "description": "Test"},
    )
    assert created.status_code == 302
    project = Project.query.filter_by(tenant_id=tenant.id).one()
    assert project.code == "DX-01"

    added = client.post(
        f"/projects/{project.id}/tasks",
        data={"name": "Prepare deployment"},
    )
    assert added.status_code == 302
    task = ProjectTask.query.filter_by(tenant_id=tenant.id).one()
    assert task.project_id == project.id


def test_subscription_creates_payment_intent(client, db):
    tenant = make_tenant(db, name="Payment tenant")
    user = make_user(db, tenant.id, username="billing-user")
    invoice = SubscriptionInvoice(
        tenant_id=tenant.id,
        invoice_no="INV-PAY-001",
        plan="growth",
        amount=49,
        currency="USD",
        status="pending",
    )
    db.session.add(invoice)
    db.session.commit()
    client.post(
        "/auth/login",
        data={"identifier": user.email, "password": "Test#12345"},
    )

    response = client.post(
        f"/billing/payment-intent/{invoice.id}",
        data={"provider": "bank_transfer"},
    )
    assert response.status_code == 302
    intent = PaymentIntent.query.filter_by(
        tenant_id=tenant.id,
        invoice_id=invoice.id,
    ).one()
    assert intent.provider == "bank_transfer"
    assert intent.status == "pending"
