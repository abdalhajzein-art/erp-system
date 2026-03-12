# utils/permission_map.py

# ============================
#   Intent
# ============================

class Intent:
    SEE = "INTENT_SEE"
    CHANGE = "INTENT_CHANGE"
    IMPACT = "INTENT_IMPACT"
    KNOWLEDGE = "INTENT_KNOWLEDGE"
    CONTROL = "INTENT_CONTROL"
    GOVERN = "INTENT_GOVERN"


# ============================
#   Impact Level
# ============================

class ImpactLevel:
    LOW = "IMPACT_LOW"
    MEDIUM = "IMPACT_MEDIUM"
    HIGH = "IMPACT_HIGH"
    CRITICAL = "IMPACT_CRITICAL"


# ============================
#   Channel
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
#   Permission Definition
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
#   ITEMS
# ============================

ITEMS_PERMISSIONS = [
    PermissionDefinition("ITEMS_VIEW", Intent.SEE, ImpactLevel.LOW, Channel.STOCK),
    PermissionDefinition("ITEMS_ADD", Intent.CHANGE, ImpactLevel.MEDIUM, Channel.STOCK),
    PermissionDefinition("ITEMS_EDIT", Intent.CHANGE, ImpactLevel.HIGH, Channel.STOCK, monitored=True),
    PermissionDefinition("ITEMS_DELETE", Intent.IMPACT, ImpactLevel.CRITICAL, Channel.STOCK, sensitive=True, monitored=True),
]


# ============================
#   CUSTOMERS (fixed names)
# ============================

CUSTOMERS_PERMISSIONS = [
    PermissionDefinition("CUSTOMERS_VIEW", Intent.SEE, ImpactLevel.LOW, Channel.SALES),
    PermissionDefinition("CUSTOMERS_ADD", Intent.CHANGE, ImpactLevel.MEDIUM, Channel.SALES),
    PermissionDefinition("CUSTOMERS_EDIT", Intent.CHANGE, ImpactLevel.HIGH, Channel.SALES, monitored=True),
    PermissionDefinition("CUSTOMERS_DELETE", Intent.IMPACT, ImpactLevel.CRITICAL, Channel.SALES, sensitive=True, monitored=True),
    PermissionDefinition("CUSTOMERS_EXPORT", Intent.KNOWLEDGE, ImpactLevel.MEDIUM, Channel.ANALYTICS),
]


# ============================
#   SUPPLIERS (fixed names)
# ============================

SUPPLIERS_PERMISSIONS = [
    PermissionDefinition("SUPPLIERS_VIEW", Intent.SEE, ImpactLevel.LOW, Channel.SALES),
    PermissionDefinition("SUPPLIERS_ADD", Intent.CHANGE, ImpactLevel.MEDIUM, Channel.SALES),
    PermissionDefinition("SUPPLIERS_EDIT", Intent.CHANGE, ImpactLevel.HIGH, Channel.SALES, monitored=True),
    PermissionDefinition("SUPPLIERS_DELETE", Intent.IMPACT, ImpactLevel.CRITICAL, Channel.SALES, sensitive=True, monitored=True),
]


# ============================
#   INVENTORY
# ============================

INVENTORY_PERMISSIONS = [
    PermissionDefinition("INVENTORY_VIEW", Intent.SEE, ImpactLevel.LOW, Channel.STOCK),
    PermissionDefinition("INVENTORY_ADJUST", Intent.IMPACT, ImpactLevel.HIGH, Channel.STOCK, monitored=True),
    PermissionDefinition("INVENTORY_CORRECT", Intent.IMPACT, ImpactLevel.CRITICAL, Channel.STOCK, sensitive=True, monitored=True),
]


# ============================
#   STOCK (new)
# ============================

STOCK_PERMISSIONS = [
    PermissionDefinition("STOCK_VIEW", Intent.SEE, ImpactLevel.LOW, Channel.STOCK),
    PermissionDefinition("STOCK_EDIT", Intent.CHANGE, ImpactLevel.HIGH, Channel.STOCK, monitored=True),
]


# ============================
#   WAREHOUSES (new)
# ============================

