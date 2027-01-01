import json
import os
from datetime import datetime, timedelta
from sqlalchemy import or_, desc
from werkzeug.utils import secure_filename
from sqlalchemy import func
from extensions import db

from modules.suppliers.models.suppliers_model import Supplier
from modules.suppliers.models.supplier_timeline_model import SupplierTimeline
from modules.tenants.models.tenant_model import Tenant
from modules.purchase_orders.models.purchase_order_model import (
    PurchaseOrder,
    PurchaseOrderItem,
)

from modules.items.models.items_model import Item
from modules.warehouses.models.warehouses_model import Warehouse

from modules.files.models.files_model import File


UPLOAD_ROOT = "uploads"


from sqlalchemy import String

# ============================================================
# LIST + FILTERS (SUPPLIERS) — WITH ARABIC LABELS (FIXED)
# ============================================================
from sqlalchemy import or_, desc, String
from modules.suppliers.models.suppliers_model import Supplier
from modules.purchase_orders.models.purchase_order_model import PurchaseOrder
from core.profiles.ui_profile import build_supplier_ui_profile
from core.knowledge_engine.loader import load_sector_kg
from core.dna.context import get_sector_context

def list_suppliers(filters=None):
    if filters is None:
        filters = {}

    q = (filters.get("q") or "").strip().lower()
    types = filters.get("types") or ""
    status = filters.get("status") or ""
    tags = filters.get("tags") or ""
    grade = filters.get("grade") or ""
    date_from = filters.get("date_from") or ""
    date_to = filters.get("date_to") or ""

    query = Supplier.query.filter_by(is_archived=False)

    # ============================================================
    # 🔍 البحث النصي
    # ============================================================
    if q:
        like = f"%{q}%"
        query = query.filter(
            or_(
                Supplier.name.ilike(like),
                Supplier.phone.ilike(like),
                Supplier.address.ilike(like),
                Supplier.tags.ilike(like),
                Supplier.company_name.ilike(like),
                Supplier.contact_person.ilike(like),
            )
        )

    # ============================================================
    # FILTERS
    # ============================================================
    if types and types not in ["", "[]", "null", "None"]:
        type_list = [t.strip() for t in types.split(",") if t.strip()]
        if type_list:
            query = query.filter(Supplier.type.in_(type_list))

    if status:
        query = query.filter(Supplier.status == status)

    if tags:
        query = query.filter(Supplier.tags.ilike(f"%{tags}%"))

    if grade:
        query = query.filter(Supplier.grade == grade)

    if date_from:
        date_from_value = datetime.strptime(date_from, "%Y-%m-%d")
        query = query.filter(Supplier.created_at >= date_from_value)

    if date_to:
        date_to_exclusive = datetime.strptime(date_to, "%Y-%m-%d") + timedelta(days=1)
        query = query.filter(Supplier.created_at < date_to_exclusive)

    # ============================================================
    # 🔥 FILTERS: الفلاتر الديناميكية
    # ============================================================
    for key, value in filters.items():
        if key.startswith("dyn_") and value:
            real_key = key.replace("dyn_", "")
            like = f"%{value}%"
            query = query.filter(
                Supplier.dynamic_fields[real_key].cast(String).ilike(like)
            )

    # ============================================================
    # EXECUTE
    # ============================================================
    suppliers = query.order_by(desc(Supplier.id)).all()

    # تحميل KG للموردين وبناء UI Profile
    # القطاع من المصدر الموحّد: كان يقرأ tenant.sector وحده (عمود لم يكن يُكتب
    # بأي مسار تأسيس) فكانت القائمة دائماً بلا ميتا حقول للقطاع.
    tenant = Tenant.get_current()
    sector = get_sector_context(tenant).code
    kg = load_sector_kg(sector, mode="supplier")
    ui_profile = build_supplier_ui_profile({}, {"kg": kg})

    # تجهيز ميتا الحقول
    fields_meta = {}
    for group in ui_profile:
        for f in group["fields"]:
            fields_meta[f["name"]] = f

    # ============================================================
    # 🔥 تجهيز البيانات النهائية — مع دعم كامل للديناميكية
    # ============================================================
    result = []

    for s in suppliers:
        d = s.to_dict()
        dyn = d.get("dynamic_fields", {})

        for key, val in dyn.items():
            field_meta = fields_meta.get(key)
            if not field_meta:
                continue

            # -------------------------------------------------------
            # 1) SELECT (قيمة واحدة)
            # -------------------------------------------------------
            if field_meta.get("options") and not isinstance(val, list) and not isinstance(val, dict):
                opt = next((o for o in field_meta["options"] if o.get("value") == val), None)
                if opt:
                    dyn[key] = {
                        "value": val,
                        "label_ar": opt.get("label_ar") or opt.get("label")
                    }
                continue

            # -------------------------------------------------------
            # 2) TABLE (قائمة صفوف)
            # -------------------------------------------------------
            if field_meta.get("type") == "table" and isinstance(val, list):
                cols = field_meta.get("columns", [])
                new_rows = []

                for row in val:
                    new_row = {}
                    for col in cols:
                        col_name = col["name"]
                        raw = row.get(col_name)

                        # select داخل جدول
                        if col.get("options"):
                            opt = next((o for o in col["options"] if o.get("value") == raw), None)
                            new_row[col_name] = opt.get("label_ar") if opt else raw
                        else:
                            new_row[col_name] = raw

                    new_rows.append(new_row)

                dyn[key] = new_rows
                continue

            # -------------------------------------------------------
            # 3) OBJECT (قيمة مركبة)
            # -------------------------------------------------------
            if isinstance(val, dict):
                new_obj = {}
                for sub_key, sub_val in val.items():
                    sub_meta = fields_meta.get(sub_key, {})
                    if sub_meta.get("options"):
                        opt = next((o for o in sub_meta["options"] if o.get("value") == sub_val), None)
                        new_obj[sub_key] = opt.get("label_ar") if opt else sub_val
                    else:
                        new_obj[sub_key] = sub_val
                dyn[key] = new_obj
                continue

        d["dynamic_fields"] = dyn

        # عدد المشتريات
        purchase_count = PurchaseOrder.query.filter_by(supplier_id=s.id).count()
        d["purchase_count"] = purchase_count

        result.append(d)

    return result


