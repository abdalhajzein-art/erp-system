from extensions import db
from modules.notifications.models.notifications_model import Notification
from rbac.models.users import User

# ============================================================
#   HELPERS — جلب المستخدمين حسب الدور أو الصلاحية
# ============================================================

def get_users_by_role(role_name):
    return User.query.filter(User.roles.any(name=role_name)).all()

def get_users_by_permission(permission_code):
    return [u for u in User.query.all() if u.can(permission_code)]

def get_owner_users():
    return User.query.filter_by(is_owner=True).all()


# ============================================================
#   TARGETS — PURCHASE ORDERS
# ============================================================

def targets_for_submit(po):
    return (
        get_users_by_permission("purchase_orders.approve") +
        get_users_by_role("Accountant") +
        [po.created_by_user]
    )

def targets_for_approve(po):
    return (
        [po.created_by_user] +
        get_users_by_role("Accountant") +
        get_users_by_role("Warehouse")
    )

def targets_for_reject(po):
    return [po.created_by_user]

def targets_for_receive(po):
    return (
        [po.created_by_user] +
        get_users_by_role("Manager") +
        get_users_by_role("Accountant")
    )

def targets_for_cancel(po):
    return (
        [po.created_by_user] +
        get_users_by_role("Manager") +
        get_owner_users()
    )

def targets_for_close(po):
    return (
        [po.created_by_user] +
        get_users_by_role("Manager") +
        get_owner_users()
    )


# ============================================================
#   TARGETS — SALES ORDERS
# ============================================================

def so_targets_submit(so):
    return (
        get_users_by_role("Manager") +
        get_users_by_role("Finance") +
        get_users_by_role("Owner") +
        [so.created_by]
    )

def so_targets_approve(so):
    return (
        [so.created_by] +
        get_users_by_role("Sales Manager") +
        get_users_by_role("Warehouse Manager") +
        get_users_by_role("Finance") +
        get_users_by_role("Owner")
    )

def so_targets_reject(so):
    return (
        [so.created_by] +
        get_users_by_role("Sales Manager") +
        get_users_by_role("Owner")
    )

def so_targets_ship(so):
    return (
        [so.created_by] +
        get_users_by_role("Sales Manager") +
        get_users_by_role("Warehouse Manager") +
        get_users_by_role("Warehouse Keeper") +
        get_users_by_role("Owner")
    )

def so_targets_cancel(so):
    return (
        [so.created_by] +
        get_users_by_role("Sales Manager") +
        get_users_by_role("Owner")
    )

def so_targets_close(so):
    return (
        [so.created_by] +
        get_users_by_role("Sales Manager") +
        get_users_by_role("Owner")
    )

def so_targets_reopen(so):
    return (
        [so.created_by] +
        get_users_by_role("Sales Manager") +
        get_users_by_role("Owner")
    )


# ============================================================
#   TARGETS — PURCHASE APPROVAL CHAIN
# ============================================================

def targets_for_step_approved(po):
    return (
        [po.created_by_user] +
        get_users_by_role("Finance") +
        get_users_by_role("Owner")
    )

def targets_for_step_rejected(po):
    return (
        [po.created_by_user] +
        get_users_by_role("Manager") +
        get_owner_users()
    )

def targets_for_chain_completed(po):
    return (
        [po.created_by_user] +
        get_owner_users() +
        get_users_by_role("Finance") +
        get_users_by_role("Manager")
    )

def targets_for_chain_overridden(po):
    return (
        [po.created_by_user] +
        get_owner_users() +
        get_users_by_role("Manager")
    )


# ============================================================
#   INVENTORY NOTIFICATIONS
# ============================================================

def inventory_targets(tenant_id):
    return (
        get_users_by_role("Warehouse Manager") +
        get_users_by_role("Warehouse Keeper") +
        get_users_by_role("Owner")
    )

from flask_login import current_user
from modules.items.models.items_model import Item
from modules.warehouses.models.warehouses_model import Warehouse

