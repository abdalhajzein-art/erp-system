from flask import Blueprint, request, jsonify
from utils.access_control import require_auth, permission_required

from blueprints.settings.services import (
    get_settings,
    set_settings,
)

bp = Blueprint("settings_api", __name__, url_prefix="/api/settings")


# ============================================================
#   1) جلب كل الإعدادات (General + Company + Security + Notifications)
# ============================================================
@bp.get("")
@require_auth
@permission_required("SETTINGS_VIEW")
def api_get_all_settings():
    settings = get_settings({})
    return jsonify({"ok": True, "settings": settings})


# ============================================================
#   2) جلب إعدادات قسم معيّن
# ============================================================
@bp.get("/<section>")
@require_auth
@permission_required("SETTINGS_VIEW")
def api_get_section(section):
    defaults = {
        "general": {
            "system_name": "ERP System",
            "language": "ar",
            "timezone": "Asia/Damascus",
        },
        "company": {
            "company_name": "",
            "company_address": "",
            "company_phone": "",
        },
        "security": {
            "password_min_length": "8",
            "session_timeout": "30",
            "max_login_attempts": "5",
        },
        "notifications": {
            "notify_email": "",
            "notify_enabled": "off",
            "notify_sound": "default",
        }
    }

    if section not in defaults:
        return jsonify({"ok": False, "error": "invalid_section"}), 400

    settings = get_settings(defaults[section])
    return jsonify({"ok": True, "settings": settings})


# ============================================================
#   3) تحديث إعدادات قسم معيّن
# ============================================================
@bp.put("/<section>")
@require_auth
@permission_required("SETTINGS_EDIT")
def api_update_section(section):
    data = request.get_json() or {}

    valid_sections = ["general", "company", "security", "notifications"]
    if section not in valid_sections:
        return jsonify({"ok": False, "error": "invalid_section"}), 400

    set_settings(data)
    return jsonify({"ok": True})