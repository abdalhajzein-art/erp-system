from flask import Blueprint, request, jsonify, send_file, Response
from flask_login import current_user
from rbac.middleware.access_control import permission_required
import json



from flask import Response

from modules.customers.services.customers_service import (
    list_customers,
    get_customer,
    create_customer,
    update_customer,
    delete_customer,
    list_timeline,
    add_timeline,
    update_timeline,
    delete_timeline,
    list_files,
    save_file,
    rename_file,
    delete_file,
    get_customer_report_data,
    archive_customer,
    restore_customer,
    transfer_orders_and_delete,
)

from modules.sales_orders.models.sales_orders_model import SalesOrder
from modules.files.models.files_model import File
from modules.notifications.services.notifications_service import notify_customer

bp = Blueprint("customers_api", __name__, url_prefix="/customers/api")
full_bp = Blueprint("full_api", __name__, url_prefix="/full")

# ============================================================
# LIST CUSTOMERS
# ============================================================
@bp.get("")
@permission_required("customers.view")
def api_list():
    filters = {
        "q": request.args.get("q", "").strip(),
        "types": request.args.get("types", ""),
        "dynamic": request.args.get("dynamic", "{}"),
        "date_from": request.args.get("date_from", ""),
        "date_to": request.args.get("date_to", ""),
        "status": request.args.get("status", ""),
        "tags": request.args.get("tags", ""),
        "city": request.args.get("city", ""),
        "last_contact": request.args.get("last_contact", ""),
        "has_files": request.args.get("has_files", ""),
    }

    try:
        filters["dynamic"] = json.loads(filters["dynamic"])
    except Exception:
        filters["dynamic"] = {}

    items = list_customers(filters)
    return jsonify({"ok": True, "items": items})

# ============================================================
# SEARCH
# ============================================================
@bp.get("/search")
@permission_required("customers.view")
def api_customers_search():
    q = request.args.get("q", "").strip()

    from modules.customers.models.customers_model import Customer
    query = Customer.query

    if q:
        query = query.filter(Customer.name.ilike(f"%{q}%"))

    items = query.order_by(Customer.name.asc()).limit(20).all()

    return {
        "ok": True,
        "items": [
            {
                "id": c.id,
                "name": c.name,
                "phone": c.phone or "",
                "company": c.company_name or "",
            }
            for c in items
        ]
    }

# ============================================================
# DETAILS
# ============================================================
@bp.get("/<int:customer_id>")
@permission_required("customers.view")
def api_details(customer_id):
    data = get_customer(customer_id)
    if not data:
        return jsonify({"ok": False, "error": "not_found"}), 404
    return jsonify({"ok": True, "customer": data})

# ============================================================
# CREATE
# ============================================================
@bp.post("")
@permission_required("customers.edit")
def api_create():
    data = request.get_json() or {}

    try:
        customer = create_customer(data)

        from modules.customers.models.customers_model import Customer
        c = Customer.query.get(customer["id"])
        notify_customer("created", c)

        return jsonify({"ok": True, "customer": customer})
    except ValueError as e:
        return jsonify({"ok": False, "error": str(e)}), 400

# ============================================================
# UPDATE
# ============================================================
@bp.put("/<int:customer_id>")
@permission_required("customers.edit")
def api_update(customer_id):
    data = request.get_json() or {}

    try:
        customer = update_customer(customer_id, data)

        from modules.customers.models.customers_model import Customer
        c = Customer.query.get(customer_id)
        notify_customer("updated", c)

        return jsonify({"ok": True, "customer": customer})
    except ValueError as e:
        return jsonify({"ok": False, "error": str(e)}), 400

# ============================================================
# DELETE
# ============================================================
@bp.delete("/<int:customer_id>")
@permission_required("customers.delete")
def api_delete(customer_id):
    from modules.customers.models.customers_model import Customer
    c = Customer.query.get(customer_id)

    result = delete_customer(customer_id)

    if result.get("ok"):
        notify_customer("deleted", c)

    return jsonify(result), 200 if result.get("ok") else 400

# ============================================================
# ARCHIVE
# ============================================================
@bp.post("/<int:customer_id>/archive")
@permission_required("customers.edit")
def api_archive(customer_id):
    from modules.customers.models.customers_model import Customer
    c = Customer.query.get(customer_id)

    result = archive_customer(customer_id)

    if result.get("ok"):
        notify_customer("archived", c)

    return jsonify(result), 200 if result.get("ok") else 400

