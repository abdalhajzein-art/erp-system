# utils/permission_map.py

# ============================
#   تعريف النية (Intent)
# ============================

class Intent:
    SEE = "INTENT_SEE"
    CHANGE = "INTENT_CHANGE"
    IMPACT = "INTENT_IMPACT"
    KNOWLEDGE = "INTENT_KNOWLEDGE"
    CONTROL = "INTENT_CONTROL"
    GOVERN = "INTENT_GOVERN"


# ============================
#   تعريف مستوى الأثر (Impact)
# ============================

class ImpactLevel:
    LOW = "IMPACT_LOW"
    MEDIUM = "IMPACT_MEDIUM"
    HIGH = "IMPACT_HIGH"
    CRITICAL = "IMPACT_CRITICAL"


# ============================
#   تعريف القناة (Channel)
# ============================

class Channel:
    SALES = "CHANNEL_SALES"
    STOCK = "CHANNEL_STOCK"
    FINANCE = "CHANNEL_FINANCE"
    USERS = "CHANNEL_USERS"
    ROLES = "CHANNEL_ROLES"
    SYSTEM = "CHANNEL_SYSTEM"
    ANALYTICS = "CHANNEL_ANALYTICS"


# ============================
#   تعريف الصلاحية (Permission)
# ============================

class PermissionDefinition:
    def __init__(self, code, intent, impact, channel, sensitive=False, monitored=False):
        self.code = code
        self.intent = intent
        self.impact = impact
        self.channel = channel
        self.sensitive = sensitive
        self.monitored = monitored


# ============================
#   صلاحيات الأصناف (Items)
# ============================

ITEMS_PERMISSIONS = [
    PermissionDefinition("ITEMS_VIEW", Intent.SEE, ImpactLevel.LOW, Channel.STOCK),
    PermissionDefinition("ITEMS_ADD", Intent.CHANGE, ImpactLevel.MEDIUM, Channel.STOCK),
    PermissionDefinition("ITEMS_EDIT", Intent.CHANGE, ImpactLevel.HIGH, Channel.STOCK, monitored=True),
    PermissionDefinition("ITEMS_DELETE", Intent.IMPACT, ImpactLevel.CRITICAL, Channel.STOCK, sensitive=True, monitored=True),
]


# ============================
#   صلاحيات المنتجات (قديمة)
# ============================

PRODUCT_PERMISSIONS = [
    PermissionDefinition("PRODUCT_VIEW", Intent.SEE, ImpactLevel.LOW, Channel.STOCK),
    PermissionDefinition("PRODUCT_ADD", Intent.CHANGE, ImpactLevel.MEDIUM, Channel.STOCK),
    PermissionDefinition("PRODUCT_EDIT", Intent.CHANGE, ImpactLevel.HIGH, Channel.STOCK, monitored=True),
    PermissionDefinition("PRODUCT_DELETE", Intent.IMPACT, ImpactLevel.CRITICAL, Channel.STOCK, sensitive=True, monitored=True),
    PermissionDefinition("PRODUCT_EXPORT", Intent.KNOWLEDGE, ImpactLevel.MEDIUM, Channel.ANALYTICS),
]


# ============================
#   صلاحيات العملاء
# ============================

CUSTOMER_PERMISSIONS = [
    PermissionDefinition("CUSTOMER_VIEW", Intent.SEE, ImpactLevel.LOW, Channel.SALES),
    PermissionDefinition("CUSTOMER_ADD", Intent.CHANGE, ImpactLevel.MEDIUM, Channel.SALES),
    PermissionDefinition("CUSTOMER_EDIT", Intent.CHANGE, ImpactLevel.HIGH, Channel.SALES, monitored=True),
    PermissionDefinition("CUSTOMER_DELETE", Intent.IMPACT, ImpactLevel.CRITICAL, Channel.SALES, sensitive=True, monitored=True),
    PermissionDefinition("CUSTOMER_EXPORT", Intent.KNOWLEDGE, ImpactLevel.MEDIUM, Channel.ANALYTICS),
]


# ============================
#   صلاحيات الموردين
# ============================

SUPPLIER_PERMISSIONS = [
    PermissionDefinition("SUPPLIER_VIEW", Intent.SEE, ImpactLevel.LOW, Channel.SALES),
    PermissionDefinition("SUPPLIER_ADD", Intent.CHANGE, ImpactLevel.MEDIUM, Channel.SALES),
    PermissionDefinition("SUPPLIER_EDIT", Intent.CHANGE, ImpactLevel.HIGH, Channel.SALES, monitored=True),
    PermissionDefinition("SUPPLIER_DELETE", Intent.IMPACT, ImpactLevel.CRITICAL, Channel.SALES, sensitive=True, monitored=True),
]


# ============================
#   صلاحيات المخزون
# ============================

INVENTORY_PERMISSIONS = [
    PermissionDefinition("INVENTORY_VIEW", Intent.SEE, ImpactLevel.LOW, Channel.STOCK),
    PermissionDefinition("INVENTORY_ADJUST", Intent.IMPACT, ImpactLevel.HIGH, Channel.STOCK, monitored=True),
    PermissionDefinition("INVENTORY_CORRECT", Intent.IMPACT, ImpactLevel.CRITICAL, Channel.STOCK, sensitive=True, monitored=True),
]


# ============================
#   صلاحيات أوامر الشراء
# ============================

