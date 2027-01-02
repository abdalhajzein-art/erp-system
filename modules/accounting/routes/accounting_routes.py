from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from flask_login import login_required, current_user
from rbac.middleware.access_control import permission_required

from modules.tenants.utils import current_tenant_id

from modules.accounting.models.accounting_models import (
    Account,
    JournalEntry,
    JournalEntryLine,
    ACCOUNT_TYPES,
)
from modules.accounting.services.accounting_service import (
    list_accounts,
    get_account,
    create_account,
    update_account,
    delete_account,
    account_balance_map,
    list_entries,
    get_entry,
    create_journal_entry,
    update_journal_entry,
    post_journal_entry,
    cancel_journal_entry,
    delete_journal_entry,
    trial_balance,
    income_statement,
    balance_sheet,
    dashboard_summary,
)

bp = Blueprint(
    "accounting",
    __name__,
    url_prefix="/accounting",
    template_folder="../templates/accounting",
)


# ============================================================
#   لوحة المحاسبة الرئيسية
# ============================================================
@bp.route("/")
@login_required
@permission_required("accounting.view")
def index():
    tenant_id = current_tenant_id()
    if not tenant_id:
        flash("لا توجد شركة مرتبطة بحسابك — لا يمكن فتح المحاسبة", "warning")
        return redirect(url_for("dashboard.index"))

    summary = dashboard_summary(tenant_id)
    return render_template("accounting/index.html", s=summary)


# ============================================================
#   دليل الحسابات
# ============================================================
@bp.route("/chart")
@login_required
@permission_required("accounting.view")
def chart():
    tenant_id = current_tenant_id()
    balances = account_balance_map(tenant_id)

    accounts = list_accounts()
    tree = _build_tree(accounts, balances)

    return render_template(
        "accounting/chart.html",
        tree=tree,
        account_types=ACCOUNT_TYPES,
    )


def _build_tree(accounts, balances):
    """بناء شجرة الحسابات مع الأرصدة (الرصيد يعود للأب تلقائياً)"""
    nodes = {}
    for acc in accounts:
        d, c = balances.get(acc.id, (0.0, 0.0))
        nodes[acc.id] = {
            "account": acc,
            "debit": round(d, 2),
            "credit": round(c, 2),
            "balance": round(d - c, 2),
            "children": [],
        }

    roots = []
    for acc in accounts:
        node = nodes[acc.id]
        if acc.parent_id and acc.parent_id in nodes:
            nodes[acc.parent_id]["children"].append(node)
        else:
            roots.append(node)

    return roots


@bp.route("/chart/add", methods=["GET", "POST"])
@login_required
@permission_required("accounting.add")
def chart_add():
    if request.method == "POST":
        try:
            create_account({**request.form.to_dict(), "tenant_id": current_tenant_id()})
            flash("تم إضافة الحساب", "success")
            return redirect(url_for("accounting.chart"))
        except ValueError as e:
            flash(str(e), "danger")

    accounts = list_accounts()
    return render_template(
        "accounting/chart_form.html",
        account=None,
        accounts=accounts,
        account_types=ACCOUNT_TYPES,
    )


@bp.route("/chart/<int:account_id>/edit", methods=["GET", "POST"])
@login_required
@permission_required("accounting.edit")
def chart_edit(account_id):
    account = get_account(account_id)
    if not account:
        flash("الحساب غير موجود", "danger")
        return redirect(url_for("accounting.chart"))

    if request.method == "POST":
        try:
            update_account(account_id, request.form.to_dict())
            flash("تم تحديث الحساب", "success")
            return redirect(url_for("accounting.chart"))
        except ValueError as e:
            flash(str(e), "danger")

    accounts = list_accounts()
    return render_template(
        "accounting/chart_form.html",
        account=account,
        accounts=accounts,
        account_types=ACCOUNT_TYPES,
    )


@bp.route("/chart/<int:account_id>/delete", methods=["POST"])
@login_required
@permission_required("accounting.delete")
def chart_delete(account_id):
    try:
        delete_account(account_id)
        flash("تم حذف الحساب", "success")
    except ValueError as e:
        flash(str(e), "danger")
    return redirect(url_for("accounting.chart"))


# ============================================================
#   القيود اليومية
# ============================================================
@bp.route("/journal")
@login_required
@permission_required("accounting.view")
def journal():
    status = request.args.get("status") or None
    start_date = request.args.get("start_date") or None
    end_date = request.args.get("end_date") or None

    entries = list_entries(status=status, start_date=start_date, end_date=end_date)
    return render_template(
        "accounting/journal.html",
        entries=entries,
        status=status,
        start_date=start_date,
        end_date=end_date,
    )