# ============================================================
# RESTORE
# ============================================================
@bp.post("/<int:customer_id>/restore")
@permission_required("customers.edit")
def api_restore(customer_id):
    from modules.customers.models.customers_model import Customer
    c = Customer.query.get(customer_id)

    result = restore_customer(customer_id)

    if result.get("ok"):
        notify_customer("restored", c)

    return jsonify(result), 200 if result.get("ok") else 400

# ============================================================
# LIST ARCHIVED
# ============================================================
@bp.get("/archived")
@permission_required("customers.view")
def api_archived():
    items = list_customers({"status": "archived"})
    return jsonify({"ok": True, "items": items})

# ============================================================
# ORDERS
# ============================================================
@bp.get("/<int:customer_id>/orders")
@permission_required("customers.view")
def api_orders(customer_id):
    orders = SalesOrder.query.filter_by(customer_id=customer_id).all()
    return jsonify({"ok": True, "orders": [o.to_dict() for o in orders]})

# ============================================================
# TIMELINE
# ============================================================
@bp.get("/<int:customer_id>/timeline")
@permission_required("customers.view")
def api_timeline(customer_id):
    return jsonify({"ok": True, "items": list_timeline(customer_id)})

@bp.post("/<int:customer_id>/timeline")
@permission_required("customers.edit")
def api_add_timeline(customer_id):
    data = request.get_json() or {}
    return jsonify({"ok": True, "item": add_timeline(customer_id, data)})

@bp.put("/<int:customer_id>/timeline/<int:note_id>")
@permission_required("customers.edit")
def api_update_timeline(customer_id, note_id):
    data = request.get_json() or {}
    try:
        return jsonify({"ok": True, "item": update_timeline(customer_id, note_id, data)})
    except ValueError as e:
        return jsonify({"ok": False, "error": str(e)}), 400

@bp.delete("/<int:customer_id>/timeline/<int:note_id>")
@permission_required("customers.edit")
def api_delete_timeline(customer_id, note_id):
    delete_timeline(customer_id, note_id)
    return jsonify({"ok": True})

# ============================================================
# FILES — USING GLOBAL FILE SYSTEM
# ============================================================
from modules.files.models.files_model import File
from extensions import db
import os
from werkzeug.utils import secure_filename

UPLOAD_ROOT = "uploads"


@bp.get("/<int:customer_id>/files")
@permission_required("customers.files.view")
def api_files(customer_id):
    files = File.query.filter_by(
        entity_type="customer",
        entity_id=customer_id
    ).order_by(File.created_at.desc()).all()

    return jsonify({
        "ok": True,
        "items": [f.to_dict() for f in files]
    })


@bp.post("/<int:customer_id>/files")
@permission_required("customers.files.upload")
def api_upload(customer_id):
    if "file" not in request.files:
        return jsonify({"ok": False, "error": "no_file"}), 400

    file = request.files["file"]

    # إنشاء مجلد العميل
    folder = os.path.join(UPLOAD_ROOT, "customer", str(customer_id))
    os.makedirs(folder, exist_ok=True)

    filename = secure_filename(file.filename)
    full_path = os.path.join(folder, filename)

    file.save(full_path)

    new_file = File(
        entity_type="customer",
        entity_id=customer_id,
        name=filename,
        path=filename,
        mimetype=file.mimetype,
        size=os.path.getsize(full_path),
        tenant_id=g.current_tenant_id  # 🔥 أهم سطر
    )

    db.session.add(new_file)
    db.session.commit()
    db.session.refresh(new_file)  # 🔥 يمنع ObjectDeletedError

    return jsonify({"ok": True, "file": new_file.to_dict()})


@bp.put("/<int:customer_id>/files/<int:file_id>")
@permission_required("customers.files.upload")
def api_rename_file(customer_id, file_id):
    data = request.get_json() or {}
    new_name = (data.get("name") or "").strip()

    f = File.query.filter_by(
        id=file_id,
        entity_type="customer",
        entity_id=customer_id
    ).first_or_404()

    new_name = secure_filename(new_name)
    if not new_name:
        return jsonify({"ok": False, "error": "name_required"}), 400

    old_path = f.full_path
    new_path = os.path.join(UPLOAD_ROOT, "customer", str(customer_id), new_name)

    os.rename(old_path, new_path)

    f.name = new_name
    f.path = new_name
    db.session.commit()

    return jsonify({"ok": True, "file": f.to_dict()})


