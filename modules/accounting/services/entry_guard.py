# -*- coding: utf-8 -*-
"""
modules/accounting/services/entry_guard.py — حارس القيد المزدوج على مستوى الجلسة
(المرحلة 4 — صرامة القلب المحاسبي والمخزني).

كان التحقق من التوازن في دالة الخدمة create_journal_entry وحدها؛ فكل من أنشأ
قيده مباشرة بالـ ORM (السندات، نقطة البيع، أي كود مستقبلي) كان يمرّ بلا فحص،
وتعديل القيد لم يتحقق من مستأجر الحساب. الحارس يعمل على مستوى الجلسة:

  • before_flush: يسجّل كل قيد تأثر بالإسكاب (جديد/معدَّل، أو أُضيفت/عُدِّلت/
    حُذفت له سطور) — بلا فحص، لأن الخدمات تسكب رأس القيد قبل سطوره.
  • before_commit: بعد إسكاب كل Pendings، يعيد قراءة سطور كل قيد مسجَّل من
    قاعدة البيانات داخل المعاملة نفسها ويرفض القيد الذي:
      1. غير متوازن: Σ المدين ≠ Σ الدائن (بسماحية قرشان)،
      2. بسطر فعّال واحد أو بلا سطور فعّالة،
      3. يحتوي مبلغًا سالبًا،
      4. يشير إلى حساب غير موجود أو تجميعي أو يخص مستأجرًا آخر غير مستأجر القيد.
  • الرفض JournalIntegrityError (فرع ValueError) يمنع الالتزام، ويُسمَّم الجلسة:
    أي التزام لاحق بلا rollback يُرفض أيضًا حتى لا يصل القيد المرفوض إلى القاعدة
    عبر التزام تالٍ. rollback يرفع السم.

التركيب install_journal_guard() idempotent (مرة واحدة لصنف Session).
"""
from sqlalchemy import event

from extensions import db
from modules.accounting.models.accounting_models import Account, JournalEntry, JournalEntryLine

BALANCE_TOLERANCE = 0.005

_PENDING_KEY = "journal_guard_pending"
_POISONED_KEY = "journal_guard_poisoned"

_installed = False


class JournalIntegrityError(ValueError):
    """قيد محاسبي يخالف قواعد القيد المزدوج أو عزل المستأجرين."""


def _amount(value) -> float:
    try:
        return round(float(value or 0), 2)
    except (TypeError, ValueError):
        raise JournalIntegrityError("مبلغ السطر غير صحيح")


def validate_entry(entry, lines, accounts_cache=None) -> None:
    """يفحص قيدًا بسطوره كما ستُحفظ. يرفع JournalIntegrityError عند المخالفة."""
    effective = []
    for line in lines:
        debit = _amount(getattr(line, "debit", None))
        credit = _amount(getattr(line, "credit", None))
        if debit < 0 or credit < 0:
            raise JournalIntegrityError("لا يجوز مبلغ سالب في سطر القيد")
        if debit == 0 and credit == 0:
            continue
        effective.append((line, debit, credit))

    if len(effective) < 2:
        raise JournalIntegrityError("القيد يحتاج سطرين فعّالين على الأقل (مدين ودائن)")

    total_debit = round(sum(d for _, d, _ in effective), 2)
    total_credit = round(sum(c for _, _, c in effective), 2)
    if abs(total_debit - total_credit) >= BALANCE_TOLERANCE:
        raise JournalIntegrityError(
            f"القيد غير متوازن: المدين {total_debit:,.2f} ≠ الدائن {total_credit:,.2f}"
        )

    tenant_id = getattr(entry, "tenant_id", None)
    if not tenant_id:
        raise JournalIntegrityError("القيد بلا شركة")

    cache = accounts_cache if accounts_cache is not None else {}
    for line, _, _ in effective:
        account_id = getattr(line, "account_id", None)
        if account_id not in cache:
            cache[account_id] = db.session.get(Account, account_id) if account_id else None
        account = cache[account_id]
        if account is None or account.is_group:
            raise JournalIntegrityError("أحد الحسابات غير موجود أو حساب تجميعي")
        if account.tenant_id != int(tenant_id):
            raise JournalIntegrityError("لا يمكن التقييد على حساب يخص شركة أخرى")


def _collect_entries(session):
    """القيود المتأثرة بهذا الإسكاب: جديدة/معدَّلة، أو لها سطور جديدة/معدَّلة/محذوفة."""
    entries = {}

    def track(entry):
        if isinstance(entry, JournalEntry) and entry not in entries:
            entries[entry] = True

    for obj in session.new:
        if isinstance(obj, JournalEntry):
            track(obj)
        elif isinstance(obj, JournalEntryLine):
            track(getattr(obj, "entry", None))
    for obj in session.dirty:
        if isinstance(obj, JournalEntry):
            if session.is_modified(obj):
                track(obj)
        elif isinstance(obj, JournalEntryLine):
            track(getattr(obj, "entry", None))
    for obj in session.deleted:
        if isinstance(obj, JournalEntryLine):
            track(getattr(obj, "entry", None))
    return entries


def _before_flush(session, flush_context, instances):
    entries = _collect_entries(session)
    if not entries:
        return
    pending = session.info.setdefault(_PENDING_KEY, {})
    for entry in entries:
        pending[id(entry)] = entry


def _before_commit(session):
    if session.info.get(_POISONED_KEY):
        raise JournalIntegrityError(
            "يوجد قيد محاسبي مرفوض لم يُتراجع عنه — يجب rollback الجلسة قبل أي التزام جديد"
        )

    # الإسكاب أولًا: before_flush يسجّل القيود المتأثرة، والسطور المعلّقة تدخل
    # المعاملة حتى يُفحص كل قيد بحالته النهائية
    session.flush()

    pending = session.info.pop(_PENDING_KEY, {})
    if not pending:
        return

    accounts_cache = {}
    try:
        for entry in pending.values():
            lines = session.query(JournalEntryLine).filter_by(entry_id=entry.id).all()
            validate_entry(entry, lines, accounts_cache)
    except Exception:
        session.info[_POISONED_KEY] = True
        raise


def _after_rollback(session):
    session.info.pop(_POISONED_KEY, None)
    session.info.pop(_PENDING_KEY, None)


def install_journal_guard():
    """يركّب الحارس مرة واحدة على صنف Session (كل جلسات التطبيق). يعيد True إن رُكّب الآن."""
    global _installed
    if _installed:
        return False
    factory = db.session.session_factory
    event.listen(factory, "before_flush", _before_flush)
    event.listen(factory, "before_commit", _before_commit)
    event.listen(factory, "after_rollback", _after_rollback)
    _installed = True
    return True
