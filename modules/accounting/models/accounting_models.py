from extensions import db
from datetime import datetime


# ============================================================
#   أنواع الحسابات (اتجاه الرصيد الطبيعي)
# ============================================================
ACCOUNT_TYPES = {
    "asset": "أصول",
    "liability": "خصوم",
    "equity": "حقوق ملكية",
    "revenue": "إيرادات",
    "expense": "مصروفات",
}

# الحسابات التي طبيعتها مدينة (يزيد رصيدها بالحرف المدين)
DEBIT_NATURE = {"asset", "expense"}
# الحسابات التي طبيعتها دائنة (يزيد رصيدها بالحرف الدائن)
CREDIT_NATURE = {"liability", "equity", "revenue"}


class Account(db.Model):
    """دليل الحسابات — شجرة حسابات قابلة للتفرع"""
    __tablename__ = "acc_accounts"

    id = db.Column(db.Integer, primary_key=True)

    # 🔥 Multi-Tenant
    tenant_id = db.Column(db.Integer, nullable=False, index=True)

    code = db.Column(db.String(20), nullable=False)
    name = db.Column(db.String(150), nullable=False)

    # asset / liability / equity / revenue / expense
    account_type = db.Column(db.String(20), nullable=False)

    # حساب تجميعي (أب) لا يُستخدم في القيود مباشرة
    is_group = db.Column(db.Boolean, default=False)
    is_active = db.Column(db.Boolean, default=True)

    parent_id = db.Column(db.Integer, db.ForeignKey("acc_accounts.id"), nullable=True)
    parent = db.relationship("Account", remote_side=[id], backref="children")

    description = db.Column(db.Text, nullable=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
    )

    def __repr__(self):
        return f"<Account {self.code} - {self.name}>"


class JournalEntry(db.Model):
    """القيد اليومي — رأس القيد (يجب أن يكون متوازناً قبل الترحيل)"""
    __tablename__ = "acc_journal_entries"

    id = db.Column(db.Integer, primary_key=True)

    # 🔥 Multi-Tenant
    tenant_id = db.Column(db.Integer, nullable=False, index=True)

    entry_no = db.Column(db.String(30), nullable=False, index=True)
    entry_date = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    description = db.Column(db.String(255), nullable=True)

    # نوع المصدر: manual / expense / sales_order / purchase_receiving / payroll
    source = db.Column(db.String(30), default="manual")

    # المرجع (مثلاً: رقم المصروف / رقم أمر البيع) — لمنع التكرار
    reference_type = db.Column(db.String(50), nullable=True, index=True)
    reference_id = db.Column(db.Integer, nullable=True)

    # draft: مسودة — posted: مرحّل — cancelled: ملغي
    status = db.Column(db.String(20), default="draft", index=True)

    created_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    creator = db.relationship("User", foreign_keys=[created_by])

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
    )

    lines = db.relationship(
        "JournalEntryLine",
        backref="entry",
        cascade="all, delete-orphan",
        lazy="joined",
    )

    # ------------------------------------------------------------
    #  مجموعات القيد
    # ------------------------------------------------------------
    @property
    def total_debit(self):
        return round(sum(l.debit or 0 for l in self.lines), 2)

    @property
    def total_credit(self):
        return round(sum(l.credit or 0 for l in self.lines), 2)

    @property
    def is_balanced(self):
        return abs(self.total_debit - self.total_credit) < 0.005

    STATUS_AR = {
        "draft": "مسودة",
        "posted": "مرحّل",
        "cancelled": "ملغي",
    }

    @property
    def status_ar(self):
        return self.STATUS_AR.get(self.status, self.status)

    def __repr__(self):
        return f"<JournalEntry {self.entry_no} [{self.status}]>"


class JournalEntryLine(db.Model):
    """سطر القيد — حرف واحد (مدين أو دائن) على حساب معين"""
    __tablename__ = "acc_journal_entry_lines"

    id = db.Column(db.Integer, primary_key=True)

    entry_id = db.Column(
        db.Integer,
        db.ForeignKey("acc_journal_entries.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    account_id = db.Column(
        db.Integer,
        db.ForeignKey("acc_accounts.id"),
        nullable=False,
    )
    account = db.relationship("Account", lazy="joined")

    debit = db.Column(db.Float, default=0.0)
    credit = db.Column(db.Float, default=0.0)

    description = db.Column(db.String(255), nullable=True)

    def __repr__(self):
        return f"<JEL entry={self.entry_id} acc={self.account_id} D={self.debit} C={self.credit}>"