@bp.delete("/<int:customer_id>/files/<int:file_id>")
@permission_required("customers.files.delete")
def api_delete_file(customer_id, file_id):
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

    return jsonify({"ok": True})


@bp.get("/files/<int:file_id>/download")
@permission_required("customers.files.view")
def api_download(file_id):
    f = File.query.get_or_404(file_id)

    return send_file(
        f.full_path,
        mimetype=f.mimetype,
        as_attachment=True,
        download_name=f.name,
    )
    
# ============================================================
# TRANSFER
# ============================================================
@bp.post("/<int:customer_id>/transfer")
@permission_required("customers.edit")
def api_transfer(customer_id):
    data = request.get_json() or {}
    new_customer_id = data.get("new_customer_id")

    if not new_customer_id:
        return jsonify({"ok": False, "error": "new_customer_required"}), 400

    from modules.customers.models.customers_model import Customer
    old_c = Customer.query.get(customer_id)
    new_c = Customer.query.get(new_customer_id)

    result = transfer_orders_and_delete(customer_id, new_customer_id)

    if result.get("ok"):
        notify_customer("transferred_orders", old_c, {
            "count": result.get("transferred_orders", 0),
            "to_name": new_c.name if new_c else "عميل آخر"
        })

    return jsonify(result), 200 if result.get("ok") else 400
    
# ============================================================
#   CUSTOMER OPERATIONS PROFILE — FIXED VERSION
# ============================================================
from flask_login import login_required
from modules.tenants.models.tenant_model import Tenant
from core.dna.context import get_sector_context
from core.knowledge_engine.loader import load_sector_kg
from core.knowledge_engine.expander import KnowledgeExpander
from core.dna.dna_builder import build_dna


@full_bp.get("/customers/<int:customer_id>/operations-profile")
@login_required
def api_customer_operations_profile(customer_id):
    """
    يرجّع فقط الحقول التشغيلية (operations_profile)
    الجاهزة لمودال أمر البيع SOAddModal
    """

    from modules.customers.models.customers_model import Customer

    customer = Customer.query.get(customer_id)
    if not customer:
        return {"ok": False, "fields": []}, 404

    # ------------------------------------------------------------
    # 1) جلب القطاع + sub_sector — من المصدر الموحّد SectorContext
    #    (dna_json → settings_json → الأعمدة) بدل التخمين في كل واجهة
    # ------------------------------------------------------------
    tenant = Tenant.get_current()
    ctx = get_sector_context(tenant)
    # قطاع غير محدد → سلسلة فارغة (نفس العقد السابق) حتى يُحمَّل KG فارغ
    sector = ctx.code if ctx.is_resolved else ""
    sub_sector = ctx.sub_sector
    sub_sectors = [sub_sector] if sub_sector else []

    # ------------------------------------------------------------
    # 2) تحميل KG
    # ------------------------------------------------------------
    kg = load_sector_kg(sector) or {}

    # ------------------------------------------------------------
    # 3) بناء DNA
    # ------------------------------------------------------------
    dna = build_dna(sector, sub_sectors, kg, mode="customer")

    # ------------------------------------------------------------
    # 4) Expand KG → استخراج operations_profile
    # ------------------------------------------------------------
    expander = KnowledgeExpander()
    expanded = expander.expand(kg, dna)

    operations_profile = expanded.get("operations_profile", {})
    operations_fields = operations_profile.get("fields", [])

    # ------------------------------------------------------------
    # 5) تعبئة خيارات الـ select من options_ref
    # ------------------------------------------------------------
    def build_options_from_ref(ref_name):
        items = kg.get(ref_name) or []
        options = []
        for item in items:
            if isinstance(item, dict):
                value = item.get("value")
                label = item.get("label_ar") or item.get("label") or value
                if value is None:
                    continue
                options.append({"value": value, "label": label})
        return options

    for f in operations_fields:
        if f.get("type") == "select":
            # إذا عنده options جاهزة
            if "options" in f and not f.get("options_ref"):
                if f["options"] and isinstance(f["options"][0], str):
                    f["options"] = [{"value": x, "label": x} for x in f["options"]]
                continue

            # إذا عنده options_ref
            ref = f.get("options_ref")
            if ref and ref in kg:
                f["options"] = build_options_from_ref(ref)

    # ------------------------------------------------------------
    # 6) إزالة التكرار
    # ------------------------------------------------------------
    unique = {}
    for f in operations_fields:
        unique[f["name"]] = f

    return {
        "ok": True,
        "fields": list(unique.values())
    }

