from tests.conftest import make_tenant, make_user

from extensions import db


def _employee(tenant_id, employee_code, full_name):
    from modules.hr.models.hr_models import Employee

    return Employee(
        tenant_id=tenant_id,
        employee_code=employee_code,
        full_name=full_name,
        status="active",
    )


def test_employee_actions_render_and_stay_within_current_tenant(app, db, client):
    tenant_a = make_tenant(db, name="HR Tenant A")
    tenant_b = make_tenant(db, name="HR Tenant B")
    employee_a = _employee(tenant_a.id, "EMP-A-1", "Visible Employee")
    employee_b = _employee(tenant_b.id, "EMP-B-1", "Private Employee")
    db.session.add_all([employee_a, employee_b])
    db.session.flush()
    user = make_user(
        db,
        tenant_a.id,
        username="hr_page_user",
        role_name="HR Manager",
        permissions=("hr.view", "hr.edit"),
    )
    db.session.commit()

    client.post(
        "/auth/login",
        data={"identifier": user.email, "password": "Test#12345"},
    )

    listing = client.get("/hr/employees")
    detail = client.get(f"/hr/employees/{employee_a.id}")
    edit = client.get(f"/hr/employees/{employee_a.id}/edit")

    assert listing.status_code == 200
    assert b"Visible Employee" in listing.data
    assert b"Private Employee" not in listing.data
    assert detail.status_code == 200
    assert b"Visible Employee" in detail.data
    assert edit.status_code == 200
    assert "تعديل بيانات الموظف".encode() in edit.data

    other_tenant_detail = client.get(f"/hr/employees/{employee_b.id}")
    other_tenant_edit = client.get(f"/hr/employees/{employee_b.id}/edit")
    assert other_tenant_detail.status_code == 302
    assert other_tenant_edit.status_code == 302
    assert other_tenant_detail.headers["Location"].endswith("/hr/employees")
    assert other_tenant_edit.headers["Location"].endswith("/hr/employees")
