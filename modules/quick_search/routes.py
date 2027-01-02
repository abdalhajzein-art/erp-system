# -*- coding: utf-8 -*-
"""مسار البحث السريع — `GET /api/quick-search?q=<نص>`.

العزل: المستأجر من الجلسة فقط (g.current_tenant_id) ولا يُقبل من معاملات الطلب.
الصلاحية: كل مجموعة نتائج تُخضع لصلاحية العرض الخاصة بوحدتها؛ من لا يملك صلاحية
لا يرى مجموعة أصلًا (لا تُعاد فارغة فحسب، بل تُحذف من الاستجابة).
"""
from flask import Blueprint, g, jsonify, request
from flask_login import current_user, login_required

from modules.quick_search.services import MAX_QUERY, quick_search

bp = Blueprint("quick_search_api", __name__, url_prefix="/api/quick-search")

GROUP_PERMISSIONS = {
    "customers": ("customers.view",),
    "items": ("items.view",),
    "suppliers": ("suppliers.view",),
    "sales_orders": ("sales_orders.view", "sales_orders.ship", "sales_orders.manage_delivery", "sales_orders.close"),
    "purchase_orders": ("purchase_orders.view", "purchase_orders.receive"),
}


def _can(any_of) -> bool:
    can = getattr(current_user, "can", None)
    if not callable(can):
        return False
    return any(bool(can(p)) for p in any_of)


def _session_tenant_id():
    tid = getattr(g, "current_tenant_id", None)
    if tid is None:
        tid = getattr(current_user, "tenant_id", None)
    return int(tid) if tid is not None else None


def allowed_groups():
    """المجموعات المسموحة للمستخدم الحالي (تُستخدم في الاختبار أيضًا)."""
    return [g for g, perms in GROUP_PERMISSIONS.items() if _can(perms)]


@bp.get("")
@login_required
def api_quick_search():
    tenant_id = _session_tenant_id()
    if tenant_id is None:
        return jsonify({"ok": False, "error": "لا توجد شركة مرتبطة بالجلسة"}), 403

    raw = request.args.get("q", "")
    if len(raw) > MAX_QUERY:
        raw = raw[:MAX_QUERY]
    groups = allowed_groups()
    if not groups:
        return jsonify({"ok": True, "query": raw.strip(), "groups": {}})

    payload = quick_search(tenant_id, raw, groups=groups)
    return jsonify({"ok": True, **payload})