@full_bp.get("/customers/<int:customer_id>/full-profile")
@login_required
def api_customer_full_profile(customer_id):
    """
    API شامل يرجّع:
    - بيانات العميل
    - KG + DNA
    - service_profile + service_ui_profile
    - sales_profile + sales_ui_profile
    - operations_profile + operations_ui_profile
    - customer_ui_profile + item_ui_profile
    - reports + workflows + rules
    """

    from modules.customers.models.customers_model import Customer
    from core.knowledge_engine.loader import load_sector_kg
    from core.dna.dna_builder import build_dna
    from core.profiles.generator import generate_profiles
    from modules.tenants.models.tenant_model import Tenant

    # ------------------------------------------------------------
    # 1) جلب بيانات العميل
    # ------------------------------------------------------------
    customer = Customer.query.get(customer_id)
    if not customer:
        return jsonify({"ok": False, "error": "not_found"}), 404

    # ------------------------------------------------------------
    # 2) جلب القطاع + sub_sector — من المصدر الموحّد SectorContext
    #    (كان يقرأ tenant.sector وحده: عمود لم يكن يُكتب أبداً → DNA فارغ
    #    لكل شركة حقيقية. انظر tests/test_dna_context.py)
    # ------------------------------------------------------------
    tenant = Tenant.get_current()
    ctx = get_sector_context(tenant)
    sector = ctx.code if ctx.is_resolved else ""
    sub_sector = ctx.sub_sector
    sub_sectors = [sub_sector] if sub_sector else []

    # ------------------------------------------------------------
    # 3) تحميل KG القطاع
    # ------------------------------------------------------------
    kg = load_sector_kg(sector) or {}

    # ------------------------------------------------------------
    # 4) بناء DNA
    # ------------------------------------------------------------
    dna = build_dna(sector, sub_sectors, kg, mode="customer")

    # ------------------------------------------------------------
    # 5) تشغيل generator الجديد
    # ------------------------------------------------------------
    profiles = generate_profiles(dna)

    # ------------------------------------------------------------
    # 6) استخراج البروفايلات المطلوبة
    # ------------------------------------------------------------
    service_profile = profiles.get("service_profile", {})
    service_ui_profile = profiles.get("service_ui_profile", [])

    sales_profile = profiles.get("sales_profile", {})
    sales_ui_profile = profiles.get("sales_ui_profile", [])

    operations_profile = profiles.get("operations_profile", {})
    operations_ui_profile = profiles.get("operations_ui_profile", [])

    customer_ui_profile = profiles.get("customer_ui_profile", [])
    item_ui_profile = profiles.get("item_ui_profile", [])

    reports = profiles.get("reports_profile", {})
    workflows = profiles.get("workflows", {})
    rules = profiles.get("rules", {})

    # ------------------------------------------------------------
    # 7) تجميع الرد النهائي
    # ------------------------------------------------------------
    return jsonify({
        "ok": True,

        # بيانات العميل
        "customer": customer.to_dict(),

        # KG + DNA
        "kg": kg,
        "dna": dna,

        # Service modal
        "service_profile": service_profile,
        "service_ui_profile": service_ui_profile,

        # Sales modal (SOAddModal)
        "sales_profile": sales_profile,
        "sales_ui_profile": sales_ui_profile,

        # Operations (dynamic_ops)
        "operations_profile": operations_profile,
        "operations_ui_profile": operations_ui_profile,

        # UI profiles
        "customer_ui_profile": customer_ui_profile,
        "item_ui_profile": item_ui_profile,

        # Reports + workflows + rules
        "reports": reports,
        "workflows": workflows,
        "rules": rules,
    })

from modules.customers.models.customers_model import CustomerService
from sqlalchemy import func
import json


# ============================================================
# ADD SERVICE (POST)
# 🔒 محمي: كان مكشوفاً — كتابة سجلات خدمة على أي عميل بلا توثيق
# ============================================================
@bp.post("/<int:customer_id>/services")
@login_required
@permission_required("customers.edit")
def api_add_service(customer_id):
    data = request.json or {}

    total_amount = data.pop("total_amount", None)

    service = CustomerService(
        customer_id=customer_id,
        dynamic_fields=json.dumps(data, ensure_ascii=False),
        total_amount=total_amount
    )

    db.session.add(service)
    db.session.commit()

    return jsonify({"ok": True})