# ============================================================
# DETAILS
# ============================================================
def get_supplier(supplier_id):
    return Supplier.query.get_or_404(supplier_id)


# ============================================================
# CREATE
# ============================================================
from flask_login import current_user

def create_supplier(data):
    name = (data.get("name") or "").strip()
    if not name:
        raise ValueError("name_required")

    type_key = (data.get("type") or "").strip() or "company"

    # الحقول الديناميكية لقطاع الشركة: تخزين نظيف (مفاتيح حقول المورد في قطاعه
    # فقط، بقيم غير فارغة) — انظر core/dna/sector_fields.py
    from core.dna.sector_fields import allowed_names_for, merge_dynamic_fields

    dynamic_data = merge_dynamic_fields({}, data.get("dynamic_fields") or data.get("dynamic"),
                                        allowed_names_for("supplier"))

    supplier = Supplier(
        name=name,
        phone=(data.get("phone") or "").strip(),
        address=(data.get("address") or "").strip(),
        email=(data.get("email") or "").strip(),
        notes=(data.get("notes") or "").strip(),
        type=type_key,
        status=(data.get("status") or "").strip() or "active",
        tags=(data.get("tags") or "").strip(),
        grade=(data.get("grade") or "").strip() or "c",
        is_recent=bool(data.get("is_recent")),

        dynamic_fields=dynamic_data,

        company_name=data.get("company_name"),
        registration=data.get("registration"),
        contact_person=data.get("contact_person"),
        contact_phone=data.get("contact_phone"),
        supply_type=data.get("supply_type"),
        medical_id=data.get("medical_id"),

        tenant_id=current_user.tenant_id
    )

    db.session.add(supplier)
    db.session.commit()

    # 🔥 رجّع object وليس dict
    return supplier


# ============================================================
# UPDATE
# ============================================================
def update_supplier(supplier_id, data):
    supplier = Supplier.query.get_or_404(supplier_id)

    name = (data.get("name") or "").strip()
    if not name:
        raise ValueError("name_required")

    type_key = (data.get("type") or "").strip() or "company"

    # الحقول الديناميكية: دمج فوق المخزّن (الفارغ يُحذف، وما لم يُرسَل يبقى) بمفاتيح
    # حقول المورد في قطاع الشركة فقط — تخزين نظيف بلا فقدان.
    from core.dna.sector_fields import allowed_names_for, merge_dynamic_fields

    dynamic_data = merge_dynamic_fields(supplier.dynamic_fields, data.get("dynamic_fields") or data.get("dynamic"),
                                        allowed_names_for("supplier"))

    supplier.name = name
    supplier.phone = (data.get("phone") or "").strip()
    supplier.address = (data.get("address") or "").strip()
    supplier.email = (data.get("email") or "").strip()
    supplier.notes = (data.get("notes") or "").strip()
    supplier.type = type_key
    supplier.status = (data.get("status") or "").strip() or "active"
    supplier.tags = (data.get("tags") or "").strip()
    supplier.grade = (data.get("grade") or "").strip() or "c"
    supplier.is_recent = bool(data.get("is_recent"))

    supplier.dynamic_fields = dynamic_data

    supplier.company_name = data.get("company_name")
    supplier.registration = data.get("registration")
    supplier.contact_person = data.get("contact_person")
    supplier.contact_phone = data.get("contact_phone")
    supplier.supply_type = data.get("supply_type")
    supplier.medical_id = data.get("medical_id")

    db.session.commit()

    return supplier.to_dict()


