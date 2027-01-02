import os
import sys
import time

from dotenv import load_dotenv
from flask import Flask, Response, request, render_template, stream_with_context, send_from_directory, g, session, jsonify
from flask_mail import Mail
from flask_login import LoginManager, current_user

from config import Config
from extensions import db, migrate
from sqlalchemy import event
from sqlalchemy.engine import Engine

# ============================================================
#   تعديل: إضافة PRAGMA المحسنة للأداء (SQLite فقط)
# ============================================================
@event.listens_for(Engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    # 🔧 حماية: PRAGMA خاص بـ SQLite فقط — لا يعمل على Postgres
    import sqlite3
    if not isinstance(dbapi_connection, sqlite3.Connection):
        return
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA synchronous=NORMAL")
    cursor.execute("PRAGMA busy_timeout=5000")
    cursor.close()


# ============================================================
#   تحميل ملفات البيئة
# ============================================================

if os.path.exists(".env.local"):
    load_dotenv(".env.local", override=True)
else:
    load_dotenv(override=True)

sys.dont_write_bytecode = True

mail = Mail()

# ============================================================
#   SSE Connections
# ============================================================

sse_connections = {}   # user_id → queue list


def _resolve_sse_enabled() -> bool:
    """قناة SSE الدائمة تحجز عاملاً (worker) لكل تبويب مفتوح.
    على بيئات العمال المحدودة (PythonAnywhere) يكفي تبويبان لتعطيل الموقع كاملاً
    ("يتعذر الخادم"). لذلك:
      - SSE_ENABLED=0 يُعطّلها صراحةً في أي بيئة.
      - تُعطَّل تلقائياً عند اكتشاف PythonAnywhere ما لم يُضبط SSE_ENABLED=1 صراحةً.
    عند التعطيل يعتمد الطرد الآمن على الاستقصاء الخفيف (/session/ping) عبر force_logout_sse.js.
    """
    explicit = os.environ.get("SSE_ENABLED")
    if explicit is not None:
        return explicit.strip() != "0"
    if os.environ.get("PYTHONANYWHERE_DOMAIN") or os.environ.get("PYTHONANYWHERE_SITE"):
        return False
    return True


SSE_ENABLED = _resolve_sse_enabled()


_DIAG_LOG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'instance', 'deploy.log')