# ============================================================
# SERVICE HISTORY (GET)
# ============================================================
@bp.get("/<int:customer_id>/services/history")
def api_service_history(customer_id):
    items = CustomerService.query \
        .filter_by(customer_id=customer_id) \
        .order_by(CustomerService.date.desc()) \
        .all()

    return jsonify({
        "ok": True,
        "items": [s.to_dict() for s in items]
    })


# ============================================================
# SERVICE SUMMARY (GET)
# ============================================================
@bp.get("/<int:customer_id>/services/summary")
def api_service_summary(customer_id):
    q = db.session.query(
        func.max(CustomerService.date),
        func.count(CustomerService.id),
        func.sum(CustomerService.total_amount)
    ).filter(CustomerService.customer_id == customer_id).first()

    last_date = q[0].strftime("%Y-%m-%d") if q[0] else None

    return jsonify({
        "ok": True,
        "summary": {
            "last_service_date": last_date,
            "services_count": q[1] or 0,
            "total_cost": q[2] or 0,
        }
    })    
# ============================================================
# TRANSFERS LOG
# ============================================================
@bp.get("/transfers-log")
@permission_required("customers.view")
def api_transfers_log():
    from modules.customers.models.customers_model import CustomerTransferLog, Customer

    logs = CustomerTransferLog.query.order_by(
        CustomerTransferLog.created_at.desc()
    ).all()

    result = []
    for log in logs:
        old_c = Customer.query.get(log.old_customer_id)
        new_c = Customer.query.get(log.new_customer_id)

        result.append({
            "id": log.id,
            "old_customer_id": log.old_customer_id,
            "old_customer_name": old_c.name if old_c else "—",
            "new_customer_id": log.new_customer_id,
            "new_customer_name": new_c.name if new_c else "—",
            "orders_count": log.orders_count,
            "created_at": log.created_at.strftime("%Y-%m-%d %H:%M"),
        })

    return jsonify({"ok": True, "items": result})

# ============================================================
# UI PROFILE — DYNAMIC FROM ACTIVE TENANT SECTOR KG
# ============================================================
@bp.get("/ui-profile")
@permission_required("customers.add")
def api_customer_ui_profile():
    from core.knowledge_engine.loader import load_sector_kg
    from modules.tenants.models.tenant_model import Tenant

    tenant = Tenant.get_current()
    if not tenant:
        return jsonify({"ok": True, "sector": None, "customer_ui_profile": [], "fields": []})

    # القطاع من المصدر الموحّد (dna_json → settings_json → الأعمدة)
    ctx = get_sector_context(tenant)
    sector = ctx.code if ctx.is_resolved else None
    if not sector:
        return jsonify({"ok": True, "sector": None, "customer_ui_profile": [], "fields": []})

    kg = load_sector_kg(sector, mode="customer") or {}
    ui = kg.get("ui") if isinstance(kg.get("ui"), dict) else {}
    fields = kg.get("fields") if isinstance(kg.get("fields"), list) else []

    return jsonify({
        "ok": True,
        "sector": sector,
        "customer_ui_profile": ui,
        "fields": fields,
    })
    
@bp.get("/list")
@permission_required("customers.view")
def api_list_customers_old_route():
    filters = {
        "q": request.args.get("q", "").strip(),
        "types": request.args.get("types", ""),
        "dynamic": request.args.get("dynamic", "{}"),
        "date_from": request.args.get("date_from", ""),
        "date_to": request.args.get("date_to", ""),
        "status": request.args.get("status", ""),
        "tags": request.args.get("tags", ""),
        "city": request.args.get("city", ""),
        "last_contact": request.args.get("last_contact", ""),
        "has_files": request.args.get("has_files", ""),
    }

    try:
        filters["dynamic"] = json.loads(filters["dynamic"])
    except Exception:
        filters["dynamic"] = {}

    items = list_customers(filters)
    return jsonify({"ok": True, "items": items})
    
@bp.post("/dynamic/add")
@permission_required("customers.add")
def api_dynamic_add_customer_old_route():
    data = request.get_json() or {}

    dynamic_fields = data.get("dynamic", {})

    payload = {
        "name": data.get("name"),
        "phone": data.get("phone"),
        "email": data.get("email"),
        "address": data.get("address"),
        "notes": data.get("notes"),
        "status": data.get("status", "active"),
        "tags": data.get("tags", ""),
        "dynamic_fields": dynamic_fields
    }

    try:
        customer = create_customer(payload)
        return jsonify({"ok": True, "customer": customer})
    except ValueError as e:
        return jsonify({"ok": False, "error": str(e)}), 400            
