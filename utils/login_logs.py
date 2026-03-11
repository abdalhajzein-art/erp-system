from flask_login import user_logged_in, user_logged_out
from utils.logs import add_log


def setup_login_logs(app):

    @user_logged_in.connect_via(app)
    def _after_login(sender, user):
        add_log("LOGIN", f"User: {user.username}")

    @user_logged_out.connect_via(app)
    def _after_logout(sender, user):
        add_log("LOGOUT", f"User: {user.username}")