def notify_inventory(operation, payload, result):
    if result is None:
        return False

    item_id = payload.get("item_id")
    warehouse_id = payload.get("warehouse_id")
    qty = payload.get("qty")

    item = Item.query.get(item_id) if item_id else None
    warehouse = Warehouse.query.get(warehouse_id) if warehouse_id else None

    item_name = item.name if item else f"صنف رقم {item_id}"
    warehouse_name = warehouse.name if warehouse else f"مستودع رقم {warehouse_id}"

    user_name = getattr(current_user, "name", None) or getattr(current_user, "username", "مستخدم")

    if operation == "receiving":
        title = "استلام مخزون جديد"
        message = f"{user_name} قام باستلام {qty} من ({item_name}) في ({warehouse_name})."

    elif operation in ("shipment", "expiry_damage"):
        title = "صرف مخزون"
        message = f"{user_name} قام بصرف {qty} من ({item_name}) من ({warehouse_name})."

    elif operation == "reservation":
        title = "حجز مخزون"
        message = f"{user_name} قام بحجز {qty} من ({item_name}) في ({warehouse_name})."

    elif operation == "unreservation":
        title = "إلغاء حجز"
        message = f"{user_name} قام بإلغاء حجز {qty} من ({item_name}) في ({warehouse_name})."

    elif operation == "adjustment":
        title = "تعديل مخزون"
        message = f"{user_name} قام بتعديل مخزون ({item_name}) في ({warehouse_name}) بمقدار {qty}."

    elif operation == "correction":
        title = "تصحيح مخزون"
        message = f"{user_name} قام بتصحيح مخزون ({item_name}) في ({warehouse_name})."

    elif operation == "cycle_count":
        title = "جرد مخزون"
        message = f"{user_name} قام بجرد ({item_name}) في ({warehouse_name})."

    elif operation == "transfer":
        title = "تحويل مخزون"
        message = f"{user_name} قام بتحويل {qty} من ({item_name}) بين المستودعات."

    elif operation == "reversal":
        title = "عكس حركة مخزون"
        message = f"{user_name} قام بعكس حركة مخزون للصنف ({item_name})."

    else:
        return False

    targets = inventory_targets(payload.get("tenant_id"))

    for user in targets:
        notif = Notification(
            user_id=user.id,
            title=title,
            message=message,
            type="info",
            category="inventory",
            priority="normal",
            object_id=getattr(result, "id", None),
            link=None
        )
        db.session.add(notif)

    db.session.commit()
    return True


# ============================================================
#   SUPPLIERS NOTIFICATIONS
# ============================================================

def supplier_targets():
    return (
        get_users_by_role("Owner") +
        get_users_by_role("Manager") +
        get_users_by_role("Accountant")
    )

def notify_supplier(event, supplier):
    if not supplier:
        return False

    name = supplier.name or f"مورد رقم {supplier.id}"

    if event == "created":
        title = "إضافة مورد جديد"
        message = f"تم إضافة المورد ({name}) إلى النظام."

    elif event == "updated":
        title = "تعديل بيانات مورد"
        message = f"تم تعديل بيانات المورد ({name})."

    elif event == "deleted":
        title = "حذف مورد"
        message = f"تم حذف المورد ({name}) من النظام."

    else:
        return False

    targets = supplier_targets()

    for user in targets:
        notif = Notification(
            user_id=user.id,
            title=title,
            message=message,
            type="info",
            category="supplier",
            priority="normal",
            object_id=supplier.id,
            link=f"/suppliers/{supplier.id}"
        )
        db.session.add(notif)

    db.session.commit()
    return True


# ============================================================
#   CUSTOMERS NOTIFICATIONS
# ============================================================

def customer_targets():
    return (
        get_users_by_role("Owner") +
        get_users_by_role("Manager") +
        get_users_by_role("Sales Manager") +
        get_users_by_role("Sales")
    )

def notify_customer(event, customer, extra=None):
    if not customer:
        return False

    name = customer.name or f"عميل رقم {customer.id}"

    if event == "created":
        title = "إضافة عميل جديد"
        message = f"تم إضافة العميل ({name}) إلى النظام."

    elif event == "updated":
        title = "تعديل بيانات عميل"
        message = f"تم تعديل بيانات العميل ({name})."

    elif event == "deleted":
        title = "حذف عميل"
        message = f"تم حذف العميل ({name}) من النظام."

    elif event == "archived":
        title = "أرشفة عميل"
        message = f"تم أرشفة العميل ({name})."

    elif event == "restored":
        title = "استعادة عميل"
        message = f"تم استعادة العميل ({name}) إلى الحالة النشطة."

    elif event == "transferred_orders":
        count = extra.get("count", 0)
        to_name = extra.get("to_name", "عميل آخر")
        title = "نقل طلبات عميل"
        message = f"تم نقل {count} طلب من العميل ({name}) إلى ({to_name})."

    else:
        return False

    targets = customer_targets()

    for user in targets:
        notif = Notification(
            user_id=user.id,
            title=title,
            message=message,
            type="info",
            category="customer",
            priority="normal",
            object_id=customer.id,
            link=f"/customers/{customer.id}"
        )
        db.session.add(notif)

    db.session.commit()
    return True


