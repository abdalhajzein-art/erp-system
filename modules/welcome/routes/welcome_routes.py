import os
from flask import Blueprint, render_template
from flask_login import login_required

# حدد المسار النسبي الصحيح لمجلد الموديول
module_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

bp = Blueprint(
    "welcome",
    __name__,
    url_prefix="/welcome",
    template_folder=os.path.join(module_dir, "templates"),
    static_folder=os.path.join(module_dir, "static") # 👈 هذا السطر هو مفتاح الحل
)

@bp.route("/")
@login_required
def welcome_page():
    # ... كودك الحالي
    return render_template("welcome/welcome.html")
