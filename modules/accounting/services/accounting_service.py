# -*- coding: utf-8 -*-
"""
خدمات المحاسبة — دليل الحسابات + القيود اليومية + التقارير المالية
كل الدوال تراعي الفلترة متعددة الشركات (tenant_id) يدوياً عند الحاجة.
"""
from datetime import datetime, timedelta
from extensions import db
from sqlalchemy import func, and_

from modules.accounting.models.accounting_models import (
    Account,
    JournalEntry,
    JournalEntryLine,
    ACCOUNT_TYPES,
)


# ============================================================
#   الدليل الافتراضي للحسابات (يُنشأ مرة واحدة لكل شركة)
# ============================================================

DEFAULT_CHART = [
    # (code, name, type, is_group, parent_code)
    ("1", "الأصول", "asset", True, None),
    ("11", "الأصول المتداولة", "asset", True, "1"),
    ("1101", "الصندوق (النقدية)", "asset", False, "11"),
    ("1102", "البنك", "asset", False, "11"),
    ("1103", "العملاء (المدينون)", "asset", False, "11"),
    ("1104", "المخزون", "asset", False, "11"),
    ("2", "الخصوم", "liability", True, None),
    ("21", "الخصوم المتداولة", "liability", True, "2"),
    ("2101", "الموردون (الدائنون)", "liability", False, "21"),
    ("2102", "رواتب مستحقة", "liability", False, "21"),
    ("3", "حقوق الملكية", "equity", True, None),
    ("3101", "رأس المال", "equity", False, "3"),
    ("4", "الإيرادات", "revenue", True, None),
    ("4101", "إيرادات المبيعات", "revenue", False, "4"),
    ("4102", "إيرادات أخرى", "revenue", False, "4"),
    ("5", "المصروفات", "expense", True, None),
    ("5101", "تكلفة المبيعات", "expense", False, "5"),
    ("5102", "مصاريف تشغيلية", "expense", False, "5"),
    ("5103", "رواتب وأجور", "expense", False, "5"),
    # المرحلة 4: خسائر التلف وانتهاء الصلاحية (ترحيل تلقائي من مستندات التلف)
    ("5104", "خسائر التلف والانتهاء", "expense", False, "5"),
]

# الأكواد القياسية التي تضمنها الشركات القائمة عند الترحيل التلقائي (idempotent)
STANDARD_ACCOUNT_CODES = tuple(code for code, _, _, _, _ in DEFAULT_CHART)


def ensure_standard_accounts(tenant_id, codes=None):
    """يضيف لحسابات شركة قائمة أي حساب قياسي ناقص (مثل 5104 لخسائر التلف)
    مع أبوه التجميعي إن نقص. idempotent — لا يعدّل حسابًا قائمًا.

    ensure_default_accounts تنشئ الدليل كاملًا للشركات الجديدة فقط؛ هذه الدالة
    تكمل الشركات التي تأسست قبل إضافة حساب قياسي جديد. تعيد قائمة الأكواد المضافة.
    """
    if not tenant_id:
        return []
    wanted = set(codes) if codes else set(STANDARD_ACCOUNT_CODES)
    chart = {code: (name, acc_type, is_group, parent_code)
             for code, name, acc_type, is_group, parent_code in DEFAULT_CHART}
    existing = {acc.code: acc for acc in Account.query.filter_by(tenant_id=tenant_id).all()}

    added = []

    def _create(code):
        if code in existing or code not in chart:
            return existing.get(code)
        name, acc_type, is_group, parent_code = chart[code]
        parent = _create(parent_code) if parent_code else None
        acc = Account(
            tenant_id=tenant_id,
            code=code,
            name=name,
            account_type=acc_type,
            is_group=is_group,
            parent_id=parent.id if parent else None,
            is_active=True,
        )
        db.session.add(acc)
        db.session.flush()
        existing[code] = acc
        added.append(code)
        return acc

    for code in sorted(wanted):
        _create(code)

    if added:
        db.session.commit()
    return added


def ensure_default_accounts(tenant_id):
    """
    إنشاء الدليل القياسي للحسابات إذا لم تكن الشركة تملك أي حساب.
    Idempotent — آمنة للتكرار.
    """
    if not tenant_id:
        return False

    if Account.query.filter_by(tenant_id=tenant_id).count() > 0:
        return False

    created_map = {}

    for code, name, acc_type, is_group, parent_code in DEFAULT_CHART:
        parent_id = created_map.get(parent_code) if parent_code else None
        acc = Account(
            tenant_id=tenant_id,
            code=code,
            name=name,
            account_type=acc_type,
            is_group=is_group,
            parent_id=parent_id,
            is_active=True,
        )
        db.session.add(acc)
        db.session.flush()
        created_map[code] = acc.id

    db.session.commit()
    return True


