from datetime import datetime

from flask import Blueprint, flash, g, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from extensions import db
from modules.projects.models.project_model import Project, ProjectTask


projects_bp = Blueprint(
    "projects",
    __name__,
    url_prefix="/projects",
    template_folder="../templates",
)


def _tenant_id():
    return getattr(g, "current_tenant_id", None) or getattr(current_user, "tenant_id", None)


@projects_bp.route("/")
@login_required
def index():
    tenant_id = _tenant_id()
    projects = (
        Project.query.filter_by(tenant_id=tenant_id).order_by(Project.created_at.desc()).all()
        if tenant_id else []
    )
    tasks = (
        ProjectTask.query.filter_by(tenant_id=tenant_id).order_by(ProjectTask.created_at.desc()).limit(100).all()
        if tenant_id else []
    )
    return render_template("projects/index.html", projects=projects, tasks=tasks)


@projects_bp.post("/create")
@login_required
def create_project():
    tenant_id = _tenant_id()
    name = (request.form.get("name") or "").strip()
    code = (request.form.get("code") or "").strip().upper()
    if not tenant_id or not name or not code:
        flash("بيانات المشروع غير صالحة.", "error")
        return redirect(url_for("projects.index"))
    if Project.query.filter_by(tenant_id=tenant_id, code=code).first():
        flash("رمز المشروع مستخدم بالفعل.", "error")
        return redirect(url_for("projects.index"))
    project = Project(
        tenant_id=tenant_id,
        name=name,
        code=code[:40],
        description=(request.form.get("description") or "").strip() or None,
    )
    db.session.add(project)
    db.session.commit()
    flash("تم إنشاء المشروع.", "success")
    return redirect(url_for("projects.index"))


@projects_bp.post("/<int:project_id>/tasks")
@login_required
def create_task(project_id):
    tenant_id = _tenant_id()
    project = Project.query.filter_by(id=project_id, tenant_id=tenant_id).first_or_404()
    name = (request.form.get("name") or "").strip()
    if not name:
        flash("اسم المهمة مطلوب.", "error")
        return redirect(url_for("projects.index"))
    task = ProjectTask(
        tenant_id=tenant_id,
        project_id=project.id,
        name=name,
    )
    db.session.add(task)
    db.session.commit()
    flash("تمت إضافة المهمة.", "success")
    return redirect(url_for("projects.index"))