# ============================================================
# OLD ROUTE: DETAILS (BACKWARD COMPATIBILITY)
# ============================================================
@bp.get("/details/<int:customer_id>")
@permission_required("customers.view")
def api_details_old_route(customer_id):
    data = get_customer(customer_id)
    if not data:
        return jsonify({"ok": False, "error": "not_found"}), 404
    return jsonify({"ok": True, "customer": data})        
# ============================================================
# OLD ROUTE: UPDATE (BACKWARD COMPATIBILITY)
# ============================================================
@bp.put("/update/<int:customer_id>")
@permission_required("customers.edit")
def api_update_old_route(customer_id):
    data = request.get_json() or {}

    try:
        customer = update_customer(customer_id, data)

        from modules.customers.models.customers_model import Customer
        c = Customer.query.get(customer_id)
        notify_customer("updated", c)

        return jsonify({"ok": True, "customer": customer})
    except ValueError as e:
        return jsonify({"ok": False, "error": str(e)}), 400    
# ============================================================
# OLD ROUTE: ARCHIVE (BACKWARD COMPATIBILITY)
# ============================================================
@bp.post("/archive/<int:customer_id>")
@permission_required("customers.edit")
def api_archive_old_route(customer_id):
    from modules.customers.models.customers_model import Customer
    c = Customer.query.get(customer_id)

    result = archive_customer(customer_id)

    if result.get("ok"):
        notify_customer("archived", c)

    return jsonify(result), 200 if result.get("ok") else 400        
    
from modules.reports.services.excel_to_html import excel_to_html_bytes
from flask import request

@bp.post("/<int:customer_id>/report/pdf-excel")
@login_required
@permission_required("customers.view")
def customer_report_pdf_excel(customer_id):
    file = request.files.get("file")
    if not file:
        return "NO FILE", 400

    excel_bytes = file.read()

    # تحويل Excel → HTML
    html_content = excel_to_html_bytes(excel_bytes)

    # صفحة HTML كاملة + print تلقائي
    full_html = f"""
    <!DOCTYPE html>
    <html lang="ar">
    <head>
        <meta charset="utf-8" />
        <title>تقرير العميل</title>
    </head>
    <body>
        {html_content}
        <script>
            window.onload = () => window.print();
        </script>
    </body>
    </html>
    """

    return full_html
    
from flask import Blueprint, jsonify, g
from modules.customers.services.customer_analytics_service import build_customer_analytics

@bp.get("/<int:customer_id>/analytics")
def customer_analytics(customer_id):
    from flask import session
    from flask_login import current_user
    tenant_id = getattr(g, "current_tenant_id", None) or session.get("current_tenant_id")
    if tenant_id is None and current_user and current_user.is_authenticated:
        tenant_id = getattr(current_user, "tenant_id", None)
    if tenant_id is None:
        return jsonify({"ok": False, "error": "tenant_not_set"}), 400

    try:
        data = build_customer_analytics(customer_id, int(tenant_id))
    except Exception:
        data = {
            "sales": {"orders_count": 0, "total_sales": 0, "avg_order": 0, "last_order": None, "last_30_total": 0, "last_30_count": 0},
            "engagement": {"timeline_count": 0, "last_contact": None, "last_30_contacts_count": 0}
        }
    if not isinstance(data, dict) or data.get("ok") is False or "sales" not in data:
        data = {
            "sales": {"orders_count": 0, "total_sales": 0, "avg_order": 0, "last_order": None, "last_30_total": 0, "last_30_count": 0},
            "engagement": {"timeline_count": 0, "last_contact": None, "last_30_contacts_count": 0}
        }
    return jsonify({"ok": True, "analytics": data})

# ============================================================
# DEPRECATION HEADERS FOR LEGACY BACKWARD-COMPAT ROUTES
# ============================================================
_LEGACY_CUSTOMER_ENDPOINTS = {
    "customers_api.api_list_customers_old_route",
    "customers_api.api_dynamic_add_customer_old_route",
    "customers_api.api_details_old_route",
    "customers_api.api_update_old_route",
    "customers_api.api_archive_old_route",
}

@bp.after_request
def _mark_legacy_customer_routes(resp):
    from flask import request
    if request.endpoint in _LEGACY_CUSTOMER_ENDPOINTS:
        resp.headers["Deprecation"] = "true"
        resp.headers["X-DNA-Deprecated"] = "true"
    return resp