# ============================================================
#   الدليل — CRUD
# ============================================================

def list_accounts():
    return (
        Account.query
        .order_by(Account.code.asc())
        .all()
    )


def get_account(account_id):
    return db.session.get(Account, account_id)


def create_account(data):
    tenant_id = data.get("tenant_id")

    code = (data.get("code") or "").strip()
    name = (data.get("name") or "").strip()
    account_type = (data.get("account_type") or "").strip()
    is_group = str(data.get("is_group", "false")).lower() in ("1", "true", "yes", "on")

    if not code or not name:
        raise ValueError("رمز الحساب والاسم مطلوبان")
    if account_type not in ACCOUNT_TYPES:
        raise ValueError("نوع الحساب غير صحيح")

    if Account.query.filter_by(tenant_id=tenant_id, code=code).first():
        raise ValueError(f"رمز الحساب {code} مستخدم مسبقاً")

    parent_id = data.get("parent_id") or None
    parent = get_account(int(parent_id)) if parent_id else None
    if parent and parent.is_group is False:
        raise ValueError("لا يمكن أن يكون الأب حساباً تفصيلياً")

    acc = Account(
        tenant_id=tenant_id,
        code=code,
        name=name,
        account_type=account_type,
        is_group=is_group,
        parent_id=parent_id,
        description=data.get("description"),
        is_active=str(data.get("is_active", "true")).lower() in ("1", "true", "yes", "on"),
    )
    db.session.add(acc)
    db.session.commit()
    return acc.id


def update_account(account_id, data):
    acc = get_account(account_id)
    if not acc:
        raise ValueError("الحساب غير موجود")

    code = (data.get("code") or acc.code).strip()
    name = (data.get("name") or acc.name).strip()

    clash = Account.query.filter(
        Account.tenant_id == acc.tenant_id,
        Account.code == code,
        Account.id != acc.id,
    ).first()
    if clash:
        raise ValueError(f"رمز الحساب {code} مستخدم مسبقاً")

    acc.code = code
    acc.name = name
    acc.account_type = data.get("account_type") or acc.account_type
    acc.description = data.get("description") if data.get("description") is not None else acc.description
    acc.is_group = str(data.get("is_group", acc.is_group)).lower() in ("1", "true", "yes", "on")
    acc.is_active = str(data.get("is_active", acc.is_active)).lower() in ("1", "true", "yes", "on")

    parent_id = data.get("parent_id") or None
    if parent_id and int(parent_id) == acc.id:
        raise ValueError("لا يمكن أن يكون الحساب أباً لنفسه")
    acc.parent_id = parent_id

    db.session.commit()
    return True


def delete_account(account_id):
    acc = get_account(account_id)
    if not acc:
        raise ValueError("الحساب غير موجود")

    if JournalEntryLine.query.filter_by(account_id=account_id).count() > 0:
        raise ValueError("لا يمكن حذف حساب له حركات محاسبية")

    if Account.query.filter_by(parent_id=account_id).count() > 0:
        raise ValueError("لا يمكن حذف حساب له حسابات فرعية")

    db.session.delete(acc)
    db.session.commit()
    return True


# ============================================================
#   أرصدة الحسابات
# ============================================================

def _posted_lines_query(tenant_id):
    """استعلام أساس: سطور القيود المرحّلة فقط لشركة محددة"""
    return (
        db.session.query(
            JournalEntryLine.account_id.label("account_id"),
            func.sum(JournalEntryLine.debit).label("debit_sum"),
            func.sum(JournalEntryLine.credit).label("credit_sum"),
        )
        .join(JournalEntry, JournalEntryLine.entry_id == JournalEntry.id)
        .filter(
            JournalEntry.tenant_id == tenant_id,
            JournalEntry.status == "posted",
        )
    )


def account_balance_map(tenant_id, from_date=None, to_date=None):
    """
    خريطة {account_id: (debit_sum, credit_sum)} للقيود المرحّلة
    خلال فترة اختيارية.
    """
    q = _posted_lines_query(tenant_id)

    if from_date:
        q = q.filter(JournalEntry.entry_date >= from_date)
    if to_date:
        # تضمين كامل يوم النهاية
        end = datetime.combine(to_date, datetime.max.time()) if isinstance(to_date, datetime) else to_date
        q = q.filter(JournalEntry.entry_date <= end)

    rows = q.group_by(JournalEntryLine.account_id).all()

    return {
        r.account_id: (float(r.debit_sum or 0), float(r.credit_sum or 0))
        for r in rows
    }


