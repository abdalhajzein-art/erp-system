# ============================================================
#   One-Time Client Owner Invitation & Account Setup Flow
#   - Uses existing PasswordResetToken (single-use, DB-backed)
#   - System Owner generates a 48h setup link; client sets own password
#   - Zero plaintext passwords ever stored in cookies or shared by chat
# ============================================================

from flask import Blueprint, jsonify, redirect, render_template, request, url_for, flash
from flask_login import login_required

from extensions import db
from modules.billing.entitlements import apply_plan
from modules.tenants.models.tenant_model import Tenant
from rbac.models.password_reset_token import PasswordResetToken
from modules.system_owner.routes.system_owner_routes import (
    system_owner_required,
    ensure_company_owner_user,
)

invite_bp = Blueprint("tenant_invite", __name__)


@invite_bp.route("/system-owner/companies/<int:tenant_id>/invite-owner", methods=["POST"])
@login_required
@system_owner_required
def generate_owner_invite(tenant_id):
    tenant = Tenant.query.get_or_404(tenant_id)
    owner = ensure_company_owner_user(tenant)

    token = PasswordResetToken.generate_token(owner.id)
    rec = PasswordResetToken.query.filter_by(token=token).first()
    if rec:
        rec.rotate(minutes=48 * 60)  # 48 ساعة لتفعيل حساب العميل

    invite_url = url_for("tenant_invite.setup_account", token=token, _external=True)
    return jsonify({
        "ok": True,
        "company": tenant.display_name or tenant.legal_name,
        "email": owner.email,
        "invite_url": invite_url,
        "expires_hours": 48,
    })


@invite_bp.route("/system-owner/companies/<int:tenant_id>/saas-settings", methods=["POST"])
@login_required
@system_owner_required
def update_saas_settings(tenant_id):
    tenant = Tenant.query.get_or_404(tenant_id)
    data = request.get_json(silent=True) or request.form or {}

    allowed_status = {"trial", "active", "suspended"}
    allowed_plans = {"starter", "growth", "enterprise"}
    allowed_tiers = {"micro", "smb", "enterprise"}

    status = str(data.get("status", tenant.status or "active")).strip().lower()
    if status in allowed_status:
        tenant.status = status

    plan = str(data.get("plan", tenant.plan or "starter")).strip().lower()
    if plan in allowed_plans:
        if tenant.plan != plan:
            apply_plan(tenant, plan)

    tier = str(data.get("complexity_tier", tenant.complexity_tier or "smb")).strip().lower()
    if tier in allowed_tiers:
        tenant.complexity_tier = tier

    max_users = data.get("max_users")
    if max_users not in (None, ""):
        try:
            tenant.max_users = max(1, int(max_users))
        except (TypeError, ValueError):
            pass

    if "active_modules" in data:
        mods = data.get("active_modules")
        if isinstance(mods, list):
            tenant.active_modules = [str(m).strip() for m in mods if str(m).strip()]
        elif mods in (None, "", "all"):
            tenant.active_modules = None

    db.session.commit()

    return jsonify({
        "ok": True,
        "tenant_id": tenant.id,
        "status": tenant.status,
        "plan": tenant.plan,
        "complexity_tier": tenant.complexity_tier,
        "max_users": tenant.max_users,
        "active_modules": tenant.active_modules,
    })


@invite_bp.route("/setup-account/<token>", methods=["GET", "POST"])
def setup_account(token):
    rec = PasswordResetToken.query.filter_by(token=token).first()
    if not rec or not rec.is_valid():
        return render_template(
            "system_owner/setup_account.html",
            valid=False,
            error="رابط التفعيل غير صالح أو منتهي الصلاحية. اطلب رابطاً جديداً من مدير المنصة.",
        ), 400

    user = rec.user
    tenant = db.session.get(Tenant, user.tenant_id) if user.tenant_id else None

    if request.method == "POST":
        password = (request.form.get("password") or "").strip()
        confirm = (request.form.get("password_confirm") or "").strip()

        if len(password) < 8:
            return render_template(
                "system_owner/setup_account.html",
                valid=True,
                token=token,
                user=user,
                tenant=tenant,
                error="يجب أن تتكون كلمة المرور من 8 أحرف على الأقل.",
            ), 400

        if password != confirm:
            return render_template(
                "system_owner/setup_account.html",
                valid=True,
                token=token,
                user=user,
                tenant=tenant,
                error="كلمتا المرور غير متطابقتين.",
            ), 400

        user.set_password(password)
        rec.mark_used()
        flash("تم تفعيل حسابك وتعيين كلمة المرور بنجاح. يمكنك تسجيل الدخول الآن.", "success")
        return redirect(url_for("auth.login"))

    return render_template(
        "system_owner/setup_account.html",
        valid=True,
        token=token,
        user=user,
        tenant=tenant,
        error=None,
    )