@bp.route("/journal/add", methods=["GET", "POST"])
@login_required
@permission_required("accounting.add")
def journal_add():
    if request.method == "POST":
        try:
            lines = _collect_lines_from_form()
            auto_post = request.form.get("action") == "post"
            create_journal_entry(
                data={
                    **request.form.to_dict(),
                    "tenant_id": current_tenant_id(),
                    "created_by": current_user.id,
                },
                lines=lines,
                auto_post=auto_post,
            )
            flash("تم إنشاء القيد" + (" وترحيله" if auto_post else " كمسودة"), "success")
            return redirect(url_for("accounting.journal"))
        except ValueError as e:
            flash(str(e), "danger")

    accounts = [a for a in list_accounts() if not a.is_group]
    return render_template("accounting/journal_form.html", accounts=accounts, entry=None)


def _collect_lines_from_form():
    """جمع سطور القيد من النموذج الديناميكي (accounts[] debit[] credit[] desc[])"""
    accounts = request.form.getlist("line_account[]")
    debits = request.form.getlist("line_debit[]")
    credits = request.form.getlist("line_credit[]")
    descs = request.form.getlist("line_desc[]")

    lines = []
    for i in range(len(accounts)):
        lines.append({
            "account_id": accounts[i] if accounts[i] else None,
            "debit": debits[i] if i < len(debits) else 0,
            "credit": credits[i] if i < len(credits) else 0,
            "description": descs[i] if i < len(descs) else "",
        })
    return lines


@bp.route("/journal/<int:entry_id>")
@login_required
@permission_required("accounting.view")
def journal_detail(entry_id):
    entry = get_entry(entry_id)
    if not entry:
        flash("القيد غير موجود", "danger")
        return redirect(url_for("accounting.journal"))

    return render_template("accounting/journal_detail.html", entry=entry)


@bp.route("/journal/<int:entry_id>/edit", methods=["GET", "POST"])
@login_required
@permission_required("accounting.edit")
def journal_edit(entry_id):
    entry = get_entry(entry_id)
    if not entry:
        flash("القيد غير موجود", "danger")
        return redirect(url_for("accounting.journal"))

    if entry.status != "draft":
        flash("لا يمكن تعديل قيد مرحّل — أنشئ قيداً تصحيحياً", "warning")
        return redirect(url_for("accounting.journal_detail", entry_id=entry_id))

    if request.method == "POST":
        try:
            lines = _collect_lines_from_form()
            update_journal_entry(entry_id, request.form.to_dict(), lines)
            flash("تم تحديث القيد", "success")
            return redirect(url_for("accounting.journal_detail", entry_id=entry_id))
        except ValueError as e:
            flash(str(e), "danger")

    accounts = [a for a in list_accounts() if not a.is_group]
    return render_template("accounting/journal_form.html", accounts=accounts, entry=entry)


@bp.route("/journal/<int:entry_id>/post", methods=["POST"])
@login_required
@permission_required("accounting.post")
def journal_post(entry_id):
    try:
        post_journal_entry(entry_id)
        flash("تم ترحيل القيد — أصبح ضمن التقارير المالية", "success")
    except ValueError as e:
        flash(str(e), "danger")
    return redirect(url_for("accounting.journal_detail", entry_id=entry_id))


@bp.route("/journal/<int:entry_id>/cancel", methods=["POST"])
@login_required
@permission_required("accounting.post")
def journal_cancel(entry_id):
    try:
        cancel_journal_entry(entry_id)
        flash("تم إلغاء القيد", "success")
    except ValueError as e:
        flash(str(e), "danger")
    return redirect(url_for("accounting.journal_detail", entry_id=entry_id))


@bp.route("/journal/<int:entry_id>/delete", methods=["POST"])
@login_required
@permission_required("accounting.delete")
def journal_delete(entry_id):
    try:
        delete_journal_entry(entry_id)
        flash("تم حذف القيد", "success")
        return redirect(url_for("accounting.journal"))
    except ValueError as e:
        flash(str(e), "danger")
        return redirect(url_for("accounting.journal_detail", entry_id=entry_id))


# ============================================================
#   التقارير المالية
# ============================================================
@bp.route("/trial-balance")
@login_required
@permission_required("accounting.reports")
def report_trial_balance():
    tenant_id = current_tenant_id()
    start_date = request.args.get("start_date") or None
    end_date = request.args.get("end_date") or None

    data = trial_balance(tenant_id, start_date, end_date)
    return render_template(
        "accounting/trial_balance.html",
        data=data,
        start_date=start_date,
        end_date=end_date,
    )


