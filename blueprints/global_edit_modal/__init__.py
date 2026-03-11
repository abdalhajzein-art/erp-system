from flask import Blueprint

global_edit_modal_bp = Blueprint(
    "global_edit_modal",
    __name__,
    url_prefix="/global-edit-modal"
)

from . import routes