def create_app():
    app = Flask(__name__)
    app.config["SSE_ENABLED"] = SSE_ENABLED  # يُقرأ في base.html لاختيار SSE أو الاستقصاء

    # ============================================================
    #   dated_url_for لكسر الكاش أثناء التطوير
    # ============================================================

    from flask import url_for

    def dated_url_for(endpoint, **values):
        if endpoint == 'static' and app.config.get("DEBUG", False):
            filename = values.get('filename', None)
            if filename:
                file_path = os.path.join(app.root_path, endpoint, filename)
                if os.path.isfile(file_path):
                    values['v'] = int(os.stat(file_path).st_mtime)
                else:
                    values['v'] = int(time.time())
        return url_for(endpoint, **values)

    app.jinja_env.globals['url_for'] = dated_url_for

    # ============================================================
    #   تهيئة مسارات Jinja
    # ============================================================

    app.jinja_loader.searchpath.append(os.path.join(app.root_path, "templates"))
    app.jinja_loader.searchpath.append(os.path.join(app.root_path, "rbac", "templates"))

    modules_dir = os.path.join(app.root_path, "modules")

    if os.path.isdir(modules_dir):
        for module in os.listdir(modules_dir):
            module_path = os.path.join(modules_dir, module)
            templates_path = os.path.join(module_path, "templates")
            if os.path.isdir(templates_path):
                app.jinja_loader.searchpath.append(templates_path)

    # ============================================================
    #   static folders لكل modules
    # ============================================================

    def register_static_folder(app, module_name, static_root):
        nested_path = os.path.join(static_root, module_name)

        if os.path.isdir(nested_path):
            folder_to_serve = nested_path
        else:
            folder_to_serve = static_root

        endpoint_name = f"static_{module_name}"

        @app.route(f"/static/{module_name}/<path:filename>", endpoint=endpoint_name)
        def serve_static(filename, folder_path=folder_to_serve):
            return send_from_directory(folder_path, filename)

    if os.path.isdir(modules_dir):
        for module in os.listdir(modules_dir):
            module_path = os.path.join(modules_dir, module)
            static_path = os.path.join(module_path, "static")

            if os.path.isdir(static_path):
                register_static_folder(app, module, static_path)

    # ============================================================
    #   تسجيل auth أولاً
    # ============================================================

    from rbac.routes.auth_routes import bp as auth_bp
    app.register_blueprint(auth_bp)

    # ============================================================
    #   PUBLIC ROUTES (Register Company)
    # ============================================================

    from modules.users.routes.public_routes import public_bp
    app.register_blueprint(public_bp)

    # ============================================================
    #   النشر التلقائي (GitHub Webhook) — مسار عام محمي بتوقيع HMAC
    # ============================================================

    from deploy_webhook import bp as deploy_webhook_bp
    app.register_blueprint(deploy_webhook_bp)

    # ============================================================
    #   تحميل الإعدادات
    # ============================================================

    app.config.from_object(Config)
    # print("DEBUG_SECRET_KEY =", app.config.get("SECRET_KEY"))

    # ============================================================
    #   Extensions
    # ============================================================

    db.init_app(app)
    migrate.init_app(app, db)
    from modules.tenants.models.tenant_model import Tenant
    from modules.pos.models.pos_model import PosSale
    from modules.billing.models.billing_model import SubscriptionInvoice
    from modules.tax_compliance.models.compliance_model import TaxSetting, FiscalPeriodLock, ComplianceAuditLog
    mail.init_app(app)

    # ============================================================
    #   Global Multi‑Tenant ORM Enforcement (الحارس المعدل)
    #
    #   قواعد العزل (مصدر واحد للحقيقة: load_tenant_context أدناه):
    #   1) مستخدم عادي → كل قراءة لنموذج يملك tenant_id تُقيَّد بمستأجر الجلسة.
    #   2) مستخدم موثّق بلا شركة وليس مالك نظام → fail-closed: لا يرى أي صف
    #      ذي نطاق مستأجر (وليس «يرى الجميع» كما كان قبل PR #3).
    #   3) مالك النظام (is_system_owner) ومسارات /system-owner → خارج الفلتر.
    #   4) الكتابة: tenant_id يُشتق من الجلسة حصراً — صف جديد أو تعديل يحمل
    #      مستأجراً آخر يُثبَّت على مستأجر الجلسة (لا يُقبل من العميل).
    # ============================================================

    from sqlalchemy import event, false, inspect as sa_inspect
    from sqlalchemy.orm import Session
    from sqlalchemy.sql import Select
    from flask import g, request, has_request_context

    from sqlalchemy.orm import with_loader_criteria

    def _owner_bypasses_filter() -> bool:
        return request.path.startswith("/system-owner") or bool(getattr(g, "is_system_owner", False))

    def _is_tenant_scoped(obj) -> bool:
        """عمود tenant_id في جدار النموذج نفسه (لا خاصية Python عابرة)."""
        return "tenant_id" in sa_inspect(obj).mapper.columns

    @event.listens_for(Session, "do_orm_execute")
    def add_tenant_filter(execute_state):

        # ============================================================
        #   (المرحلة 4) التحديث والحذف الجماعي بمستأجر الجلسة فقط
        #   الفلتر كان يطبَّق على SELECT وحدها، فكان Query.update()/delete()
        #   (وupdate()/delete() بأسلوب 2.0) يعدّلان صفوف أي مستأجر إذا عُرف
        #   معرّفها. الآن يُضاف شرط tenant_id لكل عبارة UPDATE/DELETE على جدول
        #   يملك العمود — مالم يكن الطلب من منطقة مالك النظام أو بلا سياق مستأجر.
        # ============================================================
        if has_request_context() and (execute_state.is_update or execute_state.is_delete):
            if not _owner_bypasses_filter():
                tenant_id = getattr(g, "current_tenant_id", None)
                fail_closed = bool(getattr(g, "tenant_context_missing", False))
                if tenant_id is not None or fail_closed:
                    table = getattr(execute_state.statement, "table", None)
                    if table is not None and "tenant_id" in table.c:
                        criterion = false() if fail_closed else (table.c.tenant_id == tenant_id)
                        execute_state.statement = execute_state.statement.where(criterion)
            return

        if not has_request_context() or not execute_state.is_select:
            return

        if _owner_bypasses_filter():
            return

        tenant_id = getattr(g, "current_tenant_id", None)
        fail_closed = bool(getattr(g, "tenant_context_missing", False))
        if tenant_id is None and not fail_closed:
            return

        # معيار العزل: مستأجر الجلسة، أو «لا شيء» للمستخدم الموثّق بلا شركة.
        # الشرط يُقيَّم خارج الـ lambda: SQLAlchemy يتتبع متغيرات الإغلاق لبناء مفتاح
        # كاش للعبارة، فلا يجوز أن يعتمد شكل المعيار على قيمة داخلها.
        if fail_closed:
            def tenant_criterion(cls):
                return false()
        else:
            def tenant_criterion(cls):
                return cls.tenant_id == tenant_id

        # فرض عزل المستأجر عبر with_loader_criteria (يعمل مع JOINs)
        mapper = getattr(execute_state, "bind_mapper", None)
        if mapper is not None and hasattr(mapper.class_, "tenant_id"):
            execute_state.statement = execute_state.statement.options(
                with_loader_criteria(
                    mapper.class_,
                    tenant_criterion,
                    include_aliases=True,
                )
            )
        # فرض العزل على جميع النماذج المربوطة في استعلامات SELECT متعددة الجداول
        for m in getattr(execute_state, "all_mappers", ()):
            cls = getattr(m, "class_", None)
            if cls is not None and hasattr(cls, "tenant_id"):
                execute_state.statement = execute_state.statement.options(
                    with_loader_criteria(
                        cls,
                        tenant_criterion,
                        include_aliases=True,
                    )
                )

    @event.listens_for(Session, "before_flush")
    def enforce_tenant_on_write(session_obj, flush_context, instances):
        """tenant_id يُشتق من الجلسة حصراً: يُملأ إن غاب، ويُثبَّت إن حمله العميل
        لشركة أخرى (صف جديد أو تعديل صف قائم). ومن لا سياق مستأجر له (موثّق بلا
        شركة) لا يكتب باسم أي شركة: يُثبَّت على NULL فيبقى غير مرئي للمستأجرين."""
        if not has_request_context() or _owner_bypasses_filter():
            return
        tenant_id = getattr(g, "current_tenant_id", None)
        if tenant_id is None and not getattr(g, "tenant_context_missing", False):
            return  # طلب بلا سياق مستأجر (عام/مفاتيح API/خلفية): يضبط سياقه بنفسه
        for obj in session_obj.new:
            if _is_tenant_scoped(obj) and getattr(obj, "tenant_id", None) != tenant_id:
                setattr(obj, "tenant_id", tenant_id)
        for obj in session_obj.dirty:
            if not _is_tenant_scoped(obj):
                continue
            history = sa_inspect(obj).attrs.tenant_id.history
            if history.has_changes() and getattr(obj, "tenant_id", None) != tenant_id:
                setattr(obj, "tenant_id", tenant_id)

    # ============================================================
    #   🧱 حارس القيد المزدوج على مستوى الجلسة (المرحلة 4)
    #   كل قيد يصل إلى flush — من الخدمة أو من أي إنشاء مباشر بالـ ORM — يُفحص:
    #   متوازن، بسطرين فعّالين، بلا مبالغ سالبة، وكل حساباته تخص شركة القيد.
    #   التركيب idempotent (مرة واحدة لصنف Session).
    # ============================================================
    from modules.accounting.services.entry_guard import install_journal_guard

    install_journal_guard()

    # ============================================================
    #   SQLite PRAGMA (إضافية — SQLite فقط + لا تكسر الإقلاع)
    # ============================================================

    from sqlalchemy import text

    try:
        with app.app_context():
            engine = db.get_engine()
            if engine.dialect.name == "sqlite":
                with engine.connect() as conn:
                    conn.execute(text("PRAGMA journal_mode=WAL"))
                    conn.execute(text("PRAGMA synchronous=NORMAL"))
                    conn.execute(text("PRAGMA busy_timeout=5000"))
    except Exception as e:
        # فشل ضبط PRAGMA لا يجب أن يمنع تشغيل التطبيق
        print(f"⚠ تخطي PRAGMA الأولية: {e}")

    # ============================================================
    #   Login Manager
    # ============================================================

    login_manager = LoginManager()
    login_manager.login_view = "auth.login"
    # "strong" تربط الجلسة بعنوان IP الطالب (remote_addr) — وخلف وكلاء PythonAnywhere
    # يتغيّر هذا العنوان بين الاتصالات فيُسجَّل خروج المستخدم بمجرد فتح تبويب جديد.
    # "basic" تكتفي بوضع علامة "غير حديثة" دون خروج؛ والحماية الفعلية من سرقة الجلسة
    # هي بصمتنا (المتصفح + رمز الجهاز) في Session.validate_security.
    login_manager.session_protection = "basic"
    login_manager.init_app(app)

    from rbac.models.users import User

    @login_manager.user_loader
    def load_user(user_id):
        try:
            return db.session.get(User, int(user_id))
        except Exception:
            db.session.rollback()
            return None

    # ============================================================
    #   Inject can() في Jinja
    # ============================================================

    from rbac.middleware.access_control import can

    @app.context_processor
    def inject_can():
        return dict(can=can)

    # ============================================================
    #   Built-in Zero-Dependency CSRF Protection
    # ============================================================
    import hmac as _hmac
    import secrets as _secrets

    def get_csrf_token():
        token = session.get("_csrf_token")
        if not token:
            token = _secrets.token_urlsafe(32)
            session["_csrf_token"] = token
        return token

    @app.context_processor
    def inject_csrf_token():
        return dict(csrf_token=get_csrf_token)

    @app.before_request
    def protect_csrf():
        if not app.config.get("CSRF_ENABLED", True) or app.config.get("TESTING", False):
            return
        if request.method in ("GET", "HEAD", "OPTIONS", "TRACE"):
            return
        # Exempt HMAC-verified webhooks
        if request.path.startswith("/webhook/"):
            return
        expected = session.get("_csrf_token")
        supplied = (
            request.headers.get("X-CSRF-Token")
            or request.headers.get("X-CSRFToken")
            or request.form.get("csrf_token")
        )
        if not expected or not supplied or not _hmac.compare_digest(str(expected), str(supplied)):
            from flask import jsonify, abort
            if request.is_json or request.path.startswith("/api/"):
                return jsonify({"error": "CSRF token missing or invalid"}), 403
            abort(403)

    # ============================================================
    #   API Blueprints
    # ============================================================

    from rbac.api.user_permissions_api import bp as user_permissions_api
    from rbac.api.userroles_api import bp as userroles_api
    from rbac.api.rolepermissions_api import bp as rolepermissions_api
    from rbac.api.user_permission_overrides_api import bp as user_permission_overrides_api

    from modules.suppliers.api.suppliers_api import bp as suppliers_api_bp
    from modules.sales_orders.api.sales_orders_api import bp as sales_orders_api_bp
    from modules.sales_orders.api.sales_orders_api import full_bp as sales_orders_full_bp
    from modules.purchase_orders.api.purchase_orders_api import bp as purchase_orders_api_bp
    from modules.expenses.api.expenses_api import bp as expenses_api_bp
    from modules.logs.api.logs_api import bp as logs_api_bp
    from modules.notifications.api.notifications_api import bp as notifications_api_bp
    from modules.profile.api.profile_api import bp as profile_api_bp
    from modules.settings.api.settings_api import bp as settings_api_bp
    from modules.welcome.api.welcome_api import bp as welcome_api_bp
    from modules.reports.api.reports_api import reports_api
    from modules.files.api.files_api import files_api
    from modules.main.api.main_api import bp as main_api
    from modules.items.api.items_api import bp as items_api_bp
    from modules.warehouses.api.warehouses_api import bp as warehouses_api_bp

    from modules.inventory.api.inventory_api import bp as inventory_api_bp
    from modules.inventory.api.intelligence_api import bp as intelligence_api_bp
    from modules.receiving.api.receiving_api import receiving_api
    from modules.reservations.api.reservations_api import reservations_api
    from modules.expiry_damage.api.expiry_damage_api import expiry_damage_api
    from modules.cycle_count.api.cycle_count_api import cycle_count_api

    from modules.customers.api.customers_api import bp as customers_api_bp
    from modules.customers.api.customers_api import full_bp as customers_full_api_bp
    from core.dynamic.dynamic_api import bp as dynamic_api_bp

    # ============================================================
    #   المحاسبة + الموارد البشرية
    # ============================================================
    from modules.accounting.api.accounting_api import bp as accounting_api_bp
    from modules.hr.api.hr_api import bp as hr_api_bp
    from modules.api_access.routes.public_api import bp as public_api_bp
    from modules.alerts.routes.alerts_routes import bp as alerts_api_bp
    from modules.quick_search.routes import bp as quick_search_api_bp
    from modules.demo_sandbox.routes import bp as demo_sandbox_bp


    api_blueprints = [
        user_permissions_api, userroles_api, rolepermissions_api, user_permission_overrides_api,
        suppliers_api_bp, sales_orders_api_bp, purchase_orders_api_bp,
        expenses_api_bp, logs_api_bp, notifications_api_bp, profile_api_bp,
        settings_api_bp, welcome_api_bp, reports_api,
        files_api, main_api, items_api_bp, warehouses_api_bp,
        inventory_api_bp, intelligence_api_bp, receiving_api,
        reservations_api, expiry_damage_api, cycle_count_api,
        customers_api_bp,
        customers_full_api_bp,
        sales_orders_full_bp,
        dynamic_api_bp,
        accounting_api_bp,
        hr_api_bp,
        public_api_bp,
        alerts_api_bp,
        quick_search_api_bp,
        demo_sandbox_bp,
    ]

    for bp in api_blueprints:
        app.register_blueprint(bp)

    # المرحلة 6 — مستندات الطباعة النظيفة (/print/…)
    from modules.print_documents.routes import bp as print_docs_bp
    app.register_blueprint(print_docs_bp)

    # المرحلة 6 — العرض التفاعلي: حارس جلسات العرض ومُعالِجات السياق (بعد تسجيل المسارات)
    from modules.demo_sandbox.routes import init_app as init_demo_sandbox
    init_demo_sandbox(app)

    # ============================================================
    #   HTML Blueprints
    # ============================================================

    from rbac.routes.session_routes import bp as session_bp
    from rbac.routes.password_reset_routes import bp as password_reset_bp
    from rbac.routes.roles_routes import bp as roles_bp
    from rbac.routes.permissions_routes import bp as permissions_bp
    from rbac.routes.userroles_routes import bp as userroles_bp
    from rbac.routes.rolepermissions_routes import bp as rolepermissions_bp
    from rbac.routes.account_routes import bp as account_bp

    from modules.items.routes import bp as items_bp
    from modules.customers.routes.customers_pages import bp as customers_pages_bp
    from modules.inventory.routes.inventory_pages import bp as inventory_bp
    from modules.warehouses.routes.warehouses_pages import bp as warehouses_bp
    from modules.purchase_orders.routes.purchase_orders_pages import bp as purchase_orders_pages_bp
    from modules.main.routes import bp as main_bp
    from modules.dashboard.routes.dashboard_routes import bp as dashboard_bp
    from modules.notifications.routes import bp as notifications_bp
    from modules.logs.routes import bp as logs_bp
    from modules.settings.routes import bp as settings_bp
    from modules.profile.routes.profile_routes import bp as profile_bp
    from modules.welcome.routes import bp as welcome_bp

    from modules.expenses.routes.expenses_routes import bp as expenses_bp
    from modules.sales_orders.routes.sales_orders_pages import bp as sales_orders_bp
    from modules.suppliers.routes.suppliers_pages import bp as suppliers_bp

    from modules.users.routes.users_routes import bp as users_bp

    from modules.behavior.routes import bp as behavior_bp
    # 🔧 تسجيل سلوك الـ API — كان مُعرّفاً بلا تسجيل: قسم سلوك المستخدمين
    # في لوحة التحكم يفشل صامتاً (404) منذ الأصل
    from modules.behavior.api.behavior_api import bp as behavior_api_bp
    from modules.inventory_hub.routes.hub_routes import bp as inventory_hub_bp
    from modules.receiving.routes.receiving_pages import receiving_pages
    from modules.reservations.routes.reservations_pages import bp as reservations_pages_bp
    from modules.expiry_damage.routes.expiry_damage_pages import expiry_damage_pages
    from modules.cycle_count.routes.cycle_count_pages import cycle_count_pages
    from modules.system_owner.routes.system_owner_routes import system_owner_bp
    from modules.system_owner.routes.invite_routes import invite_bp

    from modules.accounting.routes.accounting_routes import bp as accounting_bp
    from modules.accounting.routes.voucher_routes import voucher_bp
    from modules.pos.routes.pos_routes import pos_bp
    from modules.manufacturing.routes.manufacturing_routes import manufacturing_bp
    from modules.ecommerce.routes.ecommerce_routes import ecommerce_bp
    from modules.jobs.routes.jobs_routes import jobs_bp
    from modules.projects.routes.projects_routes import projects_bp
    from modules.shipments.routes.shipments_pages import bp as shipments_pages_bp
    from modules.shipments.api.shipments_api import shipment_api
    from modules.billing.routes.billing_routes import billing_bp
    from modules.tax_compliance.routes.compliance_routes import compliance_bp
    from modules.import_center.routes.import_routes import import_bp
    from modules.hr.routes.hr_routes import bp as hr_bp

    html_blueprints = [
        session_bp, password_reset_bp, roles_bp,
        permissions_bp, userroles_bp, rolepermissions_bp, account_bp,
        main_bp, dashboard_bp, users_bp, customers_pages_bp,
        suppliers_bp, inventory_bp, warehouses_bp,
        notifications_bp, logs_bp, settings_bp, profile_bp,
        welcome_bp, sales_orders_bp,
        expenses_bp, purchase_orders_pages_bp,
        items_bp, behavior_bp, inventory_hub_bp,
        receiving_pages, reservations_pages_bp,
        expiry_damage_pages, cycle_count_pages,
        system_owner_bp,
        invite_bp,
        accounting_bp,
        voucher_bp,
        pos_bp,
        manufacturing_bp,
        ecommerce_bp,
        jobs_bp,
        projects_bp,
        shipments_pages_bp,
        billing_bp,
        compliance_bp,
        import_bp,
        hr_bp,
    ]

    # 🔧 السلوك الـ API لوحة التحكم الرئيسية تقرأ منه (dashboard.js)
    html_blueprints.append(behavior_api_bp)

    for bp in html_blueprints:
        app.register_blueprint(bp)

    app.register_blueprint(shipment_api)

    # ============================================================
    #   Tenant Context Middleware — مصدر واحد لحقيقة سياق المستأجر
    #
    #   is_system_owner خاصية منطقية (rbac/models/users.py). قبل PR #3 كانت دالة
    #   عادية فكان getattr يعيد كائن الدالة (truthy) لكل مستخدم موثّق، فيُعامَل
    #   الجميع كمالك نظام: g.is_system_owner=True و current_tenant_id=None،
    #   فيتعطّل فلتر الـ ORM وحارس التعليق وفحص الجلسة.
    #
    #   سياق المستأجر يُشتق من الحساب الموثّق (current_user.tenant_id) لا من مفتاح
    #   الجلسة: الجلسة موقّعة لكنها مصدر ثانٍ قد يتعذر (انتحال، تغيير شركة)،
    #   والهوية الحقيقية هي الحساب. المستخدم الموثّق بلا شركة وليس مالك نظام
    #   يُعلَّم fail-closed (tenant_context_missing) فلا يرى أي بيانات مستأجرين.
    # ============================================================

    @app.before_request
    def load_tenant_context():
        # تُهيَّأ الأعلام في كل طلب صراحةً: أمن الفلتر لا يعتمد على نظافة السياق
        g.is_system_owner = False
        g.tenant_context_missing = False

        if current_user.is_authenticated and current_user.is_system_owner:
            g.is_system_owner = True
            # إذا كان مالك النظام ينتحل شركة حالياً نحتفظ بسياق المستأجر النشط
            imp_tid = session.get("current_tenant_id") if session.get("impersonate_original_user_id") else None
            g.current_tenant_id = int(imp_tid) if imp_tid is not None else None
            return

        if request.path.startswith("/system-owner"):
            g.current_tenant_id = None
            return

        if not current_user.is_authenticated:
            g.current_tenant_id = None
            return

        tenant_id = getattr(current_user, "tenant_id", None)
        if tenant_id is None:
            # مستخدم عادي بلا شركة: مغلق — لا سياق مستأجر ولا رؤية لبيانات أي مستأجر
            g.current_tenant_id = None
            g.tenant_context_missing = True
            return

        g.current_tenant_id = int(tenant_id)
        # مفتاح الجلسة يبقى مرآةً للحساب (تقرؤه وحدات كتراجع) — لا يصبح مصدراً ثانياً
        if session.get("current_tenant_id") != tenant_id or session.get("tenant_id") != tenant_id:
            session["current_tenant_id"] = tenant_id
            session["tenant_id"] = tenant_id
            session.modified = True

    # ============================================================
    #   Global Session Enforcement (المعدل)
    # ============================================================

    from rbac.middleware.auth_middleware import enforce_session_validity, is_auth_path

    @app.before_request
    def global_session_check():
        if getattr(g, '_session_checked', False) or is_auth_path(request.path):
            return
        
        result = enforce_session_validity()
        g._session_checked = True
        if result is not None:
            return result

    # ============================================================
    #   Impersonation Role Injection (Banner)
    # ============================================================

    from rbac.models.roles import Role
    from rbac.utils.permission_map import ROLE_ARABIC_MAP

    @app.context_processor
    def inject_impersonation_role():
        if not current_user.is_authenticated:
            return dict(impersonated_role_name=None, impersonated_tenant_name=None)

        role_name = None
        tenant_name = None

        # أثناء الانتحال: أظهر اسم الشركة التي دخلها مالك النظام
        if session.get("impersonate_original_user_id"):
            try:
                tid = session.get("current_tenant_id")
                if tid is not None:
                    t = db.session.get(Tenant, int(tid))
                    if t:
                        tenant_name = t.display_name or t.legal_name
            except Exception:
                db.session.rollback()

        impersonated_role_id = session.get("impersonated_role_id")

        if impersonated_role_id:
            try:
                role = db.session.get(Role, int(impersonated_role_id))
                if role:
                    role_name = ROLE_ARABIC_MAP.get(role.name, role.name)
            except Exception:
                db.session.rollback()

        return dict(
            impersonated_role_name=role_name,
            impersonated_tenant_name=tenant_name,
        )

    # ============================================================
    #   Inject ROLE_ARABIC_MAP globally
    # ============================================================

    @app.context_processor
    def inject_role_map():
        return dict(ROLE_ARABIC_MAP=ROLE_ARABIC_MAP)

    # ============================================================
    #   Bilingual i18n (Arabic RTL / English LTR) + تسميات القطاع
    # ============================================================
    from core.i18n import get_lang, get_dir, t as _i18n_t, SUPPORTED_LANGS, TRANSLATIONS
    from core.dna.context import get_sector_context

    @app.context_processor
    def inject_i18n():
        def t(key, default=""):
            """تسمية واجهة واحدة لكل قالب.

            العربية: تسمية القطاع إن وُجدت (nav.items → «الأطباق والوجبات» لمطعم)
            ثم النص الافتراضي. الإنجليزية: ترجمة i18n العامة إن وُجدت، وإلا
            تسمية القطاع. تسميات القطاع كانت تُخزَّن ولا تُعرض أبداً قبل هذا التغيير.
            """
            label = _i18n_t(key, default or key)
            if get_lang() != "ar" and key in TRANSLATIONS.get("en", {}):
                return label
            return get_sector_context().term(key) or label

        return dict(t=t, current_lang=get_lang(), current_dir=get_dir())

    @app.route("/lang/<lang_code>")
    def switch_language(lang_code):
        from flask import redirect
        code = (lang_code or "ar").lower()
        if code in SUPPORTED_LANGS:
            session["lang"] = code
            session.modified = True
        ref = request.referrer or "/"
        # Open-redirect guard: only redirect back to same host or relative path
        if ref.startswith("/") or ref.startswith(request.host_url):
            return redirect(ref)
        return redirect("/")

    # ============================================================
    #   Adaptive Tenant Helpers (active_modules & terminology) + SectorContext
    # ============================================================
    @app.context_processor
    def inject_tenant_helpers():
        tenant = None
        if current_user.is_authenticated and not getattr(g, "is_system_owner", False):
            tid = getattr(g, "current_tenant_id", None) or getattr(current_user, "tenant_id", None)
            if tid:
                try:
                    tenant = db.session.get(Tenant, int(tid))
                except Exception:
                    db.session.rollback()

        # بيانات القطاع متاحة في كل قالب باسم dna_ctx (SectorContext) — كاش واحد
        # لكل طلب داخل get_sector_context (flask.g) فلا تُكرَّر الاستعلامات.
        # tenant=None → المستأجر الحالي من الجلسة (يشمل الانتحال) أو السياق الافتراضي.
        dna_ctx = get_sector_context(tenant)

        def tenant_has_module(name):
            # مالك المنصة (is_system_owner) يرى كل الوحدات دائماً؛ صاحب الشركة يرى
            # الوحدات المفعّلة في خطته فقط (active_modules) — بلا قائمة فارغة أو إغراق.
            if current_user.is_authenticated and current_user.is_system_owner:
                return True
            return tenant.has_module(name) if tenant else True

        def tenant_term(key, default=""):
            # تسمية المستأجر الخاصة ثم تسمية قطاعه من sector_index.json
            return dna_ctx.term(key, default)

        return dict(
            current_tenant=tenant,
            tenant_has_module=tenant_has_module,
            tenant_term=tenant_term,
            dna_ctx=dna_ctx,
        )

    # ============================================================
    #   Tenant Suspension Guard (SaaS Lifecycle Control)
    # ============================================================
    @app.before_request
    def check_tenant_suspended():
        if not current_user.is_authenticated:
            return
        if getattr(g, "is_system_owner", False) or session.get("impersonate_original_user_id"):
            return
        if request.path.startswith(("/auth/", "/static/", "/webhook/", "/setup-account/", "/system-owner/", "/session/terminated")):
            return
        tid = getattr(g, "current_tenant_id", None)
        if not tid:
            return
        try:
            tenant = db.session.get(Tenant, int(tid))
            if tenant and not tenant.is_active():
                from flask import jsonify
                if request.is_json or request.path.startswith("/api/"):
                    return jsonify({"error": "تم إيقاف حساب هذه الشركة مؤقتاً."}), 403
                return (
                    "<html dir='rtl'><body style='background:#121316;color:#f3f3f4;font-family:sans-serif;"
                    "display:flex;align-items:center;justify-content:center;min-height:100vh;text-align:center;'>"
                    "<div><h2>⏸ تم إيقاف حساب هذه الشركة مؤقتاً</h2>"
                    "<p>يرجى التواصل مع إدارة المنصة لإعادة التفعيل.</p>"
                    "<a href='/auth/logout' style='color:#00e5ff;'>تسجيل الخروج</a></div></body></html>",
                    403,
                )
        except Exception:
            db.session.rollback()

    # ============================================================
    #   SSE Endpoint (معدل للإنتاج)
    # ============================================================

    # ============================================================
    #   صفحات الخطأ الموحّدة (عربية بهوية النظام) — 403 / 404 / 500
    # ============================================================
    def _wants_json():
        return request.path.startswith("/api/") or request.accept_mimetypes.best == "application/json"

    @app.errorhandler(404)
    def _uie_404(e):
        if _wants_json():
            return jsonify({"ok": False, "error": "not_found"}), 404
        return render_template("errors/404.html"), 404

    @app.errorhandler(403)
    def _uie_403(e):
        if _wants_json():
            return jsonify({"ok": False, "error": "forbidden"}), 403
        return render_template("errors/403.html"), 403

    @app.errorhandler(500)
    def _uie_500(e):
        from extensions import db as _db
        try:
            _db.session.rollback()
        except Exception:
            pass
        if _wants_json():
            return jsonify({"ok": False, "error": "server_error"}), 500
        return render_template("errors/500.html"), 500

    @app.route("/session/ping")
    def session_ping():
        """نقطة استقصاء خفيفة لاستبدال SSE الدائم: تعيد {ok:true} للجلسة السليمة.
        الوسيط الأمني (auth_middleware) يعيد التوجيه إلى /session/terminated تلقائياً
        عند الطرد أو انتهاء الجلسة، فيتلقى العميل HTML بدل JSON ويوجَّه للخروج."""
        resp = jsonify({"ok": True})
        resp.headers["Cache-Control"] = "no-store"
        return resp

    @app.route("/health/live")
    def health_live():
        """Liveness probe: confirms the Flask process is serving requests."""
        resp = jsonify({
            "ok": True,
            "status": "alive",
            "service": "dna-erp",
        })
        resp.headers["Cache-Control"] = "no-store"
        return resp

    @app.route("/health/ready")
    def health_ready():
        """Readiness probe: verifies database connectivity and application readiness."""
        try:
            from sqlalchemy import text
            db.session.execute(text("SELECT 1"))
            db.session.rollback()
            resp = jsonify({
                "ok": True,
                "status": "ready",
                "service": "dna-erp",
                "database": "connected",
            })
            resp.headers["Cache-Control"] = "no-store"
            return resp
        except Exception:
            db.session.rollback()
            resp = jsonify({
                "ok": False,
                "status": "not_ready",
                "service": "dna-erp",
                "database": "unavailable",
            })
            resp.headers["Cache-Control"] = "no-store"
            return resp, 503

    @app.route("/sse/session")
    def sse_session():
        from extensions import db
        db.session.remove()

        if not current_user.is_authenticated:
            return "Unauthorized", 401

        user_id = request.args.get("uid")
        if not user_id:
            return "Missing uid", 400
        if str(current_user.id) != str(user_id) and not getattr(current_user, "is_system_owner", False):
            return "Forbidden", 403

        # ⛔ بيئة بلا SSE (معطّلة يدوياً أو تلقائياً على PythonAnywhere):
        # أرسل رسالة OFF واحدة ثم أغلق — المتصفح يقرأها ويوقف إعادة الاتصال نهائياً
        if not app.config.get("SSE_ENABLED", SSE_ENABLED):
            def off_stream():
                yield "data: OFF\n\n"
            return Response(stream_with_context(off_stream()), mimetype="text/event-stream")

        user_id = str(user_id)

        def stream():
            queue = []
            sse_connections[user_id] = queue

            try:
                last_index = 0
                while True:
                    if len(queue) > last_index:
                        msg = queue[last_index]
                        last_index += 1
                        yield f"data: {msg}\n\n"
                    # زيادة وقت التريث لتقليل استهلاك المعالج في بيئة الإنتاج
                    time.sleep(1.0)
            except GeneratorExit:
                pass
            finally:
                if user_id in sse_connections:
                    del sse_connections[user_id]

        return Response(stream_with_context(stream()), mimetype="text/event-stream")

    # ============================================================
    #   Client Hints
    # ============================================================

    @app.after_request
    def add_client_hints_headers(response):
        response.headers["Accept-CH"] = (
            "Sec-CH-UA, "
            "Sec-CH-UA-Platform, "
            "Sec-CH-UA-Platform-Version, "
            "Sec-CH-UA-Mobile, "
            "Sec-CH-UA-Model"
        )
        response.headers["Critical-CH"] = "Sec-CH-UA-Model"
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response

    # ============================================================
    #   TEMP DIAGNOSTIC (PR #9) — session persistence behind PythonAnywhere
    #   يُحذف بعد التشخيص. يكتب سطرًا بلا أسرار (أسماء المفاتيح فقط) إلى سجل النشر.
    # ============================================================
    @app.after_request
    def _diag_session(request_response=None, *args, **kwargs):
        response = request_response
        try:
            if request.path in ("/welcome", "/welcome/", "/auth/demo", "/auth/login"):
                from flask_login import current_user as _cu

                raw = request.headers.get("Cookie", "") or ""
                names = [c.split("=")[0].strip() for c in raw.split(";") if c.strip()]
                session_cookie = request.cookies.get("session") or ""
                sess_view = {"user_id": session.get("_user_id"), "session_id": session.get("session_id"), "sandbox": "demo_sandbox" in session}
                line = (
                    f"[DIAG pid={os.getpid()}] {request.method} {request.path} -> {response.status_code} "
                    f"loc={response.headers.get('Location')} user={getattr(_cu, 'id', None)} auth={_cu.is_authenticated} "
                    f"tenant={g.get('current_tenant_id', 'NA')} ra={request.remote_addr} xff={(request.headers.get('X-Forwarded-For') or '')[:40]} "
                    f"cookies={names} sess_cookie_len={len(session_cookie)} sess={sess_view} "
                    f"flask_sess_keys={sorted(session.keys())} fresh={session.get('_fresh')} "
                    f"set_cookie={[v.split('=')[0] for k, v in response.headers if k.lower() == 'set-cookie']}"
                )
                with open(_DIAG_LOG_PATH, "a", encoding="utf-8") as fh:
                    fh.write(line + "\n")
        except Exception:  # noqa: BLE001
            pass
        return response

    @app.teardown_appcontext
    def shutdown_session(exception=None):
        db.session.remove()

    return app