# ============================================================
# DELETE
# ============================================================
def delete_supplier(supplier_id):
    supplier = Supplier.query.get_or_404(supplier_id)
    supplier.is_archived = True
    db.session.commit()
    return {"ok": True}


# ============================================================
# ARCHIVE / RESTORE
# ============================================================
def archive_supplier(supplier_id):
    supplier = Supplier.query.get_or_404(supplier_id)
    supplier.is_archived = True
    db.session.commit()
    return {"ok": True}


def restore_supplier(supplier_id):
    supplier = Supplier.query.get_or_404(supplier_id)
    supplier.is_archived = False
    db.session.commit()
    return {"ok": True}


# ============================================================
# TIMELINE
# ============================================================
def list_timeline(supplier_id):
    items = SupplierTimeline.query.filter_by(supplier_id=supplier_id).order_by(
        SupplierTimeline.created_at.desc()
    ).all()
    return [t.to_dict() for t in items]


def add_timeline(supplier_id, data):
    item = SupplierTimeline(
        supplier_id=supplier_id,
        title=data.get("title"),
        text=data.get("text"),
    )
    db.session.add(item)
    db.session.commit()
    return item.to_dict()


def update_timeline(supplier_id, note_id, data):
    item = SupplierTimeline.query.filter_by(
        id=note_id, supplier_id=supplier_id
    ).first_or_404()

    new_text = (data.get("text") or "").strip()
    if not new_text:
        raise ValueError("text_required")

    item.text = new_text
    db.session.commit()
    return item.to_dict()


def delete_timeline(supplier_id, note_id):
    item = SupplierTimeline.query.filter_by(
        id=note_id, supplier_id=supplier_id
    ).first_or_404()

    db.session.delete(item)
    db.session.commit()

    return True


# ============================================================
# FILES — GLOBAL FILE SYSTEM
# ============================================================
def list_files(supplier_id):
    files = File.query.filter_by(
        entity_type="supplier",
        entity_id=supplier_id
    ).order_by(File.created_at.desc()).all()

    return [f.to_dict() for f in files]


def save_file(supplier_id, file):
    folder = os.path.join(UPLOAD_ROOT, "supplier", str(supplier_id))
    os.makedirs(folder, exist_ok=True)

    filename = secure_filename(file.filename)
    full_path = os.path.join(folder, filename)

    file.save(full_path)

    new_file = File(
        entity_type="supplier",
        entity_id=supplier_id,
        name=filename,
        path=filename,
        mimetype=file.mimetype,
        size=os.path.getsize(full_path),
    )

    db.session.add(new_file)
    db.session.commit()

    return new_file.to_dict()


def rename_file(supplier_id, file_id, new_name):
    f = File.query.filter_by(
        id=file_id,
        entity_type="supplier",
        entity_id=supplier_id
    ).first_or_404()

    new_name = secure_filename(new_name)
    if not new_name:
        raise ValueError("name_required")

    old_path = f.full_path
    new_path = os.path.join(UPLOAD_ROOT, "supplier", str(supplier_id), new_name)

    os.rename(old_path, new_path)

    f.name = new_name
    f.path = new_name
    db.session.commit()

    return f.to_dict()


