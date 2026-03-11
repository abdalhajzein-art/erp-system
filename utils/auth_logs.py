from utils.logs import add_log

def setup_auth_logs(app):

    @app.errorhandler(401)
    def unauthorized(e):
        add_log("UNAUTHORIZED", "محاولة دخول غير مصرح")
        return "غير مصرح", 401

    @app.errorhandler(403)
    def forbidden(e):
        add_log("FORBIDDEN", "محاولة وصول ممنوع")
        return "ممنوع", 403