# -*- coding: utf-8 -*-
"""مسار التنبيهات الذكية — JSON للوحة المشتركة (dashboard ومركز المخزون).

العزل: المستأجر من الجلسة فقط (g.current_tenant_id)، ولا يُقبل من معاملات الطلب.
الصلاحية: من يرى المخزون أو لوحة التحكم يرى التنبيهات (كلاهما يعرض اللوحة).
"""
from flask import Blueprint, g, jsonify
from flask_login import current_user, login_required

from modules.alerts.services.smart_alerts import build_smart_alerts

bp = Blueprint("alerts_api", __name__, url_prefix="/api/alerts")

MAX_LIMIT = 50
DEFAULT_LIMIT = 12


def _can_view_alerts() -> bool:
    can = getattr(current_user, "can", None)
    if not callable(can):
        return False
    return bool(can("inventory.view") or can("dashboard.view"))


def _session_tenant_id():
    tid = getattr(g, "current_tenant_id", None)
    if tid is None:
        tid = getattr(current_user, "tenant_id", None)
    return int(tid) if tid is not None else None


@bp.get("/smart")
@login_required
def api_smart_alerts():
    if not _can_view_alerts():
        return jsonify({"ok": False, "error": "forbidden"}), 403

    tenant_id = _session_tenant_id()
    if tenant_id is None:
        return jsonify({"ok": False, "error": "لا توجد شركة مرتبطة بالجلسة"}), 403

    try:
        limit = int(request_limit())
    except ValueError:
        limit = DEFAULT_LIMIT

    payload = build_smart_alerts(tenant_id, limit=limit)
    return jsonify({"ok": True, **payload})


def request_limit():
    from flask import request

    raw = request.args.get("limit")
    if raw is None:
        return DEFAULT_LIMIT
    value = int(raw)
    return max(1, min(value, MAX_LIMIT))
