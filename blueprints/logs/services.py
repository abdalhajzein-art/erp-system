from models.logs import Log


# ============================
# LIST LOGS
# ============================
def list_logs():
    return Log.query.order_by(Log.id.desc()).all()