PURCHASE_ORDERS_PERMISSIONS = [
    PermissionDefinition("PURCHASE_ORDERS_VIEW", Intent.SEE, ImpactLevel.LOW, Channel.STOCK),
    PermissionDefinition("PURCHASE_ORDERS_ADD", Intent.CHANGE, ImpactLevel.MEDIUM, Channel.STOCK),
    PermissionDefinition("PURCHASE_ORDERS_EDIT", Intent.CHANGE, ImpactLevel.HIGH, Channel.STOCK, monitored=True),
    PermissionDefinition("PURCHASE_ORDERS_DELETE", Intent.IMPACT, ImpactLevel.CRITICAL, Channel.STOCK, sensitive=True, monitored=True),
]


# ============================
#   صلاحيات أوامر البيع
# ============================

SALES_ORDERS_PERMISSIONS = [
    PermissionDefinition("SALES_ORDERS_VIEW", Intent.SEE, ImpactLevel.LOW, Channel.SALES),
    PermissionDefinition("SALES_ORDERS_ADD", Intent.CHANGE, ImpactLevel.MEDIUM, Channel.SALES),
    PermissionDefinition("SALES_ORDERS_EDIT", Intent.CHANGE, ImpactLevel.HIGH, Channel.SALES, monitored=True),
    PermissionDefinition("SALES_ORDERS_DELETE", Intent.IMPACT, ImpactLevel.CRITICAL, Channel.SALES, sensitive=True, monitored=True),
]


# ============================
#   صلاحيات الأدوار
# ============================

ROLE_PERMISSIONS = [
    PermissionDefinition("ROLES_VIEW", Intent.SEE, ImpactLevel.MEDIUM, Channel.ROLES),
    PermissionDefinition("ROLES_ADD", Intent.CONTROL, ImpactLevel.HIGH, Channel.ROLES, monitored=True),
    PermissionDefinition("ROLES_EDIT", Intent.CONTROL, ImpactLevel.CRITICAL, Channel.ROLES, sensitive=True, monitored=True),
    PermissionDefinition("ROLES_DELETE", Intent.GOVERN, ImpactLevel.CRITICAL, Channel.ROLES, sensitive=True, monitored=True),
]


# ============================
#   صلاحيات الصلاحيات
# ============================

PERMISSION_PERMISSIONS = [
    PermissionDefinition("PERMISSIONS_VIEW", Intent.SEE, ImpactLevel.MEDIUM, Channel.ROLES),
    PermissionDefinition("PERMISSIONS_ASSIGN", Intent.GOVERN, ImpactLevel.CRITICAL, Channel.ROLES, sensitive=True, monitored=True),
]


# ============================
#   صلاحيات ربط الأدوار بالصلاحيات
# ============================

ROLEPERMISSIONS_PERMISSIONS = [
    PermissionDefinition("ROLEPERMISSIONS_VIEW", Intent.SEE, ImpactLevel.MEDIUM, Channel.ROLES),
    PermissionDefinition("ROLEPERMISSIONS_ADD", Intent.GOVERN, ImpactLevel.CRITICAL, Channel.ROLES, sensitive=True, monitored=True),
    PermissionDefinition("ROLEPERMISSIONS_DELETE", Intent.GOVERN, ImpactLevel.CRITICAL, Channel.ROLES, sensitive=True, monitored=True),
]


# ============================
#   صلاحيات ربط المستخدمين بالأدوار
# ============================

USERROLES_PERMISSIONS = [
    PermissionDefinition("USERROLES_VIEW", Intent.SEE, ImpactLevel.MEDIUM, Channel.USERS),
    PermissionDefinition("USERROLES_ADD", Intent.CONTROL, ImpactLevel.HIGH, Channel.USERS, monitored=True),
    PermissionDefinition("USERROLES_DELETE", Intent.CONTROL, ImpactLevel.CRITICAL, Channel.USERS, sensitive=True, monitored=True),
]


# ============================
#   صلاحيات المستخدمين (النهائية)
# ============================

USER_PERMISSIONS = [
    PermissionDefinition("USERS_VIEW", Intent.SEE, ImpactLevel.MEDIUM, Channel.USERS),
    PermissionDefinition("USERS_ADD", Intent.CONTROL, ImpactLevel.HIGH, Channel.USERS, monitored=True),
    PermissionDefinition("USERS_EDIT", Intent.CONTROL, ImpactLevel.CRITICAL, Channel.USERS, sensitive=True, monitored=True),
    PermissionDefinition("USERS_DELETE", Intent.GOVERN, ImpactLevel.CRITICAL, Channel.USERS, sensitive=True, monitored=True),

    # الصلاحيات الجديدة
    PermissionDefinition("USERS_DISABLE", Intent.CONTROL, ImpactLevel.HIGH, Channel.USERS, monitored=True),
    PermissionDefinition("USERS_ACTIVATE", Intent.CONTROL, ImpactLevel.MEDIUM, Channel.USERS),
]


# ============================
#   صلاحيات الإعدادات
# ============================

SETTINGS_PERMISSIONS = [
    PermissionDefinition("SETTINGS_VIEW", Intent.SEE, ImpactLevel.HIGH, Channel.SYSTEM),
    PermissionDefinition("SETTINGS_EDIT", Intent.GOVERN, ImpactLevel.CRITICAL, Channel.SYSTEM, sensitive=True, monitored=True),
]


# ============================
#   صلاحيات السجلات
# ============================

LOGS_PERMISSIONS = [
    PermissionDefinition("LOGS_VIEW", Intent.KNOWLEDGE, ImpactLevel.CRITICAL, Channel.SYSTEM, sensitive=True, monitored=True),
]