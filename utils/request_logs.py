from flask import request
from utils.logs import add_log

def setup_request_logs(app):

    @app.before_request
    def log_request():
        path = request.path

        # تجاهل الملفات الثابتة
        if path.startswith("/static"):
            return

        # تجاهل API health checks
        if path in ["/favicon.ico", "/robots.txt"]:
            return

        add_log("VISIT", f"Path: {path}")