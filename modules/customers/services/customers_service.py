import json
from datetime import datetime, timedelta
from sqlalchemy import or_, desc
from extensions import db

from modules.customers.models.customers_model import Customer, CustomerTransferLog
from modules.customers.models.customer_timeline_model import CustomerTimeline
from modules.files.models.files_model import File   # ← 🔥 الاستيراد الصحيح
from modules.sales_orders.models.sales_orders_model import SalesOrder

# ============================================================
# LIST + FILTERS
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

    if status == "":
        query = query.filter(Customer.status != "archived")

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

    type_list = []
    if types and types not in ["", "[]", "null", "None"]:
        type_list = [t.strip() for t in types.split(",") if t.strip()]

    if type_list:
        query = query.filter(Customer.type.in_(type_list))

    for key, value in dynamic.items():
        if value:
            query = query.filter(
                Customer.dynamic_fields.ilike(f'%"{key}": "{value}"%')
            )

    if date_from:
        query = query.filter(Customer.created_at >= date_from)

    if date_to:
        date_to_exclusive = datetime.strptime(date_to, "%Y-%m-%d") + timedelta(days=1)
        query = query.filter(Customer.created_at < date_to_exclusive)

    if status:
        query = query.filter(Customer.status == status)

    if tags:
        query = query.filter(Customer.tags.ilike(f"%{tags}%"))

    if city:
        query = query.filter(Customer.address.ilike(f"%{city}%"))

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

    if has_files:
        if has_files == "yes":
            query = query.filter(
                File.query.filter(
                    File.entity_type == "customer",
                    File.entity_id == Customer.id,
                    File.tenant_id == Customer.tenant_id,
                ).exists()
            )
        elif has_files == "no":
            query = query.filter(
                ~File.query.filter(
                    File.entity_type == "customer",
                    File.entity_id == Customer.id,
                    File.tenant_id == Customer.tenant_id,
                ).exists()
            )

    customers = query.order_by(desc(Customer.id)).all()

    result = []
    for c in customers:
        d = c.to_dict()

        orders_count = SalesOrder.query.filter_by(customer_id=c.id).count()
        d["orders_count"] = orders_count

        was_transferred = CustomerTransferLog.query.filter_by(old_customer_id=c.id).count() > 0
        d["was_transferred"] = was_transferred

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
from flask_login import current_user
import json

