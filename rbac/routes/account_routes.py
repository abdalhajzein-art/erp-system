from flask import Blueprint, render_template, session, redirect, request
from flask_login import login_required, current_user
from rbac.models.sessions import Session
from extensions import db
from datetime import datetime

bp = Blueprint(
    "account",
    __name__,
    url_prefix="/account",
    template_folder="../templates/account"
)

# ============================================================
# صفحة الجلسات النشطة (محسّنة)
# ============================================================
@bp.route("/sessions")
@login_required
def sessions_page():
    """
    تعرض:
    - كل الجلسات
    - الجلسة الحالية مميزة
    - الجلسات المنتهية
    - الجلسات المشبوهة
    - الجلسات التي تحتاج rotation
    """

    all_sessions = (
        Session.query
        .filter_by(user_id=current_user.id)
        .order_by(Session.login_at.desc())
        .all()
    )

    current_sid = session.get("session_id")

    return render_template(
        "account/sessions.html",
        sessions=all_sessions,
        current_session_id=current_sid
    )


# ============================================================
# إنهاء جلسة معينة (محسّنة)
# ============================================================
@bp.route("/sessions/terminate/<int:sid>")
@login_required
def terminate_session(sid):
    """
    - يمنع إنهاء جلسة مستخدم آخر
    - ينهي الجلسة بشكل نظيف
    - إذا كانت الجلسة الحالية → تسجيل خروج
    """

    s = Session.query.filter_by(id=sid, user_id=current_user.id).first()

    if not s:
        return redirect("/account/sessions")

    # إذا الجلسة منتهية مسبقًا → تجاهل
    if s.logout_at or not s.is_active:
        return redirect("/account/sessions")

    # إنهاء الجلسة
    s.mark_force_terminated(reason="Terminated by user", by="user")
    db.session.commit()

    # إذا المستخدم أنهى الجلسة الحالية → سجّل خروج
    if session.get("session_id") == sid:
        session.clear()
        return redirect("/auth/login")

    return redirect("/account/sessions")


# ============================================================
# إنهاء جميع الجلسات الأخرى (ميزة جديدة)
# ============================================================
@bp.route("/sessions/terminate_others")
@login_required
def terminate_other_sessions():
    """
    ينهي جميع الجلسات الأخرى للمستخدم
    (مفيد عند الشك بوجود جلسة مخترقة)
    """

    current_sid = session.get("session_id")

    sessions = (
        Session.query
        .filter(
            Session.user_id == current_user.id,
            Session.id != current_sid,
            Session.is_active == True
        )
        .all()
    )

    for s in sessions:
        s.mark_force_terminated(reason="User terminated other sessions", by="user")

    db.session.commit()

    return redirect("/account/sessions")