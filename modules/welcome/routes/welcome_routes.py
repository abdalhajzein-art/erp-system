from flask import Blueprint, render_template
from flask_login import login_required
from modules.welcome.services.services import get_dashboard_stats

bp = Blueprint(
    "welcome",
    __name__,
    url_prefix="/welcome",
    template_folder="../templates/welcome"
)

@bp.route("/")
@login_required
def welcome_page():
    stats = get_dashboard_stats()

    return render_template(
        "welcome/welcome.html",
        stats=stats
    )