def create_customer(data):
    name = (data.get("name") or "").strip()
    if not name:
        raise ValueError("name_required")

    type_key = (data.get("type") or "").strip() or "individual"

    # الحقول الديناميكية لقطاع الشركة: تخزين نظيف (مفاتيح حقول العميل في قطاعه
    # فقط، بقيم غير فارغة) — انظر core/dna/sector_fields.py
    from core.dna.sector_fields import allowed_names_for, merge_dynamic_fields

    dynamic_data = merge_dynamic_fields({}, data.get("dynamic_fields") or data.get("dynamic"),
                                        allowed_names_for("customer"))

    new_customer = Customer(
        name=name,
        phone=(data.get("phone") or "").strip(),
        address=(data.get("address") or "").strip(),
        email=(data.get("email") or "").strip(),
        type=type_key,
        status=(data.get("status") or "").strip() or "active",
        tags=(data.get("tags") or "").strip(),

        # 🔥 تخزين JSON الحقيقي بدون double encoding
        dynamic_fields=json.dumps(dynamic_data, ensure_ascii=False),

        tenant_id=current_user.tenant_id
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

    # الحقول الديناميكية: دمج فوق المخزّن (الحقل المرسل الفارغ يُحذف، وما لم يُرسَل
    # يبقى) بمفاتيح حقول العميل في قطاع الشركة فقط — تخزين نظيف بلا فقدان.
    from core.dna.sector_fields import allowed_names_for, merge_dynamic_fields

    customer.dynamic_fields = json.dumps(
        merge_dynamic_fields(customer.dynamic_fields, data.get("dynamic_fields") or data.get("dynamic"),
                             allowed_names_for("customer")),
        ensure_ascii=False,
    )

    db.session.commit()

    return customer.to_dict()


# ============================================================
# DELETE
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
# ARCHIVE / RESTORE
# ============================================================
def archive_customer(customer_id):
    customer = Customer.query.get_or_404(customer_id)
    customer.status = "archived"
    db.session.commit()
    return {"ok": True}


def restore_customer(customer_id):
    customer = Customer.query.get_or_404(customer_id)
    customer.status = "active"
    db.session.commit()
    return {"ok": True}


# ============================================================
# TRANSFER ORDERS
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


def transfer_orders_and_delete(old_customer_id, new_customer_id):
    old_customer = Customer.query.get_or_404(old_customer_id)
    new_customer = Customer.query.get_or_404(new_customer_id)

    orders = SalesOrder.query.filter_by(customer_id=old_customer_id).all()
    for o in orders:
        o.customer_id = new_customer.id

    old_customer.status = "archived"

    db.session.commit()

    log_transfer(old_customer_id, new_customer_id, len(orders))

    return {
        "ok": True,
        "transferred_orders": len(orders),
        "new_customer_id": new_customer.id,
        "old_customer_id": old_customer.id,
        "archived": True,
    }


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
# FILES — GLOBAL FILE SYSTEM (NEW)
# ============================================================
from modules.files.models.files_model import File
import os
from werkzeug.utils import secure_filename

UPLOAD_ROOT = "uploads"


def list_files(customer_id):
    files = File.query.filter_by(
        entity_type="customer",
        entity_id=customer_id
    ).order_by(File.created_at.desc()).all()

    return [f.to_dict() for f in files]


def save_file(customer_id, file):
    # إنشاء مجلد العميل
    customer_folder = os.path.join(UPLOAD_ROOT, "customer", str(customer_id))
    os.makedirs(customer_folder, exist_ok=True)

    filename = secure_filename(file.filename)
    full_path = os.path.join(customer_folder, filename)

    # حفظ الملف على القرص
    file.save(full_path)

    # حفظ البيانات في قاعدة البيانات
    new_file = File(
        entity_type="customer",
        entity_id=customer_id,
        name=filename,
        path=filename,
        mimetype=file.mimetype,
        size=os.path.getsize(full_path),
    )

    db.session.add(new_file)
    db.session.commit()

    return new_file.to_dict()


def rename_file(customer_id, file_id, new_name):
    f = File.query.filter_by(
        id=file_id,
        entity_type="customer",
        entity_id=customer_id
    ).first_or_404()

    new_name = secure_filename(new_name)
    if not new_name:
        raise ValueError("name_required")

    old_path = f.full_path
    new_path = os.path.join(UPLOAD_ROOT, "customer", str(customer_id), new_name)

    os.rename(old_path, new_path)

    f.name = new_name
    f.path = new_name
    db.session.commit()

    return f.to_dict()


def delete_file(customer_id, file_id):
    f = File.query.filter_by(
        id=file_id,
        entity_type="customer",
        entity_id=customer_id
    ).first_or_404()

    try:
        if os.path.exists(f.full_path):
            os.remove(f.full_path)
    except Exception:
        pass

    db.session.delete(f)
    db.session.commit()

    return True


# ============================================================
# DYNAMIC REPORT DATA ENGINE — FINAL VERSION (KG + DNA BASED)
# ============================================================
import json

from core.profiles.generator import generate_profiles
from core.profiles.ui_profile import build_customer_ui_profile
from core.knowledge_engine.loader import load_sector_kg
from modules.tenants.models.tenant_model import Tenant


def get_customer_report_data(customer_id):
    # ------------------------------------------------------------
    # 1) جلب بيانات العميل الأساسية
    # ------------------------------------------------------------
    customer = Customer.query.get_or_404(customer_id)

    try:
        dynamic_fields = json.loads(customer.dynamic_fields or "{}")
    except Exception:
        dynamic_fields = {}

    # ------------------------------------------------------------
    # 2) جلب الطلبات
    # ------------------------------------------------------------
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

    # ------------------------------------------------------------
    # 3) جلب السجل الزمني
    # ------------------------------------------------------------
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

# ------------------------------------------------------------
    # 4) جلب الملفات
    # ------------------------------------------------------------
    files_items = File.query.filter_by(
        entity_type="customer",
        entity_id=customer_id
    ).order_by(File.created_at.desc()).all()

    files_list = [
        {
            "name": f.name,
            "size": f.size,
            "created_at": f.created_at.strftime("%Y-%m-%d %H:%M")
        }
        for f in files_items
    ]

    # ------------------------------------------------------------
    # 5) نفس منطق API ui-profile (الحل الحقيقي)
    # ------------------------------------------------------------
    tenant = Tenant.get_current()
    settings = tenant.get_settings()

    dna = settings.get("dna", {})
    sector = dna.get("sector")

    # 1) توليد expanded (KG + profiles + UI)
    expanded = generate_profiles(dna)

    # 2) تحميل KG الحقيقي للقطاع
    kg = load_sector_kg(sector)
    expanded["kg"] = kg

    # 3) customer_profile من الـ KG حصراً
    kg_customer_profile = kg.get("customer_profile", {})

    # 4) بناء UI الصحيح
    ui_profile = build_customer_ui_profile(kg_customer_profile, expanded)

    # ------------------------------------------------------------
    # 6) دمج الـ UI Profile مع dynamic_fields
    # ------------------------------------------------------------
    dynamic_groups = []

    for group in ui_profile:
        g = {
            "group": group.get("group"),
            "group_label": group.get("group_label"),
            "fields": []
        }

        for f in group.get("fields", []):
            key = f.get("name")
            label = f.get("label_ar") or f.get("label") or key
            value = dynamic_fields.get(key, "-")

            g["fields"].append({
                "key": key,
                "label": label,
                "type": f.get("type"),
                "value": value
            })

        dynamic_groups.append(g)

    # ------------------------------------------------------------
    # 7) basic info
    # ------------------------------------------------------------
    basic_info = {
        "name": customer.name,
        "phone": customer.phone,
        "email": customer.email,
        "address": customer.address,
        "status": customer.status,
        "type": customer.type,
        "notes": customer.notes,
        "tags": customer.tags.split(",") if customer.tags else [],
        "created_at": customer.created_at.strftime("%Y-%m-%d %H:%M"),
        "updated_at": customer.updated_at.strftime("%Y-%m-%d %H:%M"),
    }

    # ------------------------------------------------------------
    # 8) KPIs
    # ------------------------------------------------------------
    kpis = {
        "total_sales": total_sales,
        "orders_count": orders_count,
        "avg_order": avg_order,
        "last_order": last_order,
    }

    # ------------------------------------------------------------
    # 9) النتيجة النهائية — JSON جاهز للتقرير
    # ------------------------------------------------------------
    return {
        "ok": True,
        "report": {
            "basic": basic_info,
            "dynamic": dynamic_groups,
            "kpis": kpis,
            "orders": orders_list,
            "timeline": timeline_list,
            "files": files_list,
        }
    }