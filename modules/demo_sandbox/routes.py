# -*- coding: utf-8 -*-
"""مسارات العرض التفاعلي (المرحلة 6):

  GET  /demo/sectors   → بطاقات القطاعات (JSON)
  POST /auth/demo      → إنشاء/تدوير شركة عرض بالقطاع المختار وتسجيل الدخول إليها
  POST /demo/reset     → إعادة ضبط بيانات شركة العرض الحالية

العزل: شركة العرض شركة عادية تخضع لكل قواعد العزل؛ الجلسة تحمل `demo_sandbox`
ويمنع `enforce_sandbox_limits` المسارات غير المناسبة للعرض (الفوترة، مفاتيح API،
مالك النظام، تغيير كلمة المرور، إنشاء مستخدمين…).
"""
from flask import Blueprint, current_app, g, jsonify, redirect, render_template, request, session
from flask_login import current_user, login_required, logout_user

from extensions import db
from modules.demo_sandbox import services

bp = Blueprint("demo_sandbox", __name__)

# بادئات مسارات ممنوعة في جلسة العرض (كل الطرق) — لا معنى لها لزائر يجرّب النظام
BLOCKED_PREFIXES = (
    "/system-owner/", "/billing/", "/api/v1/", "/setup-account", "/register-company",
    "/settings/api-keys", "/settings/webhooks", "/settings/api/export-company-data",
    "/settings/security", "/profile/password",
)
# مسارات قراءتها مسموحة لكن الكتابة عليها ممنوعة (إنشاء مستخدمين/أدوار أو حذف شركة)
WRITE_BLOCKED_PREFIXES = ("/users", "/roles", "/permissions", "/userroles", "/rolepermissions", "/tenants")


def is_blocked_for_sandbox() -> bool:
    """هل الطلب الحالي خارج نطاق العرض؟ يستدعى فقط حين الجلسة جلسة عرض سارية."""
    path = request.path
    if any(path == p.rstrip("/") or path.startswith(p) for p in BLOCKED_PREFIXES):
        return True
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        if any(path == p or path.startswith(p + "/") for p in WRITE_BLOCKED_PREFIXES):
            return True
    return False


def init_app(app):
    """يسجّل حارس جلسات العرض ومُعالِجات سياق القوالب (بطاقات القطاعات، شريط الجلسة)."""
    from modules.demo_sandbox.services import SESSION_KEY, SECTORS, session_sandbox

    @app.context_processor
    def inject_demo_sandbox():
        enabled = services.sandbox_enabled()
        return {
            "demo_sectors": services.sector_choices() if enabled else [],
            "demo_ttl_hours": services.ttl_hours() if enabled else 0,
            "demo_session": session_sandbox,
            "demo_sector_name": lambda code: (SECTORS.get(code) or {}).get("name_ar", code or ""),
        }

    @app.before_request
    def enforce_sandbox_limits():
        if not session.get(SESSION_KEY) or getattr(g, "is_system_owner", False):
            return None
        # سياق المستأجر من g إن حُدِّد، وإلا من الحساب (الحارس قد يعمل قبل load_tenant_context)
        tid = g.get("current_tenant_id", None)
        if tid is None and current_user.is_authenticated:
            tid = getattr(current_user, "tenant_id", None)
        g.current_tenant_id = tid
        if tid != session[SESSION_KEY].get("tenant_id"):
            return None          # جلسة عادية لعام أعلن فيه العرض سابقًا
        if session_sandbox() is None:
            # انتهت مدة العرض: إنهاء الجلسة بلطف
            sid = session.get("session_id")
            if sid:
                from rbac.models.sessions import Session

                row = db.session.get(Session, sid)
                if row and not row.logout_at:
                    row.mark_logout(by="system")
                    db.session.commit()
            session.clear()
            logout_user()
            return redirect("/auth/login?demo=expired")
        if is_blocked_for_sandbox():
            if request.accept_mimetypes.best == "application/json" or path_is_api(request.path):
                return jsonify({"ok": False, "error": "هذا الإجراء غير متاح في جلسة العرض التجريبي"}), 403
            return render_template("demo_sandbox/blocked.html"), 403
        return None


def path_is_api(path):
    return path.startswith("/api/") or path.startswith("/items/api/") or path.endswith("/api")


@bp.get("/demo/sectors")
def api_sectors():
    if not services.sandbox_enabled():
        return jsonify({"ok": False, "enabled": False, "sectors": []}), 404
    return jsonify({"ok": True, "enabled": True, "sectors": services.sector_choices(),
                    "ttl_hours": services.ttl_hours()})


@bp.post("/auth/demo")
def demo_login():
    if not services.sandbox_enabled():
        return render_template("auth/login.html", error="العرض التجريبي غير مفعّل على هذا الخادم"), 404
    sector = (request.form.get("sector") or "").strip().lower()
    if not sector and request.is_json:
        sector = str((request.get_json(silent=True) or {}).get("sector") or "").strip().lower()
    if sector not in services.SECTORS:
        return render_template("auth/login.html", error="قطاع غير معروف"), 400

    try:
        tenant, user = services.start_sandbox(sector)
        db.session.commit()
    except Exception as exc:
        db.session.rollback()
        current_app.logger.exception("[demo-sandbox] start failed")
        return render_template("auth/login.html", error="تعذر تجهيز العرض التجريبي حاليًا، حاول مرة أخرى"), 500

    from rbac.routes.auth_routes import _complete_login

    response = _complete_login(user)
    services.mark_session(tenant)
    return response


@bp.post("/demo/reset")
@login_required
def demo_reset():
    meta = services.session_sandbox()
    if meta is None:
        return jsonify({"ok": False, "error": "ليست جلسة عرض"}), 400
    try:
        services.reset_sandbox(meta["tenant_id"])
        db.session.commit()
    except ValueError as exc:
        db.session.rollback()
        return jsonify({"ok": False, "error": str(exc)}), 400
    except Exception:
        db.session.rollback()
        current_app.logger.exception("[demo-sandbox] reset failed")
        return jsonify({"ok": False, "error": "تعذر إعادة الضبط"}), 500
    from modules.tenants.models.tenant_model import Tenant

    tenant = db.session.get(Tenant, int(meta["tenant_id"]))
    services.mark_session(tenant)
    return jsonify({"ok": True, "expires_at": services.sandbox_meta(tenant).get("expires_at")})
