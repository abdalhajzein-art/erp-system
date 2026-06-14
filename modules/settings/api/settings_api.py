from flask import Blueprint, request, jsonify
from rbac.middleware.access_control import permission_required

from modules.settings.services.services import (
    get_settings,
    set_settings,
)

bp = Blueprint("settings_api", __name__, url_prefix="/api/settings")


# ============================================================
#   1) جلب كل الإعدادات (General + Company + Security + Notifications)
# ============================================================
@bp.get("")
@permission_required("settings.view")
def api_get_all_settings():
    settings = get_settings({})
    return jsonify({"ok": True, "settings": settings})


# ============================================================
#   2) جلب إعدادات قسم معيّن
# ============================================================
@bp.get("/<section>")
@permission_required("settings.view")
def api_get_section(section):
    defaults = {
        "general": {
            "system_name": "ERP System",
            "language": "ar",
            "timezone": "Asia/Damascus",
        },
        "company": {
            "legal_name": "",
            "display_name": "",
            "tax_id": "",
            "business_description": "",
            "entity_type": "company",
            "country": "",
            "currency": "",
            "business_model": "",
            "business_path": "",
            "has_inventory": "no",
            "needs_crm": "no",
            "needs_pos": "no"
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
#   3) تحديث إعدادات قسم معيّن (محصن هندسياً بفلترة صارمة للبيانات)
# ============================================================
@bp.put("/<section>")
@permission_required("SETTINGS_EDIT")
def api_update_section(section):
    raw_data = request.get_json() or {}

    valid_sections = ["general", "company", "security", "notifications"]
    if section not in valid_sections:
        return jsonify({"ok": False, "error": "invalid_section"}), 400

    # 🛡️ نظام الفلترة والأمان الاستراتيجي للباك إند (Data Whitelisting)
    # نحدد بدقة ما يحق للمستخدم تعديله حراً، وما يُمنع تعديله لمنع كسر الجداول وقواعد البيانات
    filtered_data = {}

    if section == "company":
        # الحقول المسموح بتعديلها حراً دون المساس بالـ DNA والهيكلية التحتية
        allowed_keys = ["legal_name", "display_name", "tax_id", "business_description"]
        for key in allowed_keys:
            if key in raw_data:
                filtered_data[key] = raw_data[key]
                
        # إذا كانت الداتا المفلترة فارغة تماماً، نتجنب الحفظ الأعمى
        if not filtered_data:
            return jsonify({"ok": True, "message": "no_updatable_fields_provided"})
    else:
        # باقي الأقسام مثل الحماية والإشعارات نتركها تعمل كالمعتاد لعدم ارتباطها بالـ DNA المعماري للشركة
        filtered_data = raw_data

    # تمرير البيانات الآمنة والمفلترة فقط لقاعدة البيانات
    set_settings(filtered_data)
    return jsonify({"ok": True})


# ============================================================
#   4) مسار الذكاء الاصطناعي (تم قفله وتأمينه لحماية ميثاق الـ DNA الحلي)
# ============================================================
@bp.post("/ai/chat")
@permission_required("settings.edit")
def ai_chat():
    return jsonify({
        "ok": False,
        "reply": "عذراً، ميزة محاكاة الـ DNA عبر المساعد الصوتي مقفلة حالياً لضمان استقرار البنية التحتية للمنشأة.",
        "final_description": None,
        "next_mode": "done"
    }), 403
