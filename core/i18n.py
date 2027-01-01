# ============================================================
#   Zero-Dependency Bilingual i18n Engine (Arabic RTL / English LTR)
# ============================================================

from flask import session

SUPPORTED_LANGS = ("ar", "en")

TRANSLATIONS = {
    "en": {
        # Navigation & Sidebar
        "nav.logout": "Sign Out",
        "nav.switch_lang": "العربية",
        "nav.admin_relations": "Administration & Relationships",
        "nav.sales_operations": "Sales & Operations",
        "nav.finance_hr": "Finance & Human Resources",
        "nav.owner_zone": "System Owner Zone",
        "nav.owner_dashboard": "Owner Dashboard",
        "nav.manage_companies": "Companies",
        "nav.create_company": "New Company",
        "nav.billing": "Billing & Plans",
        "nav.compliance": "Tax & ZATCA",
        "nav.import_center": "Excel / CSV Import",
        "nav.dashboard": "Dashboard",
        "nav.work": "My Work",
        "nav.users": "Users",
        "nav.rbac": "Roles & Permissions",
        "nav.roles": "Roles",
        "nav.permissions": "Permissions",
        "nav.userroles": "User Roles",
        "nav.rolepermissions": "Role Permissions",
        "nav.customers": "Customers",
        "nav.suppliers": "Suppliers",
        "nav.items": "Products",
        "nav.pos": "Point of Sale (POS)",
        "nav.sales_orders": "Sales Orders",
        "nav.purchase_orders": "Purchase Orders",
        "nav.shipments": "Shipments",
        "nav.inventory_hub": "Inventory Hub",
        "nav.notifications": "Notifications",
        "nav.expenses": "Expenses",
        "nav.accounting": "Accounting",
        "nav.accounting_dashboard": "Accounting Overview",
        "nav.chart_of_accounts": "Chart of Accounts",
        "nav.vouchers": "Receipt / Payment",
        "nav.journal": "Journal Entries",
        "nav.trial_balance": "Trial Balance",
        "nav.income_statement": "Income Statement",
        "nav.balance_sheet": "Balance Sheet",
        "work.eyebrow": "WORKSPACE",
        "work.title": "My Work",
        "work.subtitle": "Approvals and operational decisions that need your attention, in one queue.",
        "work.open_items": "Items awaiting action",
        "work.summary": "Work summary",
        "work.all": "All work",
        "work.sales": "Sales",
        "work.sales_approval": "Approve sales order",
        "work.purchases": "Purchasing",
        "work.purchase_approval": "Approve purchase order",
        "work.people": "People",
        "work.leave_approval": "Review leave request",
        "work.customer": "Customer",
        "work.supplier": "Supplier",
        "work.items": "Tasks",
        "work.open": "Open task",
        "work.limit_note": "Showing up to 200 oldest open tasks per category.",
        "work.filter_empty": "There are no tasks in this category.",
        "work.empty_title": "You are all caught up.",
        "work.empty": "There are no approvals waiting for you right now.",
        # Common UI
        "common.brand": "DNA ERP",
        "common.save": "Save",
        "common.cancel": "Cancel",
        "common.close": "Close",
        "common.delete": "Delete",
        "common.filter": "Filter",
        "common.reset": "Reset",
        "common.search": "Search",
        "common.status": "Status",
        "common.date": "Date",
        "common.notes": "Notes",
        "common.total": "Total",
        # Statuses
        "status.draft": "Draft",
        "status.pending": "Pending",
        "status.confirmed": "Confirmed",
        "status.approved": "Approved",
        "status.posted": "Posted",
        "status.cancelled": "Cancelled",
        "status.rejected": "Rejected",
        # Auth
        "auth.login_title": "Sign In",
        "auth.identifier": "Email or Username",
        "auth.password": "Password",
        "auth.submit": "Sign In",
        "auth.forgot": "Forgot password?",
        "auth.register_company": "Create a new company",
    }
}


def get_lang() -> str:
    lang = (session.get("lang") or "ar").lower()
    return lang if lang in SUPPORTED_LANGS else "ar"


def get_dir() -> str:
    return "ltr" if get_lang() == "en" else "rtl"


def t(key: str, default: str = "") -> str:
    lang = get_lang()
    if lang == "ar":
        return default or key
    return TRANSLATIONS.get(lang, {}).get(key, default or key)
