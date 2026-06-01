from flask import Blueprint, render_template, request, redirect, flash

public_bp = Blueprint(
    "public",
    __name__,
    url_prefix=""   # مهم جداً: مسار عام بدون /users
)

# ============================
#   PUBLIC: REGISTER COMPANY
# ============================

@public_bp.route("/register-company", methods=["GET"])
def register_company_form():
    return render_template("users/create_company_public.html")


@public_bp.route("/register-company", methods=["POST"])
def register_company_submit():
    form = {
        "legal_name": request.form.get("legal_name"),
        "display_name": request.form.get("display_name"),
        "country": request.form.get("country"),
        "currency": request.form.get("currency"),
        "business_description": request.form.get("business_description"),
        "owner_email": request.form.get("owner_email"),
        "owner_password": request.form.get("owner_password"),

        # قيم افتراضية
        "entity_type": "Company",
        "tax_id": None,
        "business_path": None,
        "business_model": "Auto",
        "has_inventory": "yes",
        "has_services": "yes",
        "needs_pos": "no",
        "needs_crm": "no",
        "needs_hr": "no",
    }

    if not form["legal_name"] or not form["display_name"]:
        flash("الرجاء تعبئة الاسم القانوني والاسم التجاري.", "error")
        return redirect("/register-company")

    if not form["owner_email"] or not form["owner_password"]:
        flash("يجب إدخال بريد وكلمة سر للمالك.", "error")
        return redirect("/register-company")

    from modules.system_owner.services.system_owner_service import create_company
    tenant = create_company(form)

    flash("تم إنشاء الشركة بنجاح! يمكنك تسجيل الدخول الآن.", "success")
    return redirect("/auth/login")