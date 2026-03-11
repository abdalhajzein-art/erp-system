from utils.logs import add_log

def setup_error_logs(app):

    @app.errorhandler(Exception)
    def handle_error(e):
        add_log("ERROR", str(e))
        return "حدث خطأ في النظام", 500