@bp.route("/income-statement")
@login_required
@permission_required("accounting.reports")
def report_income_statement():
    tenant_id = current_tenant_id()
    start_date = request.args.get("start_date") or None
    end_date = request.args.get("end_date") or None

    data = income_statement(tenant_id, start_date, end_date)
    return render_template(
        "accounting/income_statement.html",
        data=data,
        start_date=start_date,
        end_date=end_date,
    )


@bp.route("/balance-sheet")
@login_required
@permission_required("accounting.reports")
def report_balance_sheet():
    tenant_id = current_tenant_id()
    as_of = request.args.get("as_of") or None

    data = balance_sheet(tenant_id, as_of)
    return render_template("accounting/balance_sheet.html", data=data, as_of=as_of)


# ============================================================
#   تصدير التقارير المالية Excel (المرحلة 6)
# ============================================================

def _num(value):
    return round(float(value or 0), 2)


def _period_meta(start_date, end_date):
    meta = []
    if start_date:
        meta.append(["من تاريخ", start_date])
    if end_date:
        meta.append(["إلى تاريخ", end_date])
    return meta


def _send_workbook(wb, filename):
    from flask import send_file
    from modules.reports.services.excel_export import workbook_bytes

    return send_file(
        workbook_bytes(wb),
        as_attachment=True,
        download_name=filename,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )


@bp.route("/trial-balance/export/excel")
@login_required
@permission_required("accounting.reports")
def export_trial_balance_excel():
    from modules.reports.services.excel_export import build_document_workbook

    start_date = request.args.get("start_date") or None
    end_date = request.args.get("end_date") or None
    data = trial_balance(current_tenant_id(), start_date, end_date)
    wb = build_document_workbook(
        "ميزان المراجعة",
        meta_rows=_period_meta(start_date, end_date),
        headers=["الرمز", "الحساب", "مدين", "دائن"],
        rows=[[r.get("code"), r.get("name"), _num(r.get("debit")), _num(r.get("credit"))] for r in data["rows"]],
        totals=[["إجمالي المدين", data["total_debit"]], ["إجمالي الدائن", data["total_credit"]],
                ["حالة التوازن", "متوازن" if data.get("balanced") else "غير متوازن"]],
        sheet_title="Trial Balance",
    )
    return _send_workbook(wb, "trial_balance.xlsx")


@bp.route("/income-statement/export/excel")
@login_required
@permission_required("accounting.reports")
def export_income_statement_excel():
    from modules.reports.services.excel_export import build_document_workbook

    start_date = request.args.get("start_date") or None
    end_date = request.args.get("end_date") or None
    data = income_statement(current_tenant_id(), start_date, end_date)

    def _section(title, rows):
        return [[title, r.get("code"), r.get("name"), _num(r.get("amount"))] for r in rows]

    wb = build_document_workbook(
        "قائمة الدخل",
        meta_rows=_period_meta(start_date, end_date),
        headers=["القسم", "الرمز", "الحساب", "المبلغ"],
        rows=_section("الإيرادات", data["revenues"]) + _section("المصروفات", data["expenses"]),
        totals=[["إجمالي الإيرادات", data["total_revenue"]], ["إجمالي المصروفات", data["total_expense"]],
                ["صافي الربح", data["net_profit"]]],
        sheet_title="Income Statement",
    )
    return _send_workbook(wb, "income_statement.xlsx")


@bp.route("/balance-sheet/export/excel")
@login_required
@permission_required("accounting.reports")
def export_balance_sheet_excel():
    from modules.reports.services.excel_export import build_document_workbook

    as_of = request.args.get("as_of") or None
    data = balance_sheet(current_tenant_id(), as_of)

    def _section(title, rows):
        return [[title, r.get("code"), r.get("name"), _num(r.get("amount"))] for r in rows]

    wb = build_document_workbook(
        "الميزانية العمومية",
        meta_rows=[["حتى تاريخ", as_of]] if as_of else [],
        headers=["القسم", "الرمز", "الحساب", "الرصيد"],
        rows=_section("الأصول", data["assets"]) + _section("الالتزامات", data["liabilities"]) + _section("حقوق الملكية", data["equity"]),
        totals=[["إجمالي الأصول", data["total_assets"]], ["إجمالي الالتزامات", data["total_liabilities"]],
                ["إجمالي حقوق الملكية", data["total_equity"]],
                ["حالة التوازن", "متوازنة" if data.get("balanced") else "غير متوازنة"]],
        sheet_title="Balance Sheet",
    )
    return _send_workbook(wb, "balance_sheet.xlsx")
