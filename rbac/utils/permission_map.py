from rbac.models.permissions import Permission
from extensions import db


# ============================================================
#   PermissionDefinition — تعريف رسمي للصلاحيات
# ============================================================

class PermissionDefinition:
    def __init__(
        self,
        code,
        arabic_name=None,
        intent=None,
        impact="IMPACT_LOW",
        sensitive=False,
        monitored=False,
        channel="CHANNEL_SYSTEM",
        module=None,
    ):
        self.code = code
        self.arabic_name = arabic_name
        self.intent = intent
        self.impact = impact
        self.sensitive = sensitive
        self.monitored = monitored
        self.channel = channel
        self.module = module or (code.split(".")[0] if "." in code else "general")


# ============================================================
#   ARABIC MAP (ترجمة رسمية)
# ============================================================

ARABIC_MAP = {
    # ============================================================
    # CUSTOMERS
    # ============================================================
    "customers.view": "عرض العملاء",
    "customers.add": "إضافة عميل",
    "customers.edit": "تعديل العملاء",
    "customers.delete": "حذف العملاء",

    "customers.files.view": "عرض ملفات العملاء",
    "customers.files.upload": "رفع ملفات العملاء",
    "customers.files.delete": "حذف ملفات العملاء",

    # ============================================================
    # DASHBOARD
    # ============================================================
    "dashboard.view": "عرض لوحة التحكم",

    # ============================================================
    # EXPENSES
    # ============================================================
    "expenses.view": "عرض المصاريف",
    "expenses.add": "إضافة مصروف",
    "expenses.edit": "تعديل المصاريف",
    "expenses.delete": "حذف المصاريف",

    # ============================================================
    # FILES
    # ============================================================
    "files.view": "عرض الملفات",
    "files.upload": "رفع الملفات",
    "files.delete": "حذف الملفات",

    # ============================================================
    # INVENTORY / STOCK
    # ============================================================
    "inventory.view": "عرض المخزون",
    "inventory.report_view": "عرض تقرير المخزون",
    # عمليات الكتابة — كانت المسارات تطلبها دون تعريفها فكانت مغلقة (403) للجميع
    "inventory.add": "إضافة حركات مخزون",
    "inventory.edit": "تعديل المخزون والتسويات",
    "inventory.correct": "تصحيح أرصدة المخزون",
    "inventory.reverse": "عكس حركات المخزون",
    # أكواد تطلبها مسارات الجلسات والملفات ولم تكن معرّفة
    "sessions.view": "عرض الجلسات النشطة",
    "sessions.terminate": "إنهاء الجلسات",
    "files.rename": "إعادة تسمية الملفات",

    "stock.view": "عرض المخزون",
    "stock.edit": "تعديل المخزون",
    "stock.transfer": "نقل المخزون",
    "stock.movement": "حركة المخزون",
    "stock.adjust": "تسوية المخزون",
    "stock.correct": "تصحيح المخزون",

    "stock.movements_view": "عرض سجل الحركات",
    "stock.movements_add": "إضافة حركة مخزون",
    "stock.transfers_view": "عرض سجل التحويلات",
    "stock.transfers_add": "إضافة تحويل مخزون",

    # ============================================================
    # ITEMS
    # ============================================================
    "items.view": "عرض الأصناف",
    "items.add": "إضافة صنف",
    "items.edit": "تعديل الأصناف",
    "items.delete": "حذف الأصناف",

    # ============================================================
    # LOGS
    # ============================================================
    "logs.view": "عرض السجلات",

    # ============================================================
    # NOTIFICATIONS
    # ============================================================
    "notifications.view": "عرض الإشعارات",
    "notifications.add": "إضافة إشعار",
    "notifications.edit": "تعديل الإشعارات",
    "notifications.delete": "حذف الإشعارات",

    # ============================================================
    # PERMISSIONS
    # ============================================================
    "permissions.view": "عرض الصلاحيات",
    "permissions.assign": "إسناد الصلاحيات",

    # ============================================================
    # PROFILE
    # ============================================================
    "profile.view": "عرض الملف الشخصي",
    "profile.edit": "تعديل الملف الشخصي",

    # ============================================================
    # PURCHASE ORDERS
    # ============================================================
    "purchase_orders.view": "عرض أوامر الشراء",
    "purchase_orders.add": "إضافة أمر شراء",
    "purchase_orders.edit": "تعديل أوامر الشراء",
    "purchase_orders.delete": "حذف أوامر الشراء",

    "purchase_orders.submit": "إرسال أمر شراء للاعتماد",
    "purchase_orders.approve": "اعتماد أمر شراء",
    "purchase_orders.reject": "رفض أمر شراء",
    "purchase_orders.override_approval": "تجاوز سلسلة الاعتماد",
    "purchase_orders.receive": "استلام أمر شراء",
    "purchase_orders.cancel": "إلغاء أمر شراء",
    "purchase_orders.close": "إغلاق أمر شراء",
    "purchase_orders.reopen": "إعادة فتح أمر شراء",
    "purchase_orders.return": "مرتجع أمر شراء",

    # ============================================================
    # ROLE PERMISSIONS
    # ============================================================
    "rolepermissions.view": "عرض صلاحيات الأدوار",
    "rolepermissions.assign": "إسناد صلاحيات للأدوار",

    # ============================================================
    # ROLES
    # ============================================================
    "roles.view": "عرض الأدوار",
    "roles.add": "إضافة دور",
    "roles.edit": "تعديل الأدوار",
    "roles.delete": "حذف الأدوار",
    "roles.create": "إنشاء دور",

    # ============================================================
    # SALES ORDERS (CRUD)
    # ============================================================
    "sales_orders.view": "عرض أوامر البيع",
    "sales_orders.add": "إضافة أمر بيع",
    "sales_orders.edit": "تعديل أوامر البيع",
    "sales_orders.delete": "حذف أمر بيع",

    # ============================================================
    # SALES ORDERS — WORKFLOW
    # ============================================================
    "sales_orders.submit": "إرسال أمر بيع للاعتماد",
    "sales_orders.approve": "اعتماد أمر بيع",
    "sales_orders.reject": "رفض أمر بيع",
    "sales_orders.override_approval": "تجاوز سلسلة الاعتماد",

    "sales_orders.cancel": "إلغاء أمر بيع",
    "sales_orders.close": "إغلاق أمر بيع",
    "sales_orders.reopen": "إعادة فتح أمر بيع",
    "sales_orders.return": "مرتجع أمر بيع",

    # ============================================================
    # SALES ORDERS — OPERATIONS
    # ============================================================
    "sales_orders.update_items": "تحديث أصناف أمر البيع",
    "sales_orders.update_prices": "تحديث أسعار أمر البيع",

    "sales_orders.ship": "شحن أمر بيع",
    "sales_orders.manage_delivery": "إدارة التوصيل",

    # ============================================================
    # SALES
    # ============================================================
    "sales.view": "عرض المبيعات",

    # ============================================================
    # SETTINGS
    # ============================================================
    "settings.view": "عرض الإعدادات",
    "settings.edit": "تعديل الإعدادات",

    # ============================================================
    # TAX COMPLIANCE (الامتثال الضريبي وقفل الفترات)
    # ============================================================
    "compliance.view": "عرض الإقرار الضريبي وسجل التدقيق",
    "compliance.manage": "إدارة إعدادات الضريبة وقفل الفترات المحاسبية",

    # ============================================================
    # SUPPLIERS
    # ============================================================
    "suppliers.view": "عرض الموردين",
    "suppliers.add": "إضافة مورد",
    "suppliers.edit": "تعديل الموردين",
    "suppliers.delete": "حذف الموردين",
    "suppliers.files.view": "عرض ملفات الموردين",
    "suppliers.files.upload": "رفع ملفات الموردين",
    "suppliers.files.delete": "حذف ملفات الموردين",
    # ============================================================
    # USER ROLES
    # ============================================================
    "userroles.view": "عرض أدوار المستخدمين",
    "userroles.add": "إضافة دور لمستخدم",
    "userroles.assign": "إسناد الأدوار للمستخدمين",

    # ============================================================
    # USERS
    # ============================================================
    "users.view": "عرض المستخدمين",
    "users.add": "إضافة مستخدم",
    "users.edit": "تعديل المستخدمين",
    "users.delete": "حذف المستخدمين",
    "users.terminate_sessions": "إنهاء جميع جلسات المستخدم",

    # ============================================================
    # WAREHOUSES
    # ============================================================
    "warehouses.view": "عرض المستودعات",
    "warehouses.add": "إضافة مستودع",
    "warehouses.edit": "تعديل المستودعات",
    "warehouses.delete": "حذف المستودعات",
    
# ============================================================
    # WAREHOUSE KEEPER (HOUSE KEEPER)
    # ============================================================
    "warehouse.pick": "سحب الأصناف (Picking)",
    "warehouse.pack": "تجهيز الطرود (Packing)",
    "warehouse.scan": "مسح الباركود (Scanning)",
    "warehouse.putaway": "إرجاع الأصناف للرفوف (Put-Away)",
    "warehouse.count": "جرد المخزون (Counting)",

    # ============================================================
    # ACCOUNTING — المحاسبة
    # ============================================================
    "accounting.view": "عرض المحاسبة",
    "accounting.add": "إضافة قيود وحسابات",
    "accounting.edit": "تعديل القيود والحسابات",
    "accounting.delete": "حذف القيود والحسابات",
    "accounting.post": "ترحيل وإلغاء القيود",
    "accounting.reports": "عرض التقارير المالية",

    # ============================================================
    # HR — الموارد البشرية
    # ============================================================
    "hr.view": "عرض الموارد البشرية",
    "hr.add": "إضافة موظفين وأقسام",
    "hr.edit": "تعديل بيانات الموظفين والأقسام",
    "hr.delete": "حذف بيانات الموظفين والأقسام",
    "hr.attendance.view": "عرض سجلات الحضور",
    "hr.attendance.edit": "تسجيل الحضور والغياب",
    "hr.leaves.view": "عرض الإجازات",
    "hr.leaves.approve": "اعتماد طلبات الإجازة",
    "hr.payroll.view": "عرض مسيرات الرواتب",
    "hr.payroll.run": "إنشاء مسيرات الرواتب",
    "hr.payroll.approve": "اعتماد مسيرات الرواتب",

}

