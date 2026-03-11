import json
from datetime import datetime, timedelta
from sqlalchemy import or_, desc
from extensions import db

from models.customers import Customer, CustomerTransferLog
from models.customer_timeline import CustomerTimeline
from models.files import CustomerFile
from models.sales_orders import SalesOrder


# ============================================================
# LIST + FILTERS (FINAL VERSION WITH TRANSFER HISTORY)
# ============================================================
def list_customers(filters):
    q = (filters.get("q") or "").strip().lower()
    types = filters.get("types") or ""
    dynamic = filters.get("dynamic") or {}
    date_from = filters.get("date_from") or ""
    date_to = filters.get("date_to") or ""
    status = filters.get("status") or ""
    tags = filters.get("tags") or ""
    city = filters.get("city") or ""
    last_contact = filters.get("last_contact") or ""
    has_files = filters.get("has_files") or ""

    query = Customer.query

    # لا نعرض المؤرشفين في القائمة الرئيسية
    if not status:
        query = query.filter(Customer.status != "archived")

    # SEARCH
    if q:
        like = f"%{q}%"
        query = query.filter(
            or_(
                Customer.name.ilike(like),
                Customer.phone.ilike(like),
                Customer.address.ilike(like),
                Customer.tags.ilike(like),
            )
        )

    # TYPE FILTER
    type_list = []
    if types and types not in ["", "[]", "null", "None"]:
        type_list = [t.strip() for t in types.split(",") if t.strip()]

    if type_list:
        query = query.filter(Customer.type.in_(type_list))

    # DYNAMIC FILTERS
    for key, value in dynamic.items():
        if value:
            query = query.filter(
                Customer.dynamic_fields.ilike(f'%"{key}": "{value}"%')
            )

    # DATE FILTERS
    if date_from:
        query = query.filter(Customer.created_at >= date_from)

    if date_to:
        query = query.filter(Customer.created_at <= date_to)

    # STATUS
    if status:
        query = query.filter(Customer.status == status)

    # TAGS
    if tags:
        query = query.filter(Customer.tags.ilike(f"%{tags}%"))

    # CITY
    if city:
        query = query.filter(Customer.address.ilike(f"%{city}%"))

    # LAST CONTACT
    if last_contact:
        if last_contact == "never":
            query = query.filter(
                ~CustomerTimeline.query.filter(
                    CustomerTimeline.customer_id == Customer.id
                ).exists()
            )
        else:
            days = int(last_contact)
            cutoff = datetime.utcnow() - timedelta(days=days)
            query = query.filter(
                CustomerTimeline.query.filter(
                    CustomerTimeline.customer_id == Customer.id,
                    CustomerTimeline.created_at >= cutoff,
                ).exists()
            )

    # FILES
    if has_files:
        if has_files == "yes":
            query = query.filter(
                CustomerFile.query.filter(
                    CustomerFile.customer_id == Customer.id
                ).exists()
            )
        elif has_files == "no":
            query = query.filter(
                ~CustomerFile.query.filter(
                    CustomerFile.customer_id == Customer.id
                ).exists()
            )

    customers = query.order_by(desc(Customer.id)).all()

    # ============================================================
    # BUILD FINAL RESULT WITH TRANSFER HISTORY
    # ============================================================
    result = []
    for c in customers:
        d = c.to_dict()

        # عدد الطلبات
        orders_count = SalesOrder.query.filter_by(customer_id=c.id).count()
        d["orders_count"] = orders_count

        # هل تم تحويل طلباته سابقًا؟
        was_transferred = CustomerTransferLog.query.filter_by(old_customer_id=c.id).count() > 0
        d["was_transferred"] = was_transferred

        # التحويلات الصادرة
        sent_logs = CustomerTransferLog.query.filter_by(old_customer_id=c.id).all()
        d["transfers_sent"] = [
            {
                "to_id": log.new_customer_id,
                "to_name": Customer.query.get(log.new_customer_id).name,
                "created_at": log.created_at.strftime("%Y-%m-%d %H:%M"),
                "orders_count": log.orders_count,
            }
            for log in sent_logs
        ]

        # التحويلات الواردة
        received_logs = CustomerTransferLog.query.filter_by(new_customer_id=c.id).all()
        d["transfers_received"] = [
            {
                "from_id": log.old_customer_id,
                "from_name": Customer.query.get(log.old_customer_id).name,
                "created_at": log.created_at.strftime("%Y-%m-%d %H:%M"),
                "orders_count": log.orders_count,
            }
            for log in received_logs
        ]

        result.append(d)

    return result


