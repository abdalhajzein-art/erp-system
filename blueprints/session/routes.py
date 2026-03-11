from flask import Blueprint, render_template
from .services import get_session_info

bp = Blueprint("session", __name__, url_prefix="/session")


@bp.route("/")
def session_home():
    session_info = get_session_info()
    return render_template("settings/session.html", session=session_info)