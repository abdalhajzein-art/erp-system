from flask import Blueprint, render_template
from utils.auth_middleware import login_required

from .services import get_dashboard_stats

bp = Blueprint("welcome", __name__, url_prefix="/welcome")


@bp.route("/")
@login_required
def welcome_page():
    stats = get_dashboard_stats()

    return render_template(
        "main/welcome.html",
        **stats
    )