# ============================================================
# DETAILS
# ============================================================
def get_customer(customer_id):
    return Customer.query.get_or_404(customer_id).to_dict()


# ============================================================
# CREATE
# ============================================================
def create_customer(data):
    name = (data.get("name") or "").strip()
    if not name:
        raise ValueError("name_required")

    type_key = (data.get("type") or "").strip() or "individual"

    new_customer = Customer(
        name=name,
        phone=(data.get("phone") or "").strip(),
        address=(data.get("address") or "").strip(),
        email=(data.get("email") or "").strip(),
        type=type_key,
        status=(data.get("status") or "").strip() or "active",
        tags=(data.get("tags") or "").strip(),
        dynamic_fields=json.dumps(data.get("dynamic") or {}),
    )

    db.session.add(new_customer)
    db.session.commit()

    return new_customer.to_dict()


# ============================================================
# UPDATE
# ============================================================
def update_customer(customer_id, data):
    customer = Customer.query.get_or_404(customer_id)

    name = (data.get("name") or "").strip()
    if not name:
        raise ValueError("name_required")

    type_key = (data.get("type") or "").strip() or "individual"

    customer.name = name
    customer.phone = (data.get("phone") or "").strip()
    customer.address = (data.get("address") or "").strip()
    customer.email = (data.get("email") or "").strip()
    customer.type = type_key
    customer.status = (data.get("status") or "").strip() or "active"
    customer.tags = (data.get("tags") or "").strip()
    customer.dynamic_fields = json.dumps(data.get("dynamic") or {})

    db.session.commit()

    return customer.to_dict()


# ============================================================
# DELETE (مع منطق منع الحذف)
# ============================================================
def delete_customer(customer_id):
    customer = Customer.query.get_or_404(customer_id)

    orders_count = SalesOrder.query.filter_by(customer_id=customer_id).count()

    if orders_count > 0:
        return {
            "ok": False,
            "reason": "HAS_ORDERS",
            "orders_count": orders_count,
        }

    db.session.delete(customer)
    db.session.commit()

    return {"ok": True}


# ============================================================
# ARCHIVE
# ============================================================
def archive_customer(customer_id):
    customer = Customer.query.get_or_404(customer_id)
    customer.status = "archived"
    db.session.commit()
    return {"ok": True}


# ============================================================
# INTERNAL — تسجيل عملية التحويل
# ============================================================
def log_transfer(old_customer_id, new_customer_id, orders_count):
    entry = CustomerTransferLog(
        old_customer_id=old_customer_id,
        new_customer_id=new_customer_id,
        orders_count=orders_count,
        created_at=datetime.utcnow()
    )
    db.session.add(entry)
    db.session.commit()
    return entry.to_dict()


# ============================================================
# FINAL — TRANSFER ORDERS + ARCHIVE OLD CUSTOMER
# ============================================================
def transfer_orders_and_delete(old_customer_id, new_customer_id):
    old_customer = Customer.query.get_or_404(old_customer_id)
    new_customer = Customer.query.get_or_404(new_customer_id)

    # 1) نقل الطلبات
    orders = SalesOrder.query.filter_by(customer_id=old_customer_id).all()
    for o in orders:
        o.customer_id = new_customer.id

    # 2) أرشفة العميل القديم
    old_customer.status = "archived"

    # 3) تنفيذ التغييرات
    db.session.commit()

    # 4) تسجيل العملية
    log_transfer(old_customer_id, new_customer_id, len(orders))

    return {
        "ok": True,
        "transferred_orders": len(orders),
        "new_customer_id": new_customer.id,
        "old_customer_id": old_customer.id,
        "archived": True,
    }


# ============================================================
# RESTORE CUSTOMER
# ============================================================
def restore_customer(customer_id):
    customer = Customer.query.get_or_404(customer_id)
    customer.status = "active"
    db.session.commit()
    return {"ok": True}


# ============================================================
# LIST ARCHIVED CUSTOMERS
# ============================================================
def list_archived_customers():
    customers = Customer.query.filter_by(status="archived").order_by(
        desc(Customer.id)
    ).all()

    result = []
    for c in customers:
        orders_count = SalesOrder.query.filter_by(customer_id=c.id).count()

        result.append({
            "id": c.id,
            "name": c.name,
            "phone": c.phone,
            "address": c.address,
            "orders_count": orders_count,
            "tags": c.tags or "",
        })

    return result


# ============================================================
# CUSTOMER ORDERS (FOR DELETE MODAL)
# ============================================================
def list_customer_orders(customer_id):
    orders = SalesOrder.query.filter_by(customer_id=customer_id).order_by(
        SalesOrder.order_date.desc()
    ).all()

    return [
        {
            "id": o.id,
            "date": o.order_date.strftime("%Y-%m-%d"),
            "total": o.total_amount,
            "status": o.status,
        }
        for o in orders
    ]