WAREHOUSES_PERMISSIONS = [
    PermissionDefinition("WAREHOUSES_VIEW", Intent.SEE, ImpactLevel.LOW, Channel.STOCK),
    PermissionDefinition("WAREHOUSES_ADD", Intent.CHANGE, ImpactLevel.MEDIUM, Channel.STOCK),
    PermissionDefinition("WAREHOUSES_EDIT", Intent.CHANGE, ImpactLevel.HIGH, Channel.STOCK, monitored=True),
    PermissionDefinition("WAREHOUSES_DELETE", Intent.IMPACT, ImpactLevel.CRITICAL, Channel.STOCK, sensitive=True, monitored=True),
]


# ============================
#   PURCHASE ORDERS
# ============================

PURCHASE_ORDERS_PERMISSIONS = [
    PermissionDefinition("PURCHASE_ORDERS_VIEW", Intent.SEE, ImpactLevel.LOW, Channel.STOCK),
    PermissionDefinition("PURCHASE_ORDERS_ADD", Intent.CHANGE, ImpactLevel.MEDIUM, Channel.STOCK),
    PermissionDefinition("PURCHASE_ORDERS_EDIT", Intent.CHANGE, ImpactLevel.HIGH, Channel.STOCK, monitored=True),
    PermissionDefinition("PURCHASE_ORDERS_DELETE", Intent.IMPACT, ImpactLevel.CRITICAL, Channel.STOCK, sensitive=True, monitored=True),
]


# ============================
#   SALES ORDERS
# ============================

SALES_ORDERS_PERMISSIONS = [
    PermissionDefinition("SALES_ORDERS_VIEW", Intent.SEE, ImpactLevel.LOW, Channel.SALES),
    PermissionDefinition("SALES_ORDERS_ADD", Intent.CHANGE, ImpactLevel.MEDIUM, Channel.SALES),
    PermissionDefinition("SALES_ORDERS_EDIT", Intent.CHANGE, ImpactLevel.HIGH, Channel.SALES, monitored=True),
    PermissionDefinition("SALES_ORDERS_DELETE", Intent.IMPACT, ImpactLevel.CRITICAL, Channel.SALES, sensitive=True, monitored=True),
]


# ============================
#   SALES (reports)
# ============================

SALES_PERMISSIONS = [
    PermissionDefinition("SALES_VIEW", Intent.KNOWLEDGE, ImpactLevel.MEDIUM, Channel.ANALYTICS),
]


# ============================
#   FILES (new)
# ============================

FILES_PERMISSIONS = [
    PermissionDefinition("FILES_UPLOAD", Intent.CHANGE, ImpactLevel.MEDIUM, Channel.SYSTEM),
    PermissionDefinition("FILES_VIEW", Intent.SEE, ImpactLevel.LOW, Channel.SYSTEM),
]


# ============================
#   NOTIFICATIONS (new)
# ============================

NOTIFICATIONS_PERMISSIONS = [
    PermissionDefinition("NOTIFICATIONS_VIEW", Intent.SEE, ImpactLevel.LOW, Channel.SYSTEM),
    PermissionDefinition("NOTIFICATIONS_ADD", Intent.CHANGE, ImpactLevel.MEDIUM, Channel.SYSTEM),
    PermissionDefinition("NOTIFICATIONS_EDIT", Intent.CHANGE, ImpactLevel.HIGH, Channel.SYSTEM, monitored=True),
    PermissionDefinition("NOTIFICATIONS_DELETE", Intent.IMPACT, ImpactLevel.CRITICAL, Channel.SYSTEM, sensitive=True, monitored=True),
]


# ============================
#   ROLES
# ============================

ROLE_PERMISSIONS = [
    PermissionDefinition("ROLES_VIEW", Intent.SEE, ImpactLevel.MEDIUM, Channel.ROLES),
    PermissionDefinition("ROLES_ADD", Intent.CONTROL, ImpactLevel.HIGH, Channel.ROLES, monitored=True),
    PermissionDefinition("ROLES_EDIT", Intent.CONTROL, ImpactLevel.CRITICAL, Channel.ROLES, sensitive=True, monitored=True),
    PermissionDefinition("ROLES_DELETE", Intent.GOVERN, ImpactLevel.CRITICAL, Channel.ROLES, sensitive=True, monitored=True),
]


