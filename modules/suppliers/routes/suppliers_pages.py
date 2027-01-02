import json
from flask import Blueprint, render_template, request, redirect, url_for, flash, g, session
from flask_login import current_user
from flask_login import login_required
from rbac.middleware.access_control import permission_required

from modules.suppliers.services.suppliers_service import (
    list_suppliers,
    get_supplier,
    create_supplier,
    update_supplier,
    delete_supplier,
    get_suppliers_report,
    get_supplier_stats,
    get_supplier_last_orders,
)

bp = Blueprint(
    "suppliers",
    __name__,
    url_prefix="/suppliers",
    template_folder="../templates/suppliers",
    static_folder="../static/suppliers",
    static_url_path="/static/suppliers"
)

# ============================================================
# صفحات العرض الأساسية
# ============================================================

@bp.get("/")
@login_required
@permission_required("suppliers.view")
def index():
    suppliers = list_suppliers()
    from modules.tenants.models.tenant_model import Tenant
    tenant = Tenant.get_current()
    settings = tenant.get_settings() if tenant else {}
    tenant_profile_json = json.dumps(settings, ensure_ascii=False)
    supp_kpis = {"total": 0, "active": 0, "archived": 0, "orders": 0}
    try:
        from modules.suppliers.models.suppliers_model import Supplier
        tid = getattr(g, "current_tenant_id", None) or session.get("current_tenant_id") or getattr(current_user, "tenant_id", None)
        if tid is not None:
            all_s = Supplier.query.filter_by(tenant_id=int(tid)).all()
            supp_kpis["total"] = len(all_s)
            supp_kpis["archived"] = sum(1 for s in all_s if getattr(s, "is_archived", False))
            supp_kpis["active"] = supp_kpis["total"] - supp_kpis["archived"]
            try:
                from modules.purchase_orders.models.purchase_order_model import PurchaseOrder
                supp_kpis["orders"] = PurchaseOrder.query.filter_by(tenant_id=int(tid)).count()
            except Exception:
                pass
    except Exception:
        pass
    return render_template("suppliers/index.html", suppliers=suppliers, tenant_profile_json=tenant_profile_json, supp_kpis=supp_kpis)


@bp.get("/view/<int:supplier_id>")
@login_required
@permission_required("suppliers.view")
def view(supplier_id):
    supplier = get_supplier(supplier_id)
    return render_template("suppliers/view.html", supplier=supplier)


# ============================================================
# TEMPLATE لمودال التفاصيل
# ============================================================

@bp.get("/details-modal-template")
@login_required
@permission_required("suppliers.view")
def suppliers_details_modal_template():
    return render_template("suppliers/suppliers_details_modal.html")


# ============================================================
# إضافة مورد
# ============================================================

@bp.route("/add", methods=["GET", "POST"])
@login_required
@permission_required("suppliers.add")
def add():
    if request.method == "POST":
        data = {
            "name": request.form.get("name"),
            "company": request.form.get("company"),
            "phone": request.form.get("phone"),
            "email": request.form.get("email"),
            "address": request.form.get("address"),
            "tax_number": request.form.get("tax_number"),
            "notes": request.form.get("notes"),
        }

        try:
            create_supplier(data)
            flash("تم إضافة المورد بنجاح", "success")
            return redirect(url_for("suppliers.index"))
        except Exception:
            flash("اسم المورد مطلوب", "error")
            return redirect(url_for("suppliers.index"))

    # صفحة الإضافة أصبحت مودالاً ديناميكياً داخل الفهرس — أعِد التوجيه بدل قالب محذوف (خطأ 500)
    return redirect(url_for("suppliers.index"))


# ============================================================
# تعديل مورد
# ============================================================

@bp.get("/edit/<int:supplier_id>")
@login_required
@permission_required("suppliers.edit")
def edit(supplier_id):
    # التحرير يتم عبر مودال التعديل في صفحة الفهرس
    return redirect(url_for("suppliers.index"))


@bp.post("/update/<int:supplier_id>")
@login_required
@permission_required("suppliers.edit")
def update_supplier_route(supplier_id):
    data = {
        "name": request.form.get("name"),
        "company": request.form.get("company"),
        "phone": request.form.get("phone"),
        "email": request.form.get("email"),
        "address": request.form.get("address"),
        "tax_number": request.form.get("tax_number"),
        "notes": request.form.get("notes"),
    }

    try:
        update_supplier(supplier_id, data)
        flash("تم تحديث بيانات المورد", "success")
        return redirect(url_for("suppliers.index"))
    except Exception:
        flash("اسم المورد مطلوب", "error")
        return redirect(url_for("suppliers.edit", supplier_id=supplier_id))


# ============================================================
# حذف مورد (أرشفة)
# ============================================================

@bp.post("/delete/<int:supplier_id>")
@login_required
@permission_required("suppliers.delete")
def delete_supplier_route(supplier_id):
    try:
        delete_supplier(supplier_id)
        flash("تم حذف المورد", "success")
    except Exception:
        flash("حدث خطأ أثناء الحذف", "error")

    return redirect(url_for("suppliers.index"))


# ============================================================
# صفحة تقرير الموردين
# ============================================================

@bp.get("/report")
@login_required
@permission_required("suppliers.view")
def suppliers_report_page():

    name = request.args.get("name")
    company = request.args.get("company")
    phone = request.args.get("phone")

    filters = {
        "name": name or None,
        "company": company or None,
        "phone": phone or None,
    }

    report = get_suppliers_report(filters)

    return render_template(
        "suppliers/report.html",
        report=report,
        selected_name=name,
        selected_company=company,
        selected_phone=phone,
    )


@bp.get("/report-data")
@login_required
@permission_required("suppliers.view")
def suppliers_report_data():
    """المرحلة 6: بيانات تقرير الموردين JSON (كان الملف يطلب مسارًا غير موجود)."""
    term = request.args.get("name") or request.args.get("company") or request.args.get("phone") or request.args.get("q")
    report = get_suppliers_report({"q": term} if term else {})
    return {"ok": True, "report": report}