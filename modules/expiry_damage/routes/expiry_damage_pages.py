from flask import Blueprint, render_template
from flask_login import login_required

expiry_damage_pages = Blueprint("expiry_damage_pages", __name__, url_prefix="/expiry-damage")


@expiry_damage_pages.route("/")
@login_required
def index():
    return render_template("expiry_damage/index.html")