# ============================================================
#   ITEMS NOTIFICATIONS
# ============================================================

def item_targets():
    return (
        get_users_by_role("Owner") +
        get_users_by_role("Manager") +
        get_users_by_role("Warehouse Manager") +
        get_users_by_role("Warehouse Keeper")
    )

def notify_item(event, item):
    if not item:
        return False

    name = item.name or f"صنف رقم {item.id}"

    if event == "created":
        title = "إضافة صنف جديد"
        message = f"تم إضافة الصنف ({name}) إلى النظام."

    elif event == "updated":
        title = "تعديل بيانات صنف"
        message = f"تم تعديل بيانات الصنف ({name})."

    elif event == "archived":
        title = "أرشفة صنف"
        message = f"تم أرشفة الصنف ({name})."

    elif event == "restored":
        title = "استعادة صنف"
        message = f"تم استعادة الصنف ({name}) إلى الحالة النشطة."

    elif event == "deleted_soft":
        title = "حذف صنف (سلة المحذوفات)"
        message = f"تم نقل الصنف ({name}) إلى سلة المحذوفات."

    elif event == "deleted_hard":
        title = "حذف صنف نهائي"
        message = f"تم حذف الصنف ({name}) بشكل نهائي من النظام."

    else:
        return False

    targets = item_targets()

    for user in targets:
        notif = Notification(
            user_id=user.id,
            title=title,
            message=message,
            type="info",
            category="item",
            priority="normal",
            object_id=item.id,
            link=f"/items/{item.id}"
        )
        db.session.add(notif)

    db.session.commit()
    return True


# ============================================================
#   NOTIFY — الدالة المركزية (PO + SO)
# ============================================================

def notify(event, po):

    category = "sales_order" if po.__class__.__name__ == "SalesOrder" else "purchase_order"

    if event == "submit":
        targets = targets_for_submit(po)
        title = f"تم إرسال أمر شراء #{po.id} للاعتماد"
        message = f"قام {po.created_by_user.name} بإرسال الطلب للاعتماد."

    elif event == "approve":
        targets = targets_for_approve(po)
        title = f"تم اعتماد أمر الشراء #{po.id}"
        message = "تمت الموافقة على الطلب من قبل الإدارة."

    elif event == "reject":
        targets = targets_for_reject(po)
        title = f"تم رفض أمر الشراء #{po.id}"
        message = "تم رفض الطلب. الرجاء مراجعة السبب."

    elif event == "receive":
        targets = targets_for_receive(po)
        title = f"تم استلام الأصناف للطلب #{po.id}"
        message = "تم تحديث حالة الاستلام."

    elif event == "cancel":
        targets = targets_for_cancel(po)
        title = f"تم إلغاء أمر الشراء #{po.id}"
        message = "تم إلغاء الطلب من قبل الإدارة."

    elif event == "close":
        targets = targets_for_close(po)
        title = f"تم إغلاق أمر الشراء #{po.id}"
        message = "تم إغلاق الطلب بشكل نهائي."

    elif event == "approval_step_approved":
        targets = targets_for_step_approved(po)
        title = f"تم اعتماد مرحلة من سلسلة الاعتماد — طلب #{po.id}"
        message = "تم اعتماد المرحلة الحالية."

    elif event == "approval_step_rejected":
        targets = targets_for_step_rejected(po)
        title = f"تم رفض مرحلة من سلسلة الاعتماد — طلب #{po.id}"
        message = "تم رفض المرحلة الحالية."

    elif event == "approval_chain_completed":
        targets = targets_for_chain_completed(po)
        title = f"تم اعتماد أمر الشراء بالكامل — #{po.id}"
        message = "اكتملت سلسلة الاعتماد."

    elif event == "approval_chain_overridden":
        targets = targets_for_chain_overridden(po)
        title = f"تم تجاوز سلسلة الاعتماد — طلب #{po.id}"
        message = "تم تجاوز سلسلة الاعتماد."

    elif event == "submit_so":
        targets = so_targets_submit(po)
        title = f"تم إرسال أمر البيع #{po.id} للاعتماد"
        message = f"قام {po.created_by.name} بإرسال أمر البيع للاعتماد."

    elif event == "approve_so":
        targets = so_targets_approve(po)
        title = f"تم اعتماد أمر البيع #{po.id}"
        message = "تم اعتماد أمر البيع بعد اكتمال سلسلة الاعتماد."

    elif event == "reject_so":
        targets = so_targets_reject(po)
        title = f"تم رفض أمر البيع #{po.id}"
        message = "تم رفض أمر البيع."

    elif event == "ship_so":
        targets = so_targets_ship(po)
        title = f"تم شحن أمر البيع #{po.id}"
        message = "تم تحديث حالة الشحن."

    elif event == "cancel_so":
        targets = so_targets_cancel(po)
        title = f"تم إلغاء أمر البيع #{po.id}"
        message = "تم إلغاء أمر البيع."

    elif event == "close_so":
        targets = so_targets_close(po)
        title = f"تم إغلاق أمر البيع #{po.id}"
        message = "تم إغلاق أمر البيع."

    elif event == "reopen_so":
        targets = so_targets_reopen(po)
        title = f"تم إعادة فتح أمر البيع #{po.id}"
        message = "تم إعادة فتح أمر البيع."

    else:
        return False

    for user in targets:
        if not user:
            continue

        notif = Notification(
            user_id=user.id,
            title=title,
            message=message,
            type="info",
            category=category,
            priority="normal",
            object_id=po.id,
            link=None
        )

        db.session.add(notif)

    db.session.commit()
    return True


