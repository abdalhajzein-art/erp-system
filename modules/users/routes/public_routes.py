from flask import Blueprint, render_template, request, jsonify, redirect, flash, session, current_app
from flask_login import login_user  # محرك إدارة الجلسات والدخول المباشر
from extensions import db

# استيراد محرك الـ DNA والـ KG المركزي والـ Models
from modules.system_owner.services.system_owner_service import (
    company_builder_step,
    company_builder_finalize
)
from rbac.models.users import User 

public_bp = Blueprint(
    "public",
    __name__,
    url_prefix=""   # مسار عام مباشر
)

# ==========================================
#  1. عرض صفحة بناء وتأسيس الشركة للعميل
# ==========================================
@public_bp.route("/register-company", methods=["GET"])
def register_company_form():
    return render_template("users/create_company_public.html")


# ==========================================
#  2. تمرير خطوات بناء الـ DNA لمحرك الـ KG حياً
# ==========================================
@public_bp.route("/api/public/company_builder/step", methods=["POST"])
def public_builder_step():
    payload = request.get_json() or {}
    
    # التمرير الفوري للدالة المركزية لتقرأ من sector_index والـ ملفات الـ KG
    response = company_builder_step(payload)
    return response


# ==========================================
#  3. الإطلاق النهائي للشركة والدخول التلقائي
# ==========================================
@public_bp.route("/api/public/company_builder/finalize", methods=["POST"])
def public_builder_finalize():
    state = request.get_json() or {}

    # ملاحظة أمنية: لا نخزن كلمة السر في الجلسة (كوكي Flask الجلسي موقّع
    # لكن محتواه قابل للقراءة من المتصفح) — المحرك يقرأها من الـ state مباشرة.

    try:
        # 1. استدعاء المحرك لتأسيس الشركة وحساب المالك في قاعدة البيانات
        result = company_builder_finalize(state)

        # التوحيد: المحرك قد يرجع Response أو (Response, status)
        if isinstance(result, tuple):
            response, status = result[0], result[1]
        else:
            response, status = result, 200

        res_data = response.get_json() or {}

        if res_data.get("success"):
            # 2. محرك الدخول التلقائي الفوري (Auto-Login)
            owner_email = (state.get("owner_email") or "").strip().lower()
            user = User.query.filter_by(email=owner_email).first()

            if user:
                # حقن المستخدم في الجلسة مباشرة
                login_user(user)

                # 🔧 تكافؤ كامل مع /auth/login: بدون هذه المفاتيح يبقى
                # سياق المستأجر فارغاً وتنكسر الوحدات المعتمدة على
                # current_tenant_id (أوامر البيع، المصاريف، ...)
                session["tenant_id"] = user.tenant_id
                session["current_tenant_id"] = user.tenant_id
                session["user_id"] = user.id
                session.modified = True

                from datetime import datetime, timedelta
                import uuid
                from rbac.models.sessions import Session as LoginSession
                device_token = str(uuid.uuid4())
                new_session = LoginSession(
                    user_id=user.id,
                    tenant_id=user.tenant_id,
                    ip_address=request.remote_addr,
                    user_agent=request.headers.get("User-Agent"),
                    device_token=device_token,
                    session_type="web",
                    login_at=datetime.utcnow(),
                    last_activity_at=datetime.utcnow(),
                    last_rotation_at=datetime.utcnow(),
                    expires_at=datetime.utcnow() + timedelta(days=7),
                )
                new_session.update_fingerprint()
                db.session.add(new_session)
                db.session.commit()

                session["session_id"] = new_session.id
                session["device_token"] = device_token

                flash(f"أهلاً بك! تم تأسيس منشأتك {state.get('display_name')} وتوليد بيئتها الرقمية بنجاح. ⚡", "success")

                # إرجاع رابط التوجيه المباشر للـ Dashboard بدلاً من الـ Login
                return jsonify({
                    "success": True,
                    "redirect_url": "/dashboard/"
                })

        return response, status

    except Exception as e:
        # تسجيل الخطأ الحقيقي داخلياً دون تسريبه للعامة
        current_app.logger.exception("فشل تأسيس الكيان")
        return jsonify({
            "success": False,
            "message": "حدث خطأ غير متوقع أثناء التأسيس — يرجى المحاولة مرة أخرى"
        }), 500
