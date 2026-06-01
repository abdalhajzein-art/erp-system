from flask import session

# ============================================================
#   TENANT HELPERS
# ============================================================

TENANT_SESSION_KEY = "current_tenant_id"
IMPERSONATE_USER_KEY = "impersonate_original_user_id"


def current_tenant_id():
    """
    يرجّع tenant_id الحالي من الـ session.
    """
    return session.get(TENANT_SESSION_KEY)


def set_current_tenant_id(tenant_id):
    """
    يضبط tenant_id داخل الـ session.
    """
    session[TENANT_SESSION_KEY] = tenant_id


def clear_current_tenant():
    """
    يحذف tenant_id من الـ session (عند الخروج من impersonation).
    """
    session.pop(TENANT_SESSION_KEY, None)


def is_impersonating():
    """
    هل المستخدم داخل impersonation؟
    """
    return session.get(IMPERSONATE_USER_KEY) is not None


def set_impersonation(original_user_id):
    """
    حفظ المستخدم الأصلي قبل impersonation.
    """
    session[IMPERSONATE_USER_KEY] = original_user_id


def clear_impersonation():
    """
    حذف بيانات impersonation.
    """
    session.pop(IMPERSONATE_USER_KEY, None)