# ============================================================
#   ROLE_ARABIC_MAP — تعريب الأدوار
# ============================================================

ROLE_ARABIC_MAP = {
    "Owner": "المالك",
    "General Manager": "المدير العام",
    "Sales Manager": "مدير المبيعات",
    "Sales Officer": "موظف المبيعات",
    "Procurement Manager": "مدير المشتريات",
    "Procurement Officer": "موظف المشتريات",
    "Warehouse Manager": "مدير المستودع",
    "Warehouse Keeper": "أمين المستودع",
    "Accountant": "المحاسب",
    "HR": "الموارد البشرية",
    "Viewer": "مشاهد",
    "System Owner": "مالك النظام",
}


# ============================================================
#   AUTO_PERMISSIONS
# ============================================================

AUTO_PERMISSIONS = list(ARABIC_MAP.keys())


# ============================================================
#   PERMISSION_MAP
# ============================================================

PERMISSION_MAP = {
    code: PermissionDefinition(
        code=code,
        arabic_name=ARABIC_MAP.get(code),
        module=code.split(".")[0],
        impact="IMPACT_LOW",
        sensitive=False,
        monitored=False,
        channel=f"CHANNEL_{code.split('.')[0].upper()}",
    )
    for code in AUTO_PERMISSIONS
}


