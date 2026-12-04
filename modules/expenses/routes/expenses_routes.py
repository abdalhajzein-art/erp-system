from flask import Blueprint, render_template, request, redirect, url_for, flash, send_file
from flask_login import login_required, current_user
from rbac.middleware.access_control import permission_required

from modules.suppliers.models.suppliers_model import Supplier

from modules.expenses.services.services import (
    list_expenses,
    get_expense,
    create_expense,
    update_expense,
    delete_expense,
    list_expenses_report,
)

bp = Blueprint(
    "expenses",
    __name__,
    url_prefix="/expenses",
    template_folder="../templates/expenses",
    static_folder="../static/expenses",
    static_url_path="/static/expenses"
)


# ============================================================
#   عرض قائمة المصاريف
# ============================================================
@bp.route("/")
@login_required
@permission_required("expenses.view")
def index():
    expenses = list_expenses()
    return render_template("expenses/index.html", expenses=expenses)


# ============================================================
#   تقرير المصاريف — صفحة التقرير
# ============================================================
@bp.route("/report")
@login_required
@permission_required("expenses.view")
def report():

    start_date = request.args.get("start_date")
    end_date = request.args.get("end_date")
    category = request.args.get("category")
    supplier_id = request.args.get("supplier_id")

    expenses, total = list_expenses_report(
        start_date=start_date,
        end_date=end_date,
        category=category,
        supplier_id=supplier_id,
    )

    suppliers = Supplier.query.all()

    return render_template(
        "expenses/report.html",
        expenses=expenses,
        total=total,
        start_date=start_date,
        end_date=end_date,
        category=category,
        supplier_id=supplier_id,
        suppliers=suppliers,
    )


# ============================================================
#   ⭐ API — بيانات تقرير المصاريف (للتصدير عبر JS)
# ============================================================
@bp.get("/report-data")
@login_required
@permission_required("expenses.view")
def expenses_report_data():

    start_date = request.args.get("start_date")
    end_date = request.args.get("end_date")
    category = request.args.get("category")
    supplier_id = request.args.get("supplier_id")

    expenses, total = list_expenses_report(
        start_date=start_date,
        end_date=end_date,
        category=category,
        supplier_id=supplier_id,
    )

    data = []
    for e in expenses:
        data.append({
            "id": e.id,
            "date": e.date.strftime("%Y-%m-%d"),
            "category": e.category,
            "supplier": e.supplier.name if e.supplier else "-",
            "amount": e.amount,
            "notes": e.notes or ""
        })

    return {
        "ok": True,
        "report": data,
        "total": total
    }


# ============================================================
#   ⭐ تصدير تقرير المصاريف PDF
# ============================================================
@bp.get("/report/pdf")
@login_required
@permission_required("expenses.view")
def export_expenses_pdf():

    from utils.pdf_engine import ReportPDF
    from io import BytesIO
    from datetime import datetime

    start_date = request.args.get("start_date")
    end_date = request.args.get("end_date")
    category = request.args.get("category")
    supplier_id = request.args.get("supplier_id")

    expenses, total = list_expenses_report(
        start_date=start_date,
        end_date=end_date,
        category=category,
        supplier_id=supplier_id,
    )

    pdf = ReportPDF(
        title="تقرير المصاريف",
        subtitle="حسب الفلاتر الحالية"
    )
    pdf.add_page()

    summary_rows = [
        ("إجمالي المصاريف", f"{total:,.2f} ريال"),
        ("عدد العمليات", len(expenses)),
    ]

    if start_date:
        summary_rows.append(("من تاريخ", start_date))
    if end_date:
        summary_rows.append(("إلى تاريخ", end_date))
    if category:
        summary_rows.append(("التصنيف", category))

    pdf.add_summary(summary_rows, datetime.now())

    headers = ["التاريخ", "التصنيف", "المورد", "المبلغ", "ملاحظات"]

    rows = [
        [
            e.date.strftime("%Y-%m-%d"),
            e.category,
            e.supplier.name if e.supplier else "-",
            f"{e.amount:,.2f}",
            e.notes or "",
        ]
        for e in expenses
    ]

    widths = pdf.auto_column_widths(headers, rows)

    pdf.add_section_title("تفاصيل المصاريف")
    pdf.add_table(headers, widths, rows)

    buffer = BytesIO()
    buffer.write(pdf.output(dest="S"))
    buffer.seek(0)

    filename = f"expenses_report_{datetime.now().strftime('%Y%m%d_%H%M')}.pdf"

    return send_file(
        buffer,
        as_attachment=True,
        download_name=filename,
        mimetype="application/pdf"
    )


