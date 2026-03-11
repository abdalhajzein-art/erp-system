from flask import Blueprint, render_template
from utils.auth_middleware import login_required
from utils.access_control import permission_required

from .services import (
    get_risky_users,
    get_sensitive_usage,
    get_denied_attempts,
    get_channel_stats,
    list_users,
)

bp = Blueprint("behavior", __name__, url_prefix="/behavior")


@bp.route("/")
@login_required
@permission_required("LOGS_VIEW")
def dashboard():

    risky_users = get_risky_users()
    sensitive_usage = get_sensitive_usage()
    denied_attempts = get_denied_attempts()
    channel_stats = get_channel_stats()
    users = list_users()

    return render_template(
        "behavior/dashboard.html",
        risky_users=risky_users,
        sensitive_usage=sensitive_usage,
        denied_attempts=denied_attempts,
        channel_stats=channel_stats,
        users=users
    )