def delete_file(supplier_id, file_id):
    f = File.query.filter_by(
        id=file_id,
        entity_type="supplier",
        entity_id=supplier_id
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
# DYNAMIC REPORT DATA ENGINE — SUPPLIERS VERSION (FINAL FIXED)
# ============================================================
import json

from core.knowledge_engine.loader import load_sector_kg
from modules.suppliers.models.suppliers_model import Supplier
from modules.suppliers.models.supplier_timeline_model import SupplierTimeline
from modules.purchase_orders.models.purchase_order_model import PurchaseOrder
from modules.files.models.files_model import File
from modules.tenants.models.tenant_model import Tenant


def get_supplier_report_data(supplier_id):

    # 1) بيانات المورد
    supplier = Supplier.query.get_or_404(supplier_id)

    # قراءة الحقول الديناميكية كما هي من قاعدة البيانات
    raw = supplier.dynamic_fields

    if isinstance(raw, dict):
        dynamic_fields = raw
    else:
        try:
            dynamic_fields = json.loads(raw or "{}")
        except Exception:
            try:
                dynamic_fields = json.loads((raw or "").replace("'", "\""))
            except Exception:
                dynamic_fields = {}

    # 2) أوامر الشراء
    orders = PurchaseOrder.query.filter_by(
        supplier_id=supplier_id
    ).order_by(PurchaseOrder.order_date.desc()).all()

    orders_list = []
    total_purchases = 0

    for o in orders:
        total_purchases += o.total_amount
        orders_list.append({
            "id": o.id,
            "date": o.order_date.strftime("%Y-%m-%d"),
            "total": o.total_amount,
            "status": o.status,
        })

    orders_count = len(orders)
    last_purchase = orders[0].order_date.strftime("%Y-%m-%d") if orders else None
    avg_order_value = round(total_purchases / orders_count, 2) if orders_count else 0

    # 3) السجل الزمني
    timeline_items = SupplierTimeline.query.filter_by(
        supplier_id=supplier_id
    ).order_by(SupplierTimeline.created_at.desc()).all()

    timeline_list = [
        {
            "title": t.title,
            "text": t.text,
            "created_at": t.created_at.strftime("%Y-%m-%d %H:%M")
        }
        for t in timeline_items
    ]

    # 4) الملفات
    files_items = File.query.filter_by(
        entity_type="supplier",
        entity_id=supplier_id
    ).order_by(File.created_at.desc()).all()

    files_list = [
        {
            "name": f.name,
            "size": f.size,
            "created_at": f.created_at.strftime("%Y-%m-%d %H:%M")
        }
        for f in files_items
    ]

    # ============================================================
    # 5) 🔥 LOAD CORRECT SUPPLIER KG (REAL FIX)
    # ============================================================

    tenant = Tenant.get_current()

    # القطاع من المصدر الموحّد — كان fallback "logistics_suppliers" وهي ليست
    # قطاعاً معرّفاً في sector_index.json، فيُحمَّل KG فارغ بصمت.
    sector = get_sector_context(tenant).code

    kg = load_sector_kg(sector, mode="supplier") or {}

    kg_fields_list = kg.get("fields", [])

    label_map = {}

    for f in kg_fields_list:
        key = f.get("name")
        if not key:
            continue

        label = (
            f.get("label_ar") or
            f.get("label") or
            key.replace("_", " ")
        )

        label_map[key] = label

        # معالجة أعمدة الجداول
        if f.get("type") == "table":
            for col in f.get("columns", []):
                ckey = col.get("name")
                if not ckey:
                    continue

                clabel = (
                    col.get("label_ar") or
                    col.get("label") or
                    ckey.replace("_", " ")
                )

                label_map[ckey] = clabel

    # ============================================================
    # 6) VALUE RESOLVER — TRANSLATE NESTED VALUES
    # ============================================================

    def resolve_value(val):
        if isinstance(val, str):
            return val

        if isinstance(val, (int, float)):
            return val

        if isinstance(val, dict):
            out = {}
            for k, v in val.items():
                translated_key = label_map.get(k, k.replace("_", " "))
                out[translated_key] = resolve_value(v)
            return out

        if isinstance(val, list):
            return [resolve_value(x) for x in val]

        return val

    # ============================================================
    # 7) بناء dynamic_groups مع الترجمة + تفكيك القيم
    # ============================================================

    dynamic_groups = []

    for key, value in dynamic_fields.items():
        if value in [None, "", [], {}]:
            continue

        label = label_map.get(key, key.replace("_", " "))

        dynamic_groups.append({
            "key": key,
            "label": label,
            "value": resolve_value(value)
        })

    # 8) basic info
    basic_info = {
        "name": supplier.name,
        "phone": supplier.phone,
        "email": supplier.email,
        "address": supplier.address,
        "type": supplier.type,
        "status": supplier.status,
        "created_at": supplier.created_at.strftime("%Y-%m-%d %H:%M"),
        "updated_at": supplier.updated_at.strftime("%Y-%m-%d %H:%M"),
    }

    # 9) KPIs
    kpis = {
        "purchase_count": orders_count,
        "total_purchases": total_purchases,
        "avg_order_value": avg_order_value,
        "last_purchase": last_purchase,
    }

    # 10) النتيجة
    return {
        "ok": True,
        "report": {
            "basic": basic_info,
            "dynamic": dynamic_groups,
            "dynamic_fields": dynamic_fields,
            "kpis": kpis,
            "orders": orders_list,
            "timeline": timeline_list,
            "files": files_list,
        }
    }
    
# ============================================================
# BACKWARD COMPATIBILITY — OLD REPORT ENDPOINT
# ============================================================
def get_suppliers_report(filters=None):
    """
    واجهة قديمة مستخدمة من الواجهة الأمامية.
    الآن أصبحت تعتمد على list_suppliers مع نفس الفلاتر.
    """
    return list_suppliers(filters or {})    
    
# ============================================================
# OVERVIEW (BACKWARD COMPATIBILITY)
# ============================================================
def get_supplier_overview(supplier_id):
    supplier = Supplier.query.get_or_404(supplier_id)

    total_purchases = (
        db.session.query(func.sum(PurchaseOrder.grand_total))
        .filter(PurchaseOrder.supplier_id == supplier_id)
        .scalar()
    ) or 0

    po_count = (
        db.session.query(func.count(PurchaseOrder.id))
        .filter(PurchaseOrder.supplier_id == supplier_id)
        .scalar()
    ) or 0

    avg_order_value = total_purchases / po_count if po_count > 0 else 0

    return {
        "id": supplier.id,
        "name": supplier.name,
        "company": supplier.company_name,
        "phone": supplier.phone,
        "email": supplier.email,
        "address": supplier.address,
        "tax_number": supplier.registration,
        "notes": supplier.notes,
        "total_purchases": float(total_purchases),
        "po_count": int(po_count),
        "avg_order_value": float(avg_order_value),
    }


# ============================================================
# STATS (BACKWARD COMPATIBILITY)
# ============================================================
def get_supplier_stats(supplier_id):
    total_purchases = (
        db.session.query(func.sum(PurchaseOrder.grand_total))
        .filter(PurchaseOrder.supplier_id == supplier_id)
        .scalar()
    ) or 0

    po_count = (
        db.session.query(func.count(PurchaseOrder.id))
        .filter(PurchaseOrder.supplier_id == supplier_id)
        .scalar()
    ) or 0

    avg_order_value = total_purchases / po_count if po_count > 0 else 0

    last_order_date = (
        db.session.query(func.max(PurchaseOrder.order_date))
        .filter(PurchaseOrder.supplier_id == supplier_id)
        .scalar()
    )

    unique_items = (
        db.session.query(func.count(func.distinct(PurchaseOrderItem.item_id)))
        .join(PurchaseOrder, PurchaseOrder.id == PurchaseOrderItem.purchase_order_id)
        .filter(PurchaseOrder.supplier_id == supplier_id)
        .scalar()
    ) or 0

    top_items = get_supplier_top_items(supplier_id, limit=1)
    top_item = top_items[0] if top_items else None

    warehouses = get_supplier_warehouses(supplier_id)
    top_warehouse = warehouses[0] if warehouses else None

    return {
        "total_purchases": float(total_purchases),
        "avg_order_value": float(avg_order_value),
        "orders_count": int(po_count),
        "last_order_date": last_order_date,
        "unique_items": int(unique_items),
        "top_item": top_item,
        "top_warehouse": top_warehouse
    }


# ============================================================
# FULLVIEW (BACKWARD COMPATIBILITY)
# ============================================================
def get_supplier_fullview(supplier_id):
    overview = get_supplier_overview(supplier_id)
    stats = get_supplier_stats(supplier_id)

    relations = {
        "last_orders": get_supplier_last_orders(supplier_id),
        "top_items": get_supplier_top_items(supplier_id),
        "warehouses": get_supplier_warehouses(supplier_id),
    }

    advanced = get_supplier_advanced_relations(supplier_id)

    return {
        "supplier_id": supplier_id,
        "overview": overview,
        "stats": stats,
        "relations": relations,
        "advanced": advanced,
    }    
    
# ============================================================
# ADVANCED RELATIONS (BACKWARD COMPATIBILITY)
# ============================================================
def get_supplier_advanced_relations(supplier_id):
    now = datetime.utcnow()

    def count_in_period(days):
        since = now - timedelta(days=days)
        return (
            db.session.query(func.count(PurchaseOrder.id))
            .filter(PurchaseOrder.supplier_id == supplier_id)
            .filter(PurchaseOrder.order_date >= since)
            .scalar()
        ) or 0

    freq_30 = count_in_period(30)
    freq_90 = count_in_period(90)
    freq_365 = count_in_period(365)

    min_order = (
        db.session.query(func.min(PurchaseOrder.grand_total))
        .filter(PurchaseOrder.supplier_id == supplier_id)
        .scalar()
    ) or 0

    max_order = (
        db.session.query(func.max(PurchaseOrder.grand_total))
        .filter(PurchaseOrder.supplier_id == supplier_id)
        .scalar()
    ) or 0

    last_3_orders = (
        db.session.query(PurchaseOrder.grand_total)
        .filter(PurchaseOrder.supplier_id == supplier_id)
        .order_by(PurchaseOrder.order_date.desc())
        .limit(3)
        .all()
    )
    avg_last_3 = (
        sum([float(o[0]) for o in last_3_orders]) / len(last_3_orders)
        if last_3_orders else 0
    )

    return {
        "purchase_frequency": {
            "last_30_days": int(freq_30),
            "last_90_days": int(freq_90),
            "last_365_days": int(freq_365),
        },
        "min_order_value": float(min_order),
        "max_order_value": float(max_order),
        "avg_last_3_orders": float(avg_last_3),
    }    
    
# ============================================================
# LAST ORDERS (BACKWARD COMPATIBILITY)
# ============================================================
def get_supplier_last_orders(supplier_id, limit=20):
    orders = (
        PurchaseOrder.query
        .filter_by(supplier_id=supplier_id)
        .order_by(PurchaseOrder.order_date.desc())
        .limit(limit)
        .all()
    )

    return [{
        "id": o.id,
        "po_number": o.po_number,
        "order_date": o.order_date,
        "status": o.status,
        "grand_total": float(o.grand_total or 0),
        "warehouse": o.warehouse.name if o.warehouse else None
    } for o in orders]


# ============================================================
# TOP ITEMS (BACKWARD COMPATIBILITY)
# ============================================================
def get_supplier_top_items(supplier_id, limit=20):
    rows = (
        db.session.query(
            Item.id,
            Item.name,
            func.sum(PurchaseOrderItem.quantity).label("total_qty"),
            func.sum(PurchaseOrderItem.total_price).label("total_amount"),
            func.max(PurchaseOrder.order_date).label("last_date"),
            func.avg(PurchaseOrderItem.unit_price).label("avg_price"),
            func.count(PurchaseOrderItem.id).label("purchase_count")
        )
        .join(PurchaseOrderItem, PurchaseOrderItem.item_id == Item.id)
        .join(PurchaseOrder, PurchaseOrder.id == PurchaseOrderItem.purchase_order_id)
        .filter(PurchaseOrder.supplier_id == supplier_id)
        .group_by(Item.id, Item.name)
        .order_by(func.sum(PurchaseOrderItem.total_price).desc())
        .limit(limit)
        .all()
    )

    return [{
        "item_id": r.id,
        "name": r.name,
        "total_qty": float(r.total_qty or 0),
        "total_amount": float(r.total_amount or 0),
        "avg_price": float(r.avg_price or 0),
        "purchase_count": int(r.purchase_count or 0),
        "last_date": r.last_date
    } for r in rows]


# ============================================================
# WAREHOUSES (BACKWARD COMPATIBILITY)
# ============================================================
def get_supplier_warehouses(supplier_id):
    rows = (
        db.session.query(
            Warehouse.id,
            Warehouse.name,
            Warehouse.location,
            func.count(PurchaseOrder.id).label("po_count"),
            func.sum(PurchaseOrder.grand_total).label("total_amount"),
            func.avg(PurchaseOrder.grand_total).label("avg_order_value"),
            func.max(PurchaseOrder.order_date).label("last_date")
        )
        .join(PurchaseOrder, PurchaseOrder.warehouse_id == Warehouse.id)
        .filter(PurchaseOrder.supplier_id == supplier_id)
        .group_by(Warehouse.id, Warehouse.name, Warehouse.location)
        .order_by(func.sum(PurchaseOrder.grand_total).desc())
        .all()
    )

    return [{
        "warehouse_id": r.id,
        "name": r.name,
        "location": r.location,
        "po_count": r.po_count,
        "total_amount": float(r.total_amount or 0),
        "avg_order_value": float(r.avg_order_value or 0),
        "last_date": r.last_date
    } for r in rows]    