# ============================================================
#   إنشاء مصروف
# ============================================================
@bp.route("/add", methods=["GET", "POST"])
@login_required
@permission_required("expenses.add")
def add():
    suppliers = Supplier.query.all()

    if request.method == "POST":
        data = {
            "amount": request.form.get("amount"),
            "category": request.form.get("category"),
            "supplier_id": request.form.get("supplier_id"),
            "notes": request.form.get("notes"),
            "date": request.form.get("date"),
        }

        create_expense(data)
        flash("تم تسجيل المصروف", "success")
        return redirect(url_for("expenses.index"))

    return render_template("expenses/add.html", suppliers=suppliers)


# ============================================================
#   تعديل مصروف
# ============================================================
@bp.route("/edit/<int:id>", methods=["GET", "POST"])
@login_required
@permission_required("expenses.edit")
def edit(id):
    expense = get_expense(id)
    suppliers = Supplier.query.all()

    if request.method == "POST":
        data = {
            "amount": request.form.get("amount"),
            "category": request.form.get("category"),
            "supplier_id": request.form.get("supplier_id"),
            "notes": request.form.get("notes"),
            "date": request.form.get("date"),
        }

        update_expense(id, data)
        flash("تم تحديث المصروف", "success")
        return redirect(url_for("expenses.index"))

    return render_template("expenses/edit.html", expense=expense, suppliers=suppliers)


# ============================================================
#   حذف مصروف
# ============================================================
@bp.route("/delete/<int:id>", methods=["POST"])
@login_required
@permission_required("expenses.delete")
def delete(id):
    delete_expense(id)
    flash("تم حذف المصروف", "success")
    return redirect(url_for("expenses.index"))


# ============================================================
#   ⭐ API — Add (required by test)
#   🔒 محمية: كانت مكشوفة بلا توثيق — تسمح بحقن مصاريف عبر أي عميل
# ============================================================
@bp.post("/api/add")
@login_required
@permission_required("expenses.add")
def api_add_expense():
    data = request.get_json() or {}

    try:
        new_id = create_expense(data)
        return {"ok": True, "expense": {"id": new_id}}
    except Exception as e:
        return {"ok": False, "error": str(e)}, 400


# ============================================================
#   ⭐ API — Update (required by test)
#   🔒 محمية بنفس الطريقة
# ============================================================
@bp.route("/api/update/<int:expense_id>", methods=["PUT"])
@login_required
@permission_required("expenses.edit")
def api_update_expense(expense_id):
    data = request.get_json(silent=True) or request.json or {}

    try:
        update_expense(expense_id, data)
        return {"ok": True, "expense": {"id": expense_id}}
    except Exception as e:
        return {"ok": False, "error": str(e)}, 400


# ============================================================
#   ⭐ API — Details (required by test)
#   🔒 محمية: تفاصيل المصروف بلا توثيق = تسريب بيانات مالية
# ============================================================
@bp.get("/api/details/<int:expense_id>")
@login_required
@permission_required("expenses.view")
def api_expense_details(expense_id):
    expense = get_expense(expense_id)

    expense_dict = {
        "id": expense.id,
        "amount": expense.amount,
        "category": expense.category,
        "supplier_id": expense.supplier_id,
        "notes": expense.notes,
        "date": expense.date.strftime("%Y-%m-%d"),
    }

    return {"ok": True, "expense": expense_dict}


# ============================================================
#   ⭐ API — Delete (required by test)
#   🔒 محمية: حذف بلا توثيق = تخريب مالي عبر أي عميل
# ============================================================
@bp.delete("/api/delete/<int:expense_id>")
@login_required
@permission_required("expenses.delete")
def api_delete_expense(expense_id):
    try:
        delete_expense(expense_id)
        return {"ok": True}
    except Exception as e:
        return {"ok": False, "error": str(e)}, 400