# ============================================================
# TIMELINE
# ============================================================
def list_timeline(customer_id):
    items = CustomerTimeline.query.filter_by(customer_id=customer_id).order_by(
        CustomerTimeline.created_at.desc()
    ).all()
    return [t.to_dict() for t in items]


def add_timeline(customer_id, data):
    item = CustomerTimeline(
        customer_id=customer_id,
        title=data.get("title"),
        text=data.get("text"),
    )
    db.session.add(item)
    db.session.commit()
    return item.to_dict()


def update_timeline(customer_id, note_id, data):
    item = CustomerTimeline.query.filter_by(
        id=note_id, customer_id=customer_id
    ).first_or_404()

    new_text = (data.get("text") or "").strip()
    if not new_text:
        raise ValueError("text_required")

    item.text = new_text
    db.session.commit()
    return item.to_dict()


def delete_timeline(customer_id, note_id):
    item = CustomerTimeline.query.filter_by(
        id=note_id, customer_id=customer_id
    ).first_or_404()

    db.session.delete(item)
    db.session.commit()

    return True


# ============================================================
# FILES
# ============================================================
def list_files(customer_id):
    files = CustomerFile.query.filter_by(customer_id=customer_id).order_by(
        CustomerFile.created_at.desc()
    ).all()
    return [f.to_dict() for f in files]


def save_file(customer_id, file):
    file_data = file.read()
    size_kb = round(len(file_data) / 1024, 2)

    new_file = CustomerFile(
        customer_id=customer_id,
        name=file.filename,
        data=file_data,
        mimetype=file.mimetype,
        size=f"{size_kb} KB",
    )

    db.session.add(new_file)
    db.session.commit()

    return new_file.to_dict()


def rename_file(customer_id, file_id, new_name):
    f = CustomerFile.query.filter_by(
        id=file_id, customer_id=customer_id
    ).first_or_404()

    if not new_name.strip():
        raise ValueError("name_required")

    f.name = new_name.strip()
    db.session.commit()

    return f.to_dict()


def delete_file(customer_id, file_id):
    f = CustomerFile.query.filter_by(
        id=file_id, customer_id=customer_id
    ).first_or_404()

    db.session.delete(f)
    db.session.commit()

    return True


# ============================================================
# CUSTOMER REPORT DATA — FULL PROFILE REPORT
# ============================================================
def get_customer_report_data(customer_id):
    customer = Customer.query.get_or_404(customer_id)

    orders = SalesOrder.query.filter_by(customer_id=customer_id).order_by(
        SalesOrder.order_date.desc()
    ).all()

    orders_list = []
    total_sales = 0

    for o in orders:
        total_sales += o.total_amount
        orders_list.append({
            "id": o.id,
            "date": o.order_date.strftime("%Y-%m-%d"),
            "total": o.total_amount,
            "status": o.status,
        })

    orders_count = len(orders)
    avg_order = round(total_sales / orders_count, 2) if orders_count else 0
    last_order = orders[0].order_date.strftime("%Y-%m-%d") if orders else None

    timeline_items = CustomerTimeline.query.filter_by(
        customer_id=customer_id
    ).order_by(CustomerTimeline.created_at.desc()).all()

    timeline_list = [
        {
            "title": t.title,
            "text": t.text,
            "created_at": t.created_at.strftime("%Y-%m-%d %H:%M")
        }
        for t in timeline_items
    ]

    files_items = CustomerFile.query.filter_by(
        customer_id=customer_id
    ).order_by(CustomerFile.created_at.desc()).all()

    files_list = [
        {
            "name": f.name,
            "size": f.size,
            "created_at": f.created_at.strftime("%Y-%m-%d %H:%M")
        }
        for f in files_items
    ]

    try:
        dynamic_fields = json.loads(customer.dynamic_fields or "{}")
    except:
        dynamic_fields = {}

    return {
        "customer_name": customer.name,
        "phone": customer.phone,
        "email": customer.email,
        "address": customer.address,
        "status": customer.status,
        "type": customer.type,
        "notes": customer.notes,
        "tags": customer.tags.split(",") if customer.tags else [],
        "dynamic_fields": dynamic_fields,
        "total_sales": total_sales,
        "orders_count": orders_count,
        "avg_order": avg_order,
        "last_order": last_order,
        "orders": orders_list,
        "timeline": timeline_list,
        "files": files_list,
    }