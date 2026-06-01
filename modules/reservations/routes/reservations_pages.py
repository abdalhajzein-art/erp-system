from flask import Blueprint, render_template

bp = Blueprint(
    "reservations",          # ← اسم blueprint لازم يطابق اسم الموديول
    __name__,
    url_prefix="/reservations",
    static_folder="static",
    template_folder="templates"
)

@bp.route("/")
def index():
    return render_template("reservations/index.html")