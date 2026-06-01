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
@permission_required("SETTINGS_EDIT")
def api_update_section(section):
    data = request.get_json() or {}

    valid_sections = ["general", "company", "security", "notifications"]
    if section not in valid_sections:
        return jsonify({"ok": False, "error": "invalid_section"}), 400

    set_settings(data)
    return jsonify({"ok": True})
    
# ============================================================
#   AI Business Description Assistant — النسخة المحترفة
# ============================================================
@bp.post("/ai/chat")
@permission_required("settings.edit")
def ai_chat():
    data = request.get_json() or {}
    message = data.get("message", "").strip()
    mode = (data.get("mode") or "initial").strip()
    original_description = (data.get("original_description") or "").strip()

    if not message and mode == "initial":
        return jsonify({
            "ok": False,
            "reply": "يرجى كتابة وصف لنشاط الشركة.",
            "final_description": None,
            "next_mode": "initial"
        })

    from core.llm.engine import run_llm
    from core.knowledge_engine.loader import load_kg_lite

    kg_data = load_kg_lite()

    # --------------------------------------------------------
    # 1) المرحلة الأولى — فهم النشاط
    # --------------------------------------------------------
    if mode == "initial":
        prompt = f"""
أنت مساعد ذكاء اصطناعي داخل نظام ERP/CRM.

مهمتك:
- فهم نشاط الشركة فقط.
- عدم اختراع أي نشاط أو خدمة أو قطاع غير موجود في كلام المستخدم.
- عدم استخدام أي sub_sector غير موجود في بيانات الـ KG.
- إذا كان كلام المستخدم عاماً مثل: "مجال X" أو "تجارة X" أو "صناعة X" أو "زراعة X"، فهذا قطاع وليس نشاطاً.
- في هذه الحالة يجب طرح سؤال واحد قصير جداً لتحديد طبيعة النشاط (بيع، شراء، تصنيع، تأجير، صيانة، استيراد، تصدير…).
- السؤال يجب أن يكون بكلمتين أو ثلاث فقط، بدون شرح، بدون مقدمات، بدون إعادة صياغة كلام المستخدم.
- إذا كان النشاط واضحاً ومحدداً، اكتب الوصف الرسمي مباشرة.
- ممنوع الترحيب، ممنوع الشرح، ممنوع الجمل الطويلة.
- ممنوع إضافة أي معلومة غير موجودة في كلام المستخدم.
- الوصف الرسمي يجب أن يكون جملة واحدة أو جملتين فقط.

بيانات الـ KG:
{kg_data}

رسالة المستخدم:
{message}
"""

        ai_reply = run_llm(prompt, kg_data)

        return jsonify({
            "ok": True,
            "reply": ai_reply,
            "final_description": None,
            "next_mode": "final",
            "original_description": message
        })

    # --------------------------------------------------------
    # 2) المرحلة الثانية — كتابة الوصف النهائي
    # --------------------------------------------------------
    if mode == "final":
        if not original_description:
            original_description = message

        clarification = message

        prompt = f"""
أنت مساعد ذكاء اصطناعي داخل نظام ERP/CRM.

مهمتك:
- كتابة وصف رسمي مختصر جداً لنشاط الشركة.
- الوصف يجب أن يعتمد فقط على:
  1) الوصف الأول من المستخدم
  2) التوضيح الإضافي من المستخدم
- ممنوع اختراع أي نشاط أو خدمة غير مذكورة.
- ممنوع إضافة أي sub_sector غير موجود في الـ KG.
- ممنوع طرح أسئلة.
- ممنوع الترحيب.
- ممنوع الشرح.
- الوصف يجب أن يكون جملة واحدة أو جملتين فقط.

الوصف الأول:
{original_description}

التوضيح:
{clarification}

بيانات الـ KG:
{kg_data}

اكتب الوصف الآن فقط.
"""

        ai_reply = run_llm(prompt, kg_data)

        return jsonify({
            "ok": True,
            "reply": ai_reply.strip(),
            "final_description": ai_reply.strip(),
            "next_mode": "done"
        })

    return jsonify({
        "ok": False,
        "error": "invalid_mode",
        "next_mode": "initial"
    }), 400