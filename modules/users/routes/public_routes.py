from flask import Blueprint, render_template, request, jsonify, redirect, flash, session
from flask_login import login_user  # محرك إدارة الجلسات والدخول المباشر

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
    
    # حماية وتأمين الجلسة المؤقتة التي يتوقعها محرك السيستم أونر
    session["temp_owner_name"] = state.get("display_name", "مالك الشركة")
    session["temp_owner_email"] = state.get("owner_email")
    session["temp_owner_password"] = state.get("owner_password")
    
    try:
        # 1. استدعاء المحرك لتأسيس الشركة وحساب المالك في قاعدة البيانات
        response = company_builder_finalize(state)
        res_data = response.get_json() or {}
        
        if res_data.get("success"):
            # 2. محرك الدخول التلقائي الفوري (Auto-Login)
            owner_email = state.get("owner_email")
            user = User.query.filter_by(email=owner_email).first()
            
            if user:
                # حقن المستخدم في الجلسة مباشرة
                login_user(user)
                
                flash(f"أهلاً بك! تم تأسيس منشأتك {state.get('display_name')} وتوليد بيئتها الرقمية بنجاح. ⚡", "success")
                
                # إرجاع رابط التوجيه المباشر للـ Dashboard بدلاً من الـ Login
                return jsonify({
                    "success": True,
                    "redirect_url": "/dashboard"
                })
        
        return response
        
    except Exception as e:
        return jsonify({
            "success": False, 
            "message": f"فشل تأسيس الكيان ودخول النظام: {str(e)}"
        }), 500
