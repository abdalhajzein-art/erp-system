# ============================================================
#   Quick Vouchers (سند قبض / سند صرف)
#   Simple SMB-friendly UX backed by REAL Double-Entry JournalEntry!
# ============================================================

from datetime import datetime
from flask import Blueprint, flash, g, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from extensions import db
from modules.accounting.models.accounting_models import Account, JournalEntry, JournalEntryLine
from rbac.middleware.access_control import can

voucher_bp = Blueprint(
    "accounting_vouchers",
    __name__,
    url_prefix="/accounting/vouchers",
    template_folder="../templates",
)


def _current_tenant_id():
    return getattr(g, "current_tenant_id", None) or getattr(current_user, "tenant_id", None)


def _next_entry_no(tenant_id, prefix="VCH"):
    last = (
        JournalEntry.query.filter_by(tenant_id=tenant_id, source="voucher")
        .order_by(JournalEntry.id.desc())
        .first()
    )
    seq = 1
    if last and last.entry_no and "-" in last.entry_no:
        try:
            seq = int(last.entry_no.rsplit("-", 1)[-1]) + 1
        except ValueError:
            seq = (last.id or 0) + 1
    return f"{prefix}-{seq:05d}"


@voucher_bp.route("/", methods=["GET", "POST"])
@login_required
def index():
    if not can("accounting.view"):
        flash("ليس لديك صلاحية الوصول إلى المحاسبة.", "error")
        return redirect("/dashboard")

    tenant_id = _current_tenant_id()
    if not tenant_id:
        flash("يرجى اختيار شركة أولاً.", "error")
        return redirect("/dashboard")

    accounts = (
        Account.query.filter_by(tenant_id=tenant_id, is_active=True, is_group=False)
        .order_by(Account.code.asc())
        .all()
    )

    if request.method == "POST":
        if not can("accounting.add"):
            flash("ليس لديك صلاحية إنشاء السندات.", "error")
            return redirect(url_for("accounting_vouchers.index"))

        v_type = (request.form.get("voucher_type") or "receipt").strip()
        cash_acc_id = request.form.get("cash_account_id", type=int)
        other_acc_id = request.form.get("other_account_id", type=int)
        amount = request.form.get("amount", type=float) or 0.0
        desc = (request.form.get("description") or "").strip()
        date_str = (request.form.get("entry_date") or "").strip()

        if amount <= 0 or not cash_acc_id or not other_acc_id or cash_acc_id == other_acc_id:
            flash("يرجى إدخال مبلغ صحيح واختيار حسابَين مختلفَين.", "error")
            return redirect(url_for("accounting_vouchers.index"))

        try:
            entry_date = datetime.strptime(date_str, "%Y-%m-%d") if date_str else datetime.utcnow()
        except ValueError:
            entry_date = datetime.utcnow()

        prefix = "RCV" if v_type == "receipt" else "PAY"
        label = "سند قبض" if v_type == "receipt" else "سند صرف"
        full_desc = f"{label}: {desc}" if desc else label

        from modules.tax_compliance.models.compliance_model import is_date_locked
        if is_date_locked(tenant_id, entry_date):
            flash('لا يمكن ترحيل السند داخل فترة محاسبية مقفلة.', 'error')
            return redirect(url_for('accounting_vouchers.index'))

        entry = JournalEntry(
            tenant_id=tenant_id,
            entry_no=_next_entry_no(tenant_id, prefix=prefix),
            entry_date=entry_date,
            description=full_desc[:255],
            source="voucher",
            reference_type=v_type,
            status="posted",
            created_by=current_user.id,
        )
        db.session.add(entry)
        db.session.flush()

        if v_type == "receipt":
            # قبض: الصندوق/البنك مدين، والحساب المقابل دائن
            db.session.add(JournalEntryLine(entry_id=entry.id, account_id=cash_acc_id, debit=amount, credit=0.0, description=full_desc[:255]))
            db.session.add(JournalEntryLine(entry_id=entry.id, account_id=other_acc_id, debit=0.0, credit=amount, description=full_desc[:255]))
        else:
            # صرف: الحساب المقابل مدين، والصندوق/البنك دائن
            db.session.add(JournalEntryLine(entry_id=entry.id, account_id=other_acc_id, debit=amount, credit=0.0, description=full_desc[:255]))
            db.session.add(JournalEntryLine(entry_id=entry.id, account_id=cash_acc_id, debit=0.0, credit=amount, description=full_desc[:255]))

        # حارس القيد المزدوج (المرحلة 4): رفض القيد يظهر رسالة واضحة لا خطأ 500
        try:
            db.session.commit()
        except ValueError as e:
            db.session.rollback()
            flash(f"لم يُسجَّل السند: {e}", "error")
            return redirect(url_for("accounting_vouchers.index"))
        flash(f"تم تسجيل وترحيل {label} رقم {entry.entry_no} بنجاح (قيد مزدوج تلقائي).", "success")
        return redirect(url_for("accounting_vouchers.index"))

    vouchers = (
        JournalEntry.query.filter_by(tenant_id=tenant_id, source="voucher")
        .order_by(JournalEntry.id.desc())
        .limit(50)
        .all()
    )
    return render_template("accounting/vouchers.html", accounts=accounts, vouchers=vouchers)
