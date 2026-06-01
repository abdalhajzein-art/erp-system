from flask import Blueprint, render_template
from flask_login import login_required

cycle_count_pages = Blueprint("cycle_count_pages", __name__, url_prefix="/cycle-count")


@cycle_count_pages.route("/")
@login_required
def index():
    return render_template("cycle_count/index.html")