app = create_app()


def _repair_company_owner_flags() -> int:
    """Keep the platform-owner flag exclusive to accounts without a tenant."""
    from sqlalchemy import update
    from rbac.models.users import User

    result = db.session.execute(
        update(User)
        .where(User.is_owner.is_(True), User.tenant_id.is_not(None))
        .values(is_owner=False)
    )
    db.session.commit()
    return result.rowcount or 0


def audit_tenant_integrity() -> dict:
    """تدقيق قراءة-only لاتساق عزل المستأجرين (idempotent، لا يعدّل بياناً).

    بعد تفعيل فلتر الـ ORM فعلياً (PR #3) يصبح لكل مستخدم عادي إما شركة
    صالحة يرى بياناتها حصراً، أو لا شيء (fail-closed). تُحصى الحالتان اللتان
    تستحقان انتباه المشغّل وتُطبعان في سجل التشغيل عند الإقلاع فقط:
      - users_without_tenant:      مستخدمون عاديون بلا شركة (محجوبون من كل
                                   بيانات المستأجرين حتى تُسنَد لهم شركة).
      - users_with_missing_tenant: مستخدمون مرتبطون بمعرّف شركة غير موجود.
    لا تُطبع أي بيانات شخصية — الأعداد فقط.
    """
    from sqlalchemy import func, select
    from rbac.models.users import User
    from modules.tenants.models.tenant_model import Tenant

    regular = func.coalesce(User.is_owner, False).is_(False)
    without_tenant = db.session.scalar(
        select(func.count()).select_from(User).where(regular, User.tenant_id.is_(None))
    )
    dangling = db.session.scalar(
        select(func.count())
        .select_from(User)
        .outerjoin(Tenant, User.tenant_id == Tenant.id)
        .where(User.tenant_id.is_not(None), Tenant.id.is_(None))
    )
    return {"users_without_tenant": int(without_tenant or 0), "users_with_missing_tenant": int(dangling or 0)}