# ============================
#   PERMISSIONS
# ============================

PERMISSION_PERMISSIONS = [
    PermissionDefinition("PERMISSIONS_VIEW", Intent.SEE, ImpactLevel.MEDIUM, Channel.ROLES),
    PermissionDefinition("PERMISSIONS_ASSIGN", Intent.GOVERN, ImpactLevel.CRITICAL, Channel.ROLES, sensitive=True, monitored=True),
]


# ============================
#   ROLEPERMISSIONS
# ============================

ROLEPERMISSIONS_PERMISSIONS = [
    PermissionDefinition("ROLEPERMISSIONS_VIEW", Intent.SEE, ImpactLevel.MEDIUM, Channel.ROLES),
    PermissionDefinition("ROLEPERMISSIONS_ASSIGN", Intent.GOVERN, ImpactLevel.CRITICAL, Channel.ROLES, sensitive=True, monitored=True),
]


# ============================
#   USERROLES
# ============================

USERROLES_PERMISSIONS = [
    PermissionDefinition("USERROLES_VIEW", Intent.SEE, ImpactLevel.MEDIUM, Channel.USERS),
    PermissionDefinition("USERROLES_ADD", Intent.CONTROL, ImpactLevel.HIGH, Channel.USERS, monitored=True),
    PermissionDefinition("USERROLES_DELETE", Intent.CONTROL, ImpactLevel.CRITICAL, Channel.USERS, sensitive=True, monitored=True),
]


# ============================
#   USERS
# ============================

USER_PERMISSIONS = [
    PermissionDefinition("USERS_VIEW", Intent.SEE, ImpactLevel.MEDIUM, Channel.USERS),
    PermissionDefinition("USERS_ADD", Intent.CONTROL, ImpactLevel.HIGH, Channel.USERS, monitored=True),
    PermissionDefinition("USERS_EDIT", Intent.CONTROL, ImpactLevel.CRITICAL, Channel.USERS, sensitive=True, monitored=True),
    PermissionDefinition("USERS_DELETE", Intent.GOVERN, ImpactLevel.CRITICAL, Channel.USERS, sensitive=True, monitored=True),
    PermissionDefinition("USERS_DISABLE", Intent.CONTROL, ImpactLevel.HIGH, Channel.USERS, monitored=True),
    PermissionDefinition("USERS_ACTIVATE", Intent.CONTROL, ImpactLevel.MEDIUM, Channel.USERS),
]


# ============================
#   SETTINGS
# ============================

SETTINGS_PERMISSIONS = [
    PermissionDefinition("SETTINGS_VIEW", Intent.SEE, ImpactLevel.HIGH, Channel.SYSTEM),
    PermissionDefinition("SETTINGS_EDIT", Intent.GOVERN, ImpactLevel.CRITICAL, Channel.SYSTEM, sensitive=True, monitored=True),
]


# ============================
#   LOGS
# ============================

LOGS_PERMISSIONS = [
    PermissionDefinition("LOGS_VIEW", Intent.KNOWLEDGE, ImpactLevel.CRITICAL, Channel.SYSTEM, sensitive=True, monitored=True),
]


# ============================
#   ALL PERMISSIONS
# ============================

ALL_PERMISSION_GROUPS = (
    ITEMS_PERMISSIONS
    + CUSTOMERS_PERMISSIONS
    + SUPPLIERS_PERMISSIONS
    + INVENTORY_PERMISSIONS
    + STOCK_PERMISSIONS
    + WAREHOUSES_PERMISSIONS
    + PURCHASE_ORDERS_PERMISSIONS
    + SALES_ORDERS_PERMISSIONS
    + SALES_PERMISSIONS
    + FILES_PERMISSIONS
    + NOTIFICATIONS_PERMISSIONS
    + ROLE_PERMISSIONS
    + PERMISSION_PERMISSIONS
    + ROLEPERMISSIONS_PERMISSIONS
    + USERROLES_PERMISSIONS
    + USER_PERMISSIONS
    + SETTINGS_PERMISSIONS
    + LOGS_PERMISSIONS
)

PERMISSION_MAP = {p.code: p for p in ALL_PERMISSION_GROUPS}