# ============================================================
#   sync_permissions_to_db
# ============================================================

def sync_permissions_to_db():
    created = 0
    updated = 0

    for code, definition in PERMISSION_MAP.items():
        perm = Permission.query.filter_by(code=code).first()

        if not perm:
            # إنشاء صلاحية جديدة
            perm = Permission(
                code=definition.code,
                name=definition.code.replace(".", " ").title(),
                arabic_name=definition.arabic_name,
                description=f"Permission for {definition.code}",
                group=definition.module,
                intent=definition.intent,
                impact=definition.impact,
                sensitive=definition.sensitive,
                monitored=definition.monitored,
                channel=definition.channel,
            )
            db.session.add(perm)
            created += 1

        else:
            # تحديث دائم — مهما كان موجود سابقًا
            changed = False

            if perm.arabic_name != definition.arabic_name:
                perm.arabic_name = definition.arabic_name
                changed = True

            if perm.group != definition.module:
                perm.group = definition.module
                changed = True

            if perm.channel != definition.channel:
                perm.channel = definition.channel
                changed = True

            if changed:
                updated += 1

    db.session.commit()

    print(f"✔ Created: {created} permissions")
    print(f"✔ Updated: {updated} permissions (Arabic names + metadata synced)")

# ============================================================
#   backfill_inherited_permissions
#   صلاحيات جديدة تُسند للأدوار القائمة التي تملك صلاحية الأساس —
#   حتى لا تُقفل صفحة جديدة عن مالكي الشركات الحاليين. Idempotent.
# ============================================================

INHERITED_PERMISSIONS = {
    "compliance.manage": "accounting.post",   # من يرحّل قيداً يقفل فترة ويضبط الضريبة
    "compliance.view": "accounting.view",     # من يعرض المحاسبة يعرض الإقرار
}


def backfill_inherited_permissions():
    """يعيد عدد الإسنادات الجديدة (0 إذا كان كل شيء مسنداً)."""
    from rbac.models.permissions import Permission
    from rbac.models.rolepermissions import RolePermission

    granted = 0
    for new_code, base_code in INHERITED_PERMISSIONS.items():
        new_perm = Permission.query.filter_by(code=new_code).first()
        base_perm = Permission.query.filter_by(code=base_code).first()
        if not new_perm or not base_perm:
            continue
        holder_role_ids = [
            rp.role_id for rp in RolePermission.query.filter_by(permission_id=base_perm.id).all()
        ]
        already = {
            rp.role_id for rp in RolePermission.query.filter_by(permission_id=new_perm.id).all()
        }
        for rid in holder_role_ids:
            if rid in already:
                continue
            db.session.add(RolePermission(role_id=rid, permission_id=new_perm.id))
            granted += 1
    db.session.commit()
    return granted