# ============================================================
#   تهيئة قاعدة البيانات عند الإقلاع (مطابقة لسلوك wsgi.py)
#   python app.py و flask run هما مدخلا التطوير الموثقان في README —
#   من دونهما تُنشأ قاعدة فارغة بلا جداول ويتكسر أي إدخال (500).
#   إنشاء بيانات العرض منفصل ومغلق افتراضياً عبر DEMO_BOOTSTRAP=1.
# ============================================================
with app.app_context():
    try:
        db.create_all()
    except Exception as e:
        print(f"⚠ تعذر إنشاء الجداول: {e}")

    # ============================================================
    # 🧱 ترقية نطاق المستأجر للجداول المتبقية (idempotent، SQLite/PostgreSQL)
    # مباشرة بعد create_all وقبل أي استعلام ORM عليها: receiving_headers و
    # receiving_lines وnotifications وtransactions تُضاف لها خانة tenant_id
    # وفهرسها وتُملأ صفوفها القائمة من سجلها الأبوي، فتخضع لفلتر العزل العام.
    # لا تُحذف بيانات؛ ما لا يمكن اشتقاقه يُبلَّغ عنه بالعدد فقط.
    # ============================================================
    try:
        from modules.tenants.tenant_isolation_upgrade import upgrade_tenant_isolation_schema

        scope = upgrade_tenant_isolation_schema()
        if scope["columns_added"]:
            print(f"🧱 عزل المستأجرين: أُضيف عمود tenant_id إلى: {', '.join(scope['columns_added'])}")
        if scope["backfilled"]:
            repaired = ", ".join(f"{t}={n}" for t, n in scope["backfilled"].items())
            print(f"🧱 عزل المستأجرين: نُسبت صفوف قائمة إلى شركاتها: {repaired}")
        if scope["unresolved"]:
            left = ", ".join(f"{t}={n}" for t, n in scope["unresolved"].items())
            print(f"⚠ عزل المستأجرين: صفوف بلا شركة بعد الترميم (مراجعة يدوية): {left}")
    except Exception as e:
        db.session.rollback()
        print(f"⚠ تخطي ترقية نطاق المستأجر: {e}")

    # ============================================================
    # 🧮 ترقية أعمدة التكلفة والعمر الافتراضي (المرحلة 4، idempotent، SQLite/PostgreSQL)
    # مباشرة بعد create_all وقبل أي استعلام ORM على inventory أو stock_movements:
    # items.shelf_life_days وexpiry_date، وinventory.avg_unit_cost،
    # وstock_movements.unit_cost وtotal_cost. لا تُحذف بيانات ولا تُخترع تكلفة
    # لماضٍ بلا مستندات (NULL الرقمية تُثبَّت 0). الترحيل المكافئ: Alembic g1b7d3e8f2a4.
    # ============================================================
    try:
        from modules.inventory.schema_upgrade import upgrade_inventory_costing_schema

        costing = upgrade_inventory_costing_schema()
        if costing["columns_added"]:
            print(f"🧮 التكلفة: أُضيفت الأعمدة: {', '.join(costing['columns_added'])}")
        if costing["backfilled"]:
            zeroed = ", ".join(f"{c}={n}" for c, n in costing["backfilled"].items())
            print(f"🧮 التكلفة: قيم فارغة ثُبّتت على صفر: {zeroed}")
    except Exception as e:
        db.session.rollback()
        print(f"⚠ تخطي ترقية أعمدة التكلفة: {e}")
    try:
        from modules.inventory.schema_upgrade import ensure_hot_indexes

        hot = ensure_hot_indexes()
        if hot["created"]:
            print(f"⚡ الأداء: أُنشئت الفهارس: {', '.join(hot['created'])}")
    except Exception as e:
        db.session.rollback()
        print(f"⚠ تخطي إنشاء فهارس الأداء: {e}")
    try:
        from rbac.utils.permission_map import sync_permissions_to_db
        sync_permissions_to_db()
    except Exception as e:
        print(f"⚠ تخطي مزامنة الصلاحيات: {e}")
    try:
        from scripts.bootstrap_demo import bootstrap_if_empty, demo_bootstrap_enabled
        if demo_bootstrap_enabled():
            bootstrap_if_empty()
    except Exception as e:
        print(f"⚠ تخطي التهيئة التجريبية: {e}")

    # ============================================================
    # 🔧 ترميم بيانات الملكية (idempotent):
    # الشركات المُنشأة قديماً أعطت مالكيها علم is_owner (مالك منصة!)
    # ونتج عنه: مالكو الشركات يرون منطقة /system-owner ويتحكمون بشركات
    # بعضهم. الترميم: is_owner حصري لمن لا ينتمي لأي شركة (مالك المنصة).
    # ============================================================
    try:
        repaired_owners = _repair_company_owner_flags()
        if repaired_owners:
            print(f"🔧 ترميم الملكية: أُزيل علم مالك المنصة عن {repaired_owners} من مالكي الشركات")
    except Exception as e:
        db.session.rollback()
        print(f"⚠ تخطي ترميم بيانات الملكية: {e}")

    # ============================================================
    # 🔍 تدقيق اتساق العزل (قراءة فقط، idempotent): يُظهر للمشغّل في سجل
    # الإقلاع أي مستخدم عادي بلا شركة أو مرتبط بشركة غير موجودة. هؤلاء لا
    # يرون أي بيانات مستأجرين (fail-closed)؛ إصلاحهم قرار مشغّل لا يُخمَّن.
    # ============================================================
    try:
        audit = audit_tenant_integrity()
        if audit["users_without_tenant"] or audit["users_with_missing_tenant"]:
            print(
                "⚠ تدقيق العزل: "
                f"{audit['users_without_tenant']} مستخدمًا عاديًا بلا شركة، "
                f"{audit['users_with_missing_tenant']} مستخدمًا مرتبطًا بشركة غير موجودة"
            )
    except Exception as e:
        db.session.rollback()
        print(f"⚠ تخطي تدقيق العزل: {e}")

    # ============================================================
    # 🔧 ترقية تلقائية آمنة (idempotent) لأعمدة SaaS في جدول tenants
    # تمنع خطأ 500 عند النشر التلقائي قبل تشغيل migrate_saas_fields.py يدوياً
    # ============================================================
    def _ensure_columns(table: str, cols: list) -> None:
        """يضيف الأعمدة الناقصة لجدول قائم دون فقدان بيانات (SQLite وPostgreSQL)."""
        from sqlalchemy import inspect, text

        eng = db.get_engine()
        insp = inspect(eng)
        if table not in insp.get_table_names():
            return
        existing = {c["name"] for c in insp.get_columns(table)}
        with eng.begin() as conn:
            for col_name, col_ddl in cols:
                if col_name not in existing:
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {col_name} {col_ddl}"))
                    print(f"✅ تمت إضافة العمود تلقائياً: {table}.{col_name}")

    try:
        json_type = "JSONB" if db.get_engine().dialect.name == "postgresql" else "TEXT"
        _ensure_columns("tenants", [
            # أعمدة حقيقة الـ DNA (نموذج Tenant منذ البداية؛ تُضمن هنا لقواعد قديمة جداً)
            ("sector", "VARCHAR(120)"),
            ("sub_sector", "VARCHAR(120)"),
            ("dna_json", json_type),
            ("plan", "VARCHAR(40) DEFAULT 'starter'"),
            ("status", "VARCHAR(30) DEFAULT 'active'"),
            ("complexity_tier", "VARCHAR(30) DEFAULT 'smb'"),
            ("max_users", "INTEGER DEFAULT 10"),
            ("active_modules", json_type),
            ("terminology", json_type),
        ])
        # أعمدة سلسلة السلامة المالية على فواتير نقطة البيع
        _ensure_columns("pos_sales", [
            ("invoice_uuid", "VARCHAR(36)"),
            ("prev_hash", "VARCHAR(64)"),
            ("doc_hash", "VARCHAR(64)"),
        ])
        _ensure_columns("users", [
            ("totp_secret", "VARCHAR(32)"),
            ("totp_enabled", "BOOLEAN DEFAULT FALSE"),
        ])
        # حقول قطاع الصنف الديناميكية (المرحلة 3 — core/dna/sector_fields.py)
        _ensure_columns("items", [
            ("dynamic_fields", json_type),
        ])
    except Exception as e:
        print(f"⚠ تخطي الترقية التلقائية للأعمدة: {e}")

    # ============================================================
    # 🧬 ترميم حقيقة الـ DNA (idempotent):
    # الشركات المؤسَّسة قبل هذا الترميم خزّنت قطاعها في settings_json فقط، وبقيت
    # أعمدة sector/sub_sector وdna_json فارغة، فأعادت الواجهات DNA فارغاً.
    # يُملأ كل ناقص مرة واحدة؛ الشركة المكتملة تُتخطى ولا يُعاد توليد سجلها.
    # يجب أن يأتي بعد ضمان الأعمدة أعلاه.
    # ============================================================
    try:
        from core.dna.context import backfill_dna_columns
        repaired_dna = backfill_dna_columns()
        if repaired_dna:
            print(f"🧬 ترميم الـ DNA: مُلئت أعمدة القطاع لـ {repaired_dna} شركة قائمة")
    except Exception as e:
        db.session.rollback()
        print(f"⚠ تخطي ترميم أعمدة الـ DNA: {e}")

    # ============================================================
    # 🔒 تنظيف بيانات الاعتماد من settings_json["dna"] (idempotent):
    # معالج التأسيس القديم كان يخزّن كلمة مرور المالك نصاً خاماً داخل حالة
    # الـ DNA. يُحذف المفتاح من الشركات القائمة مرة واحدة؛ لا تُطبع أي قيمة.
    # ============================================================
    try:
        from core.dna.context import scrub_dna_state_credentials
        scrubbed = scrub_dna_state_credentials()
        if scrubbed:
            print(f"🔒 تنظيف بيانات الاعتماد: نُظّفت حالة الـ DNA لـ {scrubbed} شركة قائمة")
    except Exception as e:
        db.session.rollback()
        print(f"⚠ تخطي تنظيف بيانات الاعتماد: {e}")

    # ============================================================
    # 🔧 إسناد صلاحيات الامتثال للأدوار القائمة (idempotent)
    # صلاحيات compliance.* جديدة — من يملك ترحيل القيود يدير الامتثال، ومن يعرض
    # المحاسبة يعرض التقارير الضريبية، حتى لا تُقفل الصفحة عن مالكي الشركات الحاليين.
    # ============================================================
    try:
        from rbac.utils.permission_map import backfill_inherited_permissions
        granted = backfill_inherited_permissions()
        if granted:
            print(f"🔧 صلاحيات الامتثال: أُسندت لـ {granted} دوراً قائماً")
    except Exception as e:
        db.session.rollback()
        print(f"⚠ تخطي إسناد صلاحيات الامتثال: {e}")

if __name__ == "__main__":
    # تم تغيير debug إلى False للإنتاج
    app.run(debug=False, host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))