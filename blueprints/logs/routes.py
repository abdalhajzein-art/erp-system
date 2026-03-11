from flask import Blueprint, render_template
from utils.auth_middleware import login_required
from utils.access_control import permission_required

from .services import list_logs

bp = Blueprint("logs", __name__, url_prefix="/logs")


# ============================
#   عرض السجلات
# ============================
@bp.route("/")
@login_required
@permission_required("LOGS_VIEW")
def index():
    logs = list_logs()
    return render_template("logs/index.html", logs=logs)