def account_balance(account_id, from_date=None, to_date=None):
    """رصيد حساب واحد (مدين - دائن) خلال فترة"""
    acc = get_account(account_id)
    if not acc:
        return 0.0
    m = account_balance_map(acc.tenant_id, from_date, to_date)
    d, c = m.get(account_id, (0.0, 0.0))
    return round(d - c, 2)


# ============================================================
#   القيود اليومية — CRUD + الترحيل
# ============================================================

def next_entry_no(tenant_id):
    """توليد رقم قيد تسلسلي JE-00001 لكل شركة"""
    count = JournalEntry.query.filter_by(tenant_id=tenant_id).count()
    while True:
        candidate = f"JE-{count + 1:05d}"
        if not JournalEntry.query.filter_by(tenant_id=tenant_id, entry_no=candidate).first():
            return candidate
        count += 1


def list_entries(status=None, start_date=None, end_date=None, limit=None):
    q = JournalEntry.query
    if status:
        q = q.filter(JournalEntry.status == status)
    if start_date:
        q = q.filter(JournalEntry.entry_date >= start_date)
    if end_date:
        q = q.filter(JournalEntry.entry_date <= end_date)
    q = q.order_by(JournalEntry.entry_date.desc(), JournalEntry.id.desc())
    if limit:
        q = q.limit(limit)
    return q.all()


def get_entry(entry_id):
    return db.session.get(JournalEntry, entry_id)


def create_journal_entry(data, lines, auto_post=True, source="manual"):
    """
    إنشاء قيد يومي متوازن.
    lines: [{"account_id": x, "debit": 100, "credit": 0, "description": "..."}]
    """
    tenant_id = data.get("tenant_id")
    if not tenant_id:
        raise ValueError("لا توجد شركة مرتبطة بالجلسة")

    # تنظيف السطور: إسقاط السطور الفارغة
    clean = []
    for l in lines:
        try:
            debit = round(float(l.get("debit") or 0), 2)
            credit = round(float(l.get("credit") or 0), 2)
        except (TypeError, ValueError):
            continue
        account_id = l.get("account_id")
        if not account_id or (debit == 0 and credit == 0):
            continue
        clean.append({
            "account_id": int(account_id),
            "debit": debit,
            "credit": credit,
            "description": (l.get("description") or "").strip() or None,
        })

    if len(clean) < 2:
        raise ValueError("القيد يحتاج سطرين على الأقل (مدين ودائن)")

    total_debit = round(sum(l["debit"] for l in clean), 2)
    total_credit = round(sum(l["credit"] for l in clean), 2)
    if abs(total_debit - total_credit) >= 0.005:
        raise ValueError(
            f"القيد غير متوازن: المدين {total_debit:,.2f} ≠ الدائن {total_credit:,.2f}"
        )

    # التحقق من الحسابات
    for l in clean:
        acc = get_account(l["account_id"])
        if not acc or acc.tenant_id != int(tenant_id):
            raise ValueError("أحد الحسابات غير موجود")
        if acc.is_group:
            raise ValueError(f"لا يمكن التقييد على حساب تجميعي: {acc.code} - {acc.name}")

    date_str = data.get("entry_date")
    entry_date = (
        datetime.strptime(date_str, "%Y-%m-%d")
        if date_str else datetime.utcnow()
    )

    # الفترة المحاسبية المقفلة ترفض الترحيل (المسودات تُسمح — الترحيل هو نقطة القفل)
    if auto_post:
        from modules.tax_compliance.models.compliance_model import is_date_locked
        if is_date_locked(int(tenant_id), entry_date):
            raise ValueError("التاريخ يقع داخل فترة محاسبية مقفلة — لا يمكن الترحيل.")

    entry = JournalEntry(
        tenant_id=int(tenant_id),
        entry_no=next_entry_no(tenant_id),
        entry_date=entry_date,
        description=(data.get("description") or "").strip() or None,
        source=source,
        reference_type=data.get("reference_type"),
        reference_id=data.get("reference_id"),
        status="posted" if auto_post else "draft",
        created_by=data.get("created_by"),
    )
    db.session.add(entry)
    db.session.flush()

    for l in clean:
        db.session.add(JournalEntryLine(entry_id=entry.id, **l))

    db.session.commit()
    return entry.id


