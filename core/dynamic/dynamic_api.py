from flask import Blueprint, request
from core.dynamic.renderer import DynamicRenderer

bp = Blueprint("dynamic_api", __name__, url_prefix="/dynamic")

@bp.post("/render")
def api_render_dynamic():
    data = request.get_json() or {}
    ui = data.get("ui_profile", {})
    fields = data.get("fields", {})

    # 🟩 إنشاء الريندرر
    renderer = DynamicRenderer()

    # 🟩 تمرير الـ KG للريندرر (مهم جداً لدعم options_ref)
    # إذا الـ KG موجود ضمن الطلب (مثل service_modal)
    if "kg" in data:
        renderer.kg = data["kg"]
    else:
        renderer.kg = {}

    # 🟩 توليد المودال الديناميكي
    html = renderer.render_dynamic_modal("الخدمات", ui, fields)

    return html