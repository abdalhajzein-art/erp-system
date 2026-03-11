from extensions import db
from models.notifications import Notification


# ============================
# LIST
# ============================
def list_notifications():
    return Notification.query.order_by(Notification.created_at.desc()).all()


# ============================
# GET ONE
# ============================
def get_notification(notification_id):
    return Notification.query.get_or_404(notification_id)


# ============================
# CREATE
# ============================
def create_notification(data):
    title = data.get("title")
    message = data.get("message")
    type_ = data.get("type")

    if not title:
        raise ValueError("title_required")

    notif = Notification(
        title=title,
        message=message,
        type=type_
    )

    db.session.add(notif)
    db.session.commit()

    return notif.id


# ============================
# UPDATE
# ============================
def update_notification(notification_id, data):
    notif = Notification.query.get_or_404(notification_id)

    title = data.get("title")
    if not title:
        raise ValueError("title_required")

    notif.title = title
    notif.message = data.get("message")
    notif.type = data.get("type")

    db.session.commit()
    return True


# ============================
# DELETE
# ============================
def delete_notification(notification_id):
    notif = Notification.query.get_or_404(notification_id)
    db.session.delete(notif)
    db.session.commit()
    return True