def post_journal_entry(entry_id):
    """ترحيل قيد من مسودة إلى مرحّل (يصبح ضمن التقارير)"""
    entry = get_entry(entry_id)
    if not entry:
        raise ValueError("القيد غير موجود")
    if entry.status != "draft":
        raise ValueError("لا يمكن ترحيل قيد ليس مسودة")
    if not entry.is_balanced:
        raise ValueError("القيد غير متوازن — لا يمكن ترحيله")

    # الفترة المحاسبية المقفلة ترفض الترحيل
    from modules.tax_compliance.models.compliance_model import is_date_locked
    if is_date_locked(entry.tenant_id, entry.entry_date):
        raise ValueError("التاريخ يقع داخل فترة محاسبية مقفلة — لا يمكن الترحيل.")

    entry.status = "posted"
    db.session.commit()
    return True


def cancel_journal_entry(entry_id):
    """إلغاء قيد (يخرج من التقارير دون حذفه — للحفاظ على الأثر)"""
    entry = get_entry(entry_id)
    if not entry:
        raise ValueError("القيد غير موجود")
    if entry.status == "cancelled":
        return True

    # إلغاء قيد مرحّل داخل فترة مقفلة يخترق سلامة الفترة المغلقة
    from modules.tax_compliance.models.compliance_model import is_date_locked
    if entry.status == "posted" and is_date_locked(entry.tenant_id, entry.entry_date):
        raise ValueError("القيد مرحّل داخل فترة محاسبية مقفلة — لا يمكن إلغاؤه.")

    entry.status = "cancelled"
    db.session.commit()
    return True


def update_journal_entry(entry_id, data, lines):
    """تعديل قيد — مسودات فقط"""
    entry = get_entry(entry_id)
    if not entry:
        raise ValueError("القيد غير موجود")
    if entry.status != "draft":
        raise ValueError("لا يمكن تعديل قيد مرحّل أو ملغي — أنشئ قيداً تصحيحياً بدلاً منه")

    # حذف السطور القديمة وإعادة الإنشاء عبر نفس منطق التوازن
    for old in list(entry.lines):
        db.session.delete(old)
    db.session.flush()

    clean = []
    for l in lines:
        try:
            debit = round(float(l.get("debit") or 0), 2)
            credit = round(float(l.get("credit") or 0), 2)
        except (TypeError, ValueError):
            continue
        if not l.get("account_id") or (debit == 0 and credit == 0):
            continue
        clean.append({
            "account_id": int(l["account_id"]),
            "debit": debit,
            "credit": credit,
            "description": (l.get("description") or "").strip() or None,
        })

    if len(clean) < 2:
        raise ValueError("القيد يحتاج سطرين على الأقل")

    total_debit = round(sum(l["debit"] for l in clean), 2)
    total_credit = round(sum(l["credit"] for l in clean), 2)
    if abs(total_debit - total_credit) >= 0.005:
        raise ValueError(f"القيد غير متوازن: {total_debit:,.2f} ≠ {total_credit:,.2f}")

    for l in clean:
        acc = get_account(l["account_id"])
        # نفس فحص الإنشاء: الحساب موجود وتفصيلي ويخص شركة القيد (لا حساب مستأجر آخر)
        if not acc or acc.is_group or acc.tenant_id != entry.tenant_id:
            raise ValueError("أحد الحسابات غير صالح للتقييد")
        db.session.add(JournalEntryLine(entry_id=entry.id, **l))

    date_str = data.get("entry_date")
    if date_str:
        entry.entry_date = datetime.strptime(date_str, "%Y-%m-%d")
    entry.description = data.get("description") or entry.description

    db.session.commit()
    return True


def delete_journal_entry(entry_id):
    """حذف قيد — مسودات فقط (المرحّلة تُلغى ولا تُحذف)"""
    entry = get_entry(entry_id)
    if not entry:
        raise ValueError("القيد غير موجود")
    if entry.status == "posted":
        raise ValueError("لا يمكن حذف قيد مرحّل — استخدم الإلغاء")

    db.session.delete(entry)
    db.session.commit()
    return True


# ============================================================
#   التقارير المالية
# ============================================================

def trial_balance(tenant_id, from_date=None, to_date=None):
    """
    ميزان المراجعة: لكل حساب تفصيلي (مدين / دائن / الرصيد) خلال فترة
    """
    balances = account_balance_map(tenant_id, from_date, to_date)

    rows = []
    total_debit = total_credit = 0.0
    for acc in list_accounts():
        if acc.is_group or not acc.is_active:
            continue
        d, c = balances.get(acc.id, (0.0, 0.0))
        if d == 0 and c == 0:
            continue
        balance = round(d - c, 2)
        rows.append({
            "account": acc,
            "code": acc.code,
            "name": acc.name,
            "type": ACCOUNT_TYPES.get(acc.account_type, acc.account_type),
            "debit": round(d, 2),
            "credit": round(c, 2),
            "balance": balance,
        })
        total_debit += d
        total_credit += c

    return {
        "rows": rows,
        "total_debit": round(total_debit, 2),
        "total_credit": round(total_credit, 2),
        "balanced": abs(total_debit - total_credit) < 0.005,
    }


def income_statement(tenant_id, from_date=None, to_date=None):
    """
    قائمة الدخل: الإيرادات - المصروفات خلال فترة = صافي الربح
    """
    balances = account_balance_map(tenant_id, from_date, to_date)

    revenues, expenses = [], []
    total_revenue = total_expense = 0.0

    for acc in list_accounts():
        if acc.is_group or not acc.is_active:
            continue
        d, c = balances.get(acc.id, (0.0, 0.0))
        if d == 0 and c == 0:
            continue

        if acc.account_type == "revenue":
            amount = round(c - d, 2)  # الإيراد طبيعته دائنة
            if amount == 0:
                continue
            revenues.append({"account": acc, "code": acc.code, "name": acc.name, "amount": amount})
            total_revenue += amount

        elif acc.account_type == "expense":
            amount = round(d - c, 2)  # المصروف طبيعته مدينة
            if amount == 0:
                continue
            expenses.append({"account": acc, "code": acc.code, "name": acc.name, "amount": amount})
            total_expense += amount

    return {
        "revenues": revenues,
        "expenses": expenses,
        "total_revenue": round(total_revenue, 2),
        "total_expense": round(total_expense, 2),
        "net_profit": round(total_revenue - total_expense, 2),
    }


def balance_sheet(tenant_id, as_of=None):
    """
    الميزانية العمومية عند تاريخ معين:
    الأصول = (الخصوم + حقوق الملكية) + الأرباح المحتجزة (صافي دخل الفترة)
    """
    balances = account_balance_map(tenant_id, None, as_of)

    assets, liabilities, equity = [], [], []
    total_asset = total_liability = total_equity = 0.0

    for acc in list_accounts():
        if acc.is_group or not acc.is_active:
            continue
        d, c = balances.get(acc.id, (0.0, 0.0))
        if d == 0 and c == 0:
            continue
        balance = round(d - c, 2)

        if acc.account_type == "asset":
            assets.append({"code": acc.code, "name": acc.name, "amount": balance})
            total_asset += balance
        elif acc.account_type == "liability":
            liabilities.append({"code": acc.code, "name": acc.name, "amount": -balance})
            total_liability += -balance
        elif acc.account_type == "equity":
            equity.append({"code": acc.code, "name": acc.name, "amount": -balance})
            total_equity += -balance

    # صافي الدخل من بداية الأعمال حتى التاريخ (يظهر كأرباح محتجزة)
    inc = income_statement(tenant_id, None, as_of)
    net_profit = inc["net_profit"]

    return {
        "assets": assets,
        "liabilities": liabilities,
        "equity": equity,
        "total_assets": round(total_asset, 2),
        "total_liabilities": round(total_liability, 2),
        "total_equity": round(total_equity + net_profit, 2),
        "retained_earnings": net_profit,
        "balanced": abs(total_asset - (total_liability + total_equity + net_profit)) < 0.05,
    }


def dashboard_summary(tenant_id):
    """ملخص سريع لواجهة المحاسبة الرئيسية"""
    now = datetime.utcnow()
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

    inc_month = income_statement(tenant_id, month_start, now)
    inc_all = income_statement(tenant_id)

    bs = balance_sheet(tenant_id)

    entries_count = JournalEntry.query.filter_by(tenant_id=tenant_id).count()
    posted_count = JournalEntry.query.filter_by(tenant_id=tenant_id, status="posted").count()
    accounts_count = Account.query.filter_by(tenant_id=tenant_id).count()

    last_entries = (
        JournalEntry.query
        .filter_by(tenant_id=tenant_id)
        .order_by(JournalEntry.id.desc())
        .limit(5)
        .all()
    )

    return {
        "month_revenue": inc_month["total_revenue"],
        "month_expense": inc_month["total_expense"],
        "month_profit": inc_month["net_profit"],
        "total_revenue": inc_all["total_revenue"],
        "total_expense": inc_all["total_expense"],
        "net_profit": inc_all["net_profit"],
        "total_assets": bs["total_assets"],
        "total_liabilities": bs["total_liabilities"],
        "entries_count": entries_count,
        "posted_count": posted_count,
        "accounts_count": accounts_count,
        "last_entries": last_entries,
    }