# ============================================================
#   باقي الدوال كما هي
# ============================================================

def list_user_notifications(user_id, *, only_unread=False, limit=None):
    q = Notification.query.filter_by(user_id=user_id).order_by(Notification.created_at.desc())
    if only_unread:
        q = q.filter_by(is_read=False)
    if limit:
        q = q.limit(limit)
    return q.all()

def get_notification_for_user(notification_id, user_id):
    return Notification.query.filter_by(id=notification_id, user_id=user_id).first()

def create_notification(data):
    title = data.get("title")
    message = data.get("message")
    type_ = data.get("type") or "info"
    user_id = data.get("user_id")

    if not title:
        raise ValueError("title_required")
    if not user_id:
        raise ValueError("user_id_required")

    notif = Notification(
        user_id=user_id,
        title=title,
        message=message,
        type=type_,
        link=data.get("link"),
        category=data.get("category"),
        priority=data.get("priority") or "normal",
        object_id=data.get("object_id")
    )

    db.session.add(notif)
    db.session.commit()
    return notif.id

def add_notification(user_id, title, message, *, type_="info", link=None, category=None, priority="normal", object_id=None):
    notif = Notification(
        user_id=user_id,
        title=title,
        message=message,
        type=type_,
        link=link,
        category=category,
        priority=priority,
        object_id=object_id
    )
    db.session.add(notif)
    db.session.commit()
    return notif.id

def update_notification(notification_id, data):
    notif = Notification.query.get_or_404(notification_id)

    title = data.get("title")
    if not title:
        raise ValueError("title_required")

    notif.title = title
    notif.message = data.get("message")
    notif.type = data.get("type") or notif.type
    notif.link = data.get("link", notif.link)
    notif.category = data.get("category", notif.category)
    notif.priority = data.get("priority", notif.priority)
    notif.object_id = data.get("object_id", notif.object_id)

    db.session.commit()
    return True


def delete_notification(notification_id, user_id=None, *, force=False):
    q = Notification.query.filter_by(id=notification_id)
    if user_id and not force:
        q = q.filter_by(user_id=user_id)

    notif = q.first_or_404()
    db.session.delete(notif)
    db.session.commit()
    return True


def mark_notification_read(notification_id, user_id):
    notif = Notification.query.filter_by(id=notification_id, user_id=user_id).first()
    if not notif:
        return False
    if not notif.is_read:
        notif.is_read = True
        db.session.commit()
    return True


def mark_all_notifications_read(user_id):
    Notification.query.filter_by(user_id=user_id, is_read=False).update({"is_read": True})
    db.session.commit()
    return True