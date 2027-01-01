from datetime import datetime, timedelta
from flask import Blueprint, abort, render_template, g, session, request, redirect, url_for, flash
from flask_login import current_user, login_required
from rbac.middleware.access_control import permission_required

# إعدادات النظام العامة
from modules.settings.services.services import (
    get_setting,
    set_setting,
    get_settings,
    set_settings,
)

from modules.tenants.models.tenant_model import Tenant
from extensions import db

bp = Blueprint(
    "settings",
    __name__,
    url_prefix="/settings",
    template_folder="../templates/settings",
    static_folder="../static/settings"
)


# ------------------------------------------------------------
# 🛡️ تحديث الحقول المسموحة والحرة فقط (محصن معماريًا ضد التلاعب)
# ------------------------------------------------------------
def update_company_profile_secure(tenant, form):
    # حقول حرة وآمنة تماماً للتعديل ولا تكسر أي علاقات أو جداول حسابية ومخزنية
    tenant.legal_name = form.get("legal_name")
    tenant.display_name = form.get("display_name")
    tenant.tax_id = form.get("tax_id")
    tenant.business_description = form.get("business_description")

    # ⛔ [ملاحظة أمنية]: تم استئصال وإلغاء استقبال حقول (العملة، الدولة، نوع الكيان، نموذج العمل، وحالات المخازن)
    # من هذه الدالة لضمان عدم تمرير قيم خبيثة أو عشوائية تضرب ثبات الجداول بعد التأسيس.
    db.session.commit()


@bp.route("/api-keys", methods=["GET", "POST"])
@login_required
@permission_required("settings.edit")
def api_keys():
    from modules.api_access.models.api_key_model import (
        API_KEY_SCOPES,
        ApiKey,
        issue_api_key,
    )

    tenant_id = getattr(g, "current_tenant_id", None) or getattr(current_user, "tenant_id", None)
    if tenant_id is None:
        abort(403)
    tenant_id = int(tenant_id)

    new_token = None
    form_error = None
    if request.method == "POST":
        name = (request.form.get("name") or "").strip()
        selected_scopes = list(dict.fromkeys(
            scope for scope in request.form.getlist("scopes")
            if scope in API_KEY_SCOPES
        ))
        expiry_choice = request.form.get("expires_in_days", "90")
        expiry_days = {"30": 30, "90": 90, "365": 365, "never": None}.get(expiry_choice)

        if not 2 <= len(name) <= 80:
            form_error = "اسم المفتاح يجب أن يكون بين حرفين و80 حرفاً."
        elif not selected_scopes:
            form_error = "اختر صلاحية واحدة على الأقل."
        elif expiry_choice not in {"30", "90", "365", "never"}:
            form_error = "مدة الصلاحية غير صالحة."
        else:
            expires_at = (
                datetime.utcnow() + timedelta(days=expiry_days)
                if expiry_days is not None
                else None
            )
            api_key, new_token = issue_api_key(
                tenant_id=tenant_id,
                name=name,
                scopes=selected_scopes,
                created_by=current_user.id,
                expires_at=expires_at,
            )
            db.session.add(api_key)
            db.session.commit()

    keys = (
        ApiKey.query.filter_by(tenant_id=tenant_id)
        .order_by(ApiKey.created_at.desc(), ApiKey.id.desc())
        .all()
    )
    return render_template(
        "settings/api_keys.html",
        keys=keys,
        scopes=API_KEY_SCOPES,
        new_token=new_token,
        form_error=form_error,
    ), 400 if form_error else 200


@bp.route("/security/totp", methods=["GET", "POST"])
@login_required
def totp_settings():
    from rbac.security.totp import generate_totp_secret, totp_provisioning_uri, verify_totp

    user = current_user
    form_error = None
    secret = session.get("totp_setup_secret")
    if request.method == "POST" and request.form.get("action") == "start":
        secret = generate_totp_secret()
        session["totp_setup_secret"] = secret
        session.modified = True
    elif request.method == "POST" and request.form.get("action") == "enable":
        code = (request.form.get("code") or "").strip()
        if secret and verify_totp(secret, code):
            user.totp_secret = secret
            user.totp_enabled = True
            db.session.commit()
            session.pop("totp_setup_secret", None)
            flash("تم تفعيل المصادقة الثنائية.", "success")
            return redirect(url_for("settings.totp_settings"))
        form_error = "رمز المصادقة غير صحيح."
    elif request.method == "POST" and request.form.get("action") == "disable":
        user.totp_secret = None
        user.totp_enabled = False
        db.session.commit()
        session.pop("totp_setup_secret", None)
        flash("تم تعطيل المصادقة الثنائية.", "success")
        return redirect(url_for("settings.totp_settings"))

    account_name = user.email or user.username or f"user-{user.id}"
    provisioning_uri = (
        totp_provisioning_uri(secret, account_name)
        if secret
        else None
    )
    return render_template(
        "settings/totp.html",
        totp_enabled=user.totp_enabled,
        secret=secret,
        provisioning_uri=provisioning_uri,
        form_error=form_error,
    )


@bp.post("/api-keys/<int:key_id>/revoke")
@login_required
@permission_required("settings.edit")
def revoke_api_key(key_id):
    from modules.api_access.models.api_key_model import ApiKey

    tenant_id = getattr(g, "current_tenant_id", None) or getattr(current_user, "tenant_id", None)
    if tenant_id is None:
        abort(403)

    api_key = ApiKey.query.filter_by(id=key_id, tenant_id=int(tenant_id)).first_or_404()
    if api_key.revoked_at is None:
        api_key.revoked_at = datetime.utcnow()
        db.session.commit()
        flash("تم إلغاء مفتاح API.", "success")
    return redirect(url_for("settings.api_keys"))


@bp.route("/webhooks", methods=["GET", "POST"])
@login_required
@permission_required("settings.edit")
def webhooks():
    from modules.api_access.models.webhook_model import (
        WebhookDelivery,
        WebhookEndpoint,
    )
    from modules.api_access.services.webhooks_service import (
        SUPPORTED_EVENTS,
        create_webhook_secret,
        validate_webhook_url,
    )

    tenant_id = getattr(g, "current_tenant_id", None) or getattr(
        current_user, "tenant_id", None
    )
    if tenant_id is None:
        abort(403)
    tenant_id = int(tenant_id)

    new_secret = None
    form_error = None
    if request.method == "POST":
        name = (request.form.get("name") or "").strip()
        url = (request.form.get("url") or "").strip()
        selected_events = list(dict.fromkeys(
            event for event in request.form.getlist("events")
            if event in SUPPORTED_EVENTS
        ))
        try:
            url = validate_webhook_url(url)
        except ValueError as exc:
            form_error = "رابط الوجهة غير صالح أو يستهدف شبكة خاصة." if str(exc) == "private_url" else "رابط الوجهة غير صالح."
        if not 2 <= len(name) <= 80:
            form_error = "اسم الوجهة يجب أن يكون بين حرفين و80 حرفاً."
        elif not selected_events:
            form_error = "اختر حدثاً واحداً على الأقل."
        elif form_error is None:
            secret, secret_prefix = create_webhook_secret()
            endpoint = WebhookEndpoint(
                tenant_id=tenant_id,
                name=name,
                url=url,
                secret=secret,
                secret_prefix=secret_prefix,
                events=selected_events,
                is_active=True,
            )
            db.session.add(endpoint)
            db.session.commit()
            new_secret = secret
            flash("تم إنشاء وجهة Webhook بنجاح.", "success")

    endpoints = (
        WebhookEndpoint.query.filter_by(tenant_id=tenant_id)
        .order_by(WebhookEndpoint.created_at.desc(), WebhookEndpoint.id.desc())
        .all()
    )
    deliveries = (
        WebhookDelivery.query.filter_by(tenant_id=tenant_id)
        .order_by(WebhookDelivery.created_at.desc(), WebhookDelivery.id.desc())
        .limit(50)
        .all()
    )
    return render_template(
        "settings/webhooks.html",
        endpoints=endpoints,
        deliveries=deliveries,
        supported_events=sorted(SUPPORTED_EVENTS),
        new_secret=new_secret,
        form_error=form_error,
    ), 400 if form_error else 200


@bp.post("/webhooks/<int:endpoint_id>/disable")
@login_required
@permission_required("settings.edit")
def disable_webhook(endpoint_id):
    from modules.api_access.models.webhook_model import WebhookEndpoint

    tenant_id = getattr(g, "current_tenant_id", None) or getattr(
        current_user, "tenant_id", None
    )
    endpoint = WebhookEndpoint.query.filter_by(
        id=endpoint_id,
        tenant_id=int(tenant_id),
    ).first_or_404()
    endpoint.is_active = False
    db.session.commit()
    flash("تم تعطيل وجهة Webhook.", "success")
    return redirect(url_for("settings.webhooks"))


@bp.post("/webhooks/deliveries/<int:delivery_id>/retry")
@login_required
@permission_required("settings.edit")
def retry_webhook_delivery(delivery_id):
    from modules.api_access.models.webhook_model import WebhookDelivery
    from modules.api_access.services.webhooks_service import deliver_webhook

    tenant_id = getattr(g, "current_tenant_id", None) or getattr(
        current_user, "tenant_id", None
    )
    delivery = WebhookDelivery.query.filter_by(
        id=delivery_id,
        tenant_id=int(tenant_id),
    ).first_or_404()
    deliver_webhook(delivery)
    flash("تمت محاولة تسليم Webhook.", "success")
    return redirect(url_for("settings.webhooks"))


# ------------------------------------------------------------
# صفحة الإعدادات العامة
# ------------------------------------------------------------
@bp.route("/general", methods=["GET", "POST"])
@login_required
@permission_required("settings.edit")
def general():
    tenant = Tenant.get_current()
    if request.method == "POST":
        pass

    settings = get_settings({
        "system_name": "ERP System",
        "language": "ar",
        "timezone": "Asia/Damascus",
    })
    return render_template("settings/general.html", settings=settings, tenant=tenant)


# ------------------------------------------------------------
# 🧬 صفحة إعدادات الشركة — ميثاق الـ DNA الفعلي الحقيقي
# ------------------------------------------------------------
@bp.route("/company", methods=["GET", "POST"])
@login_required
@permission_required("settings.edit")
def company():
    tenant = Tenant.get_current()

    if not tenant:
        flash("لا يمكن تحديد الشركة الحالية", "error")
        return redirect("/")

    if request.method == "POST":
        # 1) تحديث الحقول الحرة والآمنة فقط (بدون تصفير وبدون استدعاء الـ LLM التدميري)
        update_company_profile_secure(tenant, request.form)

        flash("تم تحديث بيانات المنشأة بنجاح وأمان", "success")
        return redirect(url_for("settings.company"))

    # 🟢 GET — قراءة حالة الـ DNA الحقيقية من قاعدة البيانات
    dna = tenant.dna_json or {}

    # فحص اتساق: الأعمدة والسجل المطبّع (dna_json) يقولان القطاع نفسه.
    # كان يقارن مع billing_model — عمود لا يُكتب — فكانت النتيجة دائماً «سليم» بلا معنى.
    def _norm(value):
        return str(value or "").strip().lower()

    is_architecture_healthy = (not dna) or (
        _norm(tenant.sector) == _norm(dna.get("sector"))
        and _norm(tenant.sub_sector) == _norm(dna.get("sub_sector"))
    )

    effects = {
        "is_healthy": is_architecture_healthy,
        "notes": ["ميثاق الـ DNA مستقر ومقفل للقرأة فقط حمايةً للبنية التحتية للمنشأة."]
    }

    return render_template("settings/company.html", tenant=tenant, dna=dna, effects=effects)


# ------------------------------------------------------------
# صفحة الأمان
# ------------------------------------------------------------
@bp.route("/security", methods=["GET", "POST"])
@login_required
@permission_required("settings.edit")
def security():
    tenant = Tenant.get_current()
    if request.method == "POST":
        pass

    settings = get_settings({
        "password_min_length": "8",
        "session_timeout": "30",
        "max_login_attempts": "5",
    })
    return render_template("settings/security.html", settings=settings, tenant=tenant)


# ------------------------------------------------------------
# صفحة الإشعارات
# ------------------------------------------------------------
@bp.route("/notifications", methods=["GET", "POST"])
@login_required
@permission_required("settings.edit")
def notifications():
    if request.method == "POST":
        data = {
            "notify_email": request.form.get("notify_email"),
            "notify_enabled": request.form.get("notify_enabled"),
            "notify_sound": request.form.get("notify_sound"),
        }
        set_settings(data)
        flash("تم تحديث إعدادات الإشعارات", "success")
        return redirect(url_for("settings.notifications"))

    settings = get_settings({
        "notify_email": "",
        "notify_enabled": "off",
        "notify_sound": "default",
    })
    return render_template("settings/notifications.html", settings=settings)


@bp.route("/")
@login_required
@permission_required("settings.view")
def index():
    setup_checks = []
    try:
        from flask_login import current_user
        tid = getattr(g, "current_tenant_id", None) or session.get("current_tenant_id") or getattr(current_user, "tenant_id", None)
        if tid is not None:
            tid = int(tid)
            checks_def = [
                ("المستودعات", "/warehouses/", "modules.warehouses.models.warehouses_model", "Warehouse"),
                ("الأصناف والمنتجات", "/items/", "modules.items.models.items_model", "Item"),
                ("العملاء", "/customers/", "modules.customers.models.customers_model", "Customer"),
                ("الموردون", "/suppliers/", "modules.suppliers.models.suppliers_model", "Supplier"),
                ("الموظفون", "/hr/employees", "modules.hr.models.hr_model", "Employee"),
            ]
            for label, href, mod_name, cls_name in checks_def:
                cnt = 0
                try:
                    mod = __import__(mod_name, fromlist=[cls_name])
                    cls = getattr(mod, cls_name)
                    cnt = cls.query.filter_by(tenant_id=tid).count()
                except Exception:
                    cnt = 0
                setup_checks.append({"label": label, "href": href, "count": cnt, "done": cnt > 0})
    except Exception:
        pass


    # يجب أن يكون return خارج try/except — كان داخل except فيعید None (خطأ 500) عند سلامة التنفيذ
    return render_template("settings/index.html", setup_checks=setup_checks)






# ------------------------------------------------------------
# 💾 نسخ احتياطي وتصدير بيانات الشركة (JSON — معزول لكل مستأجر)
# ------------------------------------------------------------
@bp.route("/api/export-company-data", methods=["GET"])
@login_required
@permission_required("settings.view")
def export_company_data():
    import json
    from datetime import datetime
    from flask import Response
    from flask_login import current_user

    tid = getattr(g, "current_tenant_id", None) or session.get("current_tenant_id") or getattr(current_user, "tenant_id", None)
    tenant = db.session.get(Tenant, int(tid)) if tid is not None else Tenant.get_current()
    if not tenant:
        return {"ok": False, "error": "tenant_not_set"}, 400

    def _safe_serialize(obj):
        if hasattr(obj, "to_dict"):
            return obj.to_dict()
        d = {}
        for col in obj.__table__.columns:
            val = getattr(obj, col.name, None)
            d[col.name] = val.isoformat() if hasattr(val, "isoformat") else val
        return d

    def _collect(import_path, model_name):
        try:
            mod = __import__(import_path, fromlist=[model_name])
            model = getattr(mod, model_name)
            q = model.query
            if hasattr(model, "tenant_id"):
                q = q.filter_by(tenant_id=tenant.id)
            return [_safe_serialize(row) for row in q.all()]
        except Exception:
            return []

    payload = {
        "exported_at": datetime.utcnow().isoformat() + "Z",
        "tenant": {
            "id": tenant.id,
            "legal_name": getattr(tenant, "legal_name", None),
            "display_name": getattr(tenant, "display_name", None),
            "sector": getattr(tenant, "sector", None),
            "sub_sector": getattr(tenant, "sub_sector", None),
            "settings": tenant.get_settings() or {},
        },
        "customers": _collect("modules.customers.models.customers_model", "Customer"),
        "suppliers": _collect("modules.suppliers.models.suppliers_model", "Supplier"),
        "items": _collect("modules.items.models.items_model", "Item"),
        "sales_orders": _collect("modules.sales_orders.models.sales_orders_model", "SalesOrder"),
        "purchase_orders": _collect("modules.purchase_orders.models.purchase_order_model", "PurchaseOrder"),
    }

    body = json.dumps(payload, ensure_ascii=False, indent=2, default=str)
    fname = f"dna-erp-backup-tenant-{tenant.id}-{datetime.utcnow().strftime('%Y%m%d')}.json"
    return Response(
        body,
        mimetype="application/json; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


# ------------------------------------------------------------
# 📋 سجل التدقيق الموحد (Audit Log — معزول لكل مستأجر)
# ------------------------------------------------------------
@bp.route("/audit-log", methods=["GET"])
@login_required
@permission_required("settings.view")
def audit_log():
    from flask_login import current_user
    tid = getattr(g, "current_tenant_id", None) or session.get("current_tenant_id") or getattr(current_user, "tenant_id", None)
    q_str = (request.args.get("q") or "").strip()
    event_type = (request.args.get("event_type") or "").strip()
    logs = []
    try:
        from modules.logs.models.logs_model import Log
        qry = Log.query
        if tid is not None:
            qry = qry.filter_by(tenant_id=int(tid))
        if event_type:
            qry = qry.filter_by(event_type=event_type)
        if q_str:
            like = f"%{q_str}%"
            qry = qry.filter(db.or_(Log.action.ilike(like), Log.message.ilike(like)))
        logs = qry.order_by(Log.created_at.desc()).limit(100).all()
    except Exception:
        logs = []
    return render_template("settings/audit_log.html", logs=logs, q=q_str, event_type=event_type)


# ------------------------------------------------------------
# ⚙️ واجهة تخصيص الحقول الموحدة لجميع الأقسام
# ------------------------------------------------------------
_CUSTOM_FIELD_MODULES = {"items", "customers", "suppliers", "sales_orders"}


def _active_tenant_for_settings():
    from flask_login import current_user
    tid = getattr(g, "current_tenant_id", None) or session.get("current_tenant_id") or getattr(current_user, "tenant_id", None)
    if tid is not None:
        t = db.session.get(Tenant, int(tid))
        if t:
            return t
    return Tenant.get_current()


@bp.route("/api/custom-fields/<string:module_name>", methods=["GET", "POST"])
@login_required
@permission_required("settings.view")
def api_module_custom_fields(module_name):
    import hashlib, re
    from flask import jsonify
    mod = (module_name or "").strip().lower()
    if mod not in _CUSTOM_FIELD_MODULES:
        return jsonify({"ok": False, "error": "unsupported_module"}), 400

    tenant = _active_tenant_for_settings()
    if not tenant:
        return jsonify({"ok": False, "error": "tenant_not_set"}), 400

    settings = dict(tenant.get_settings() or {})
    cf = dict(settings.get("custom_fields") or {})
    mod_fields = list(cf.get(mod) or [])

    if request.method == "GET":
        return jsonify({"ok": True, "module": mod, "fields": mod_fields})

    data = request.get_json() or {}
    label_ar = str(data.get("label_ar") or "").strip()
    if not label_ar:
        return jsonify({"ok": False, "error": "اسم الحقل مطلوب"}), 400
    ftype = str(data.get("type") or "text").strip().lower()
    if ftype not in ("text", "number", "date", "select"):
        ftype = "text"
    raw_key = re.sub(r"[^a-zA-Z0-9_]+", "_", str(data.get("key") or "").strip().lower()).strip("_")[:48]
    if not raw_key:
        raw_key = "cf_" + hashlib.md5(label_ar.encode("utf-8")).hexdigest()[:6]
    opts = [str(x).strip() for x in (data.get("options") or []) if str(x).strip()][:30]
    entry = {"key": raw_key, "label_ar": label_ar, "type": ftype, "options": opts}

    replaced = False
    for idx, ex in enumerate(mod_fields):
        if isinstance(ex, dict) and ex.get("key") == raw_key:
            mod_fields[idx] = entry
            replaced = True
            break
    if not replaced:
        mod_fields.append(entry)

    cf[mod] = mod_fields
    tenant.update_settings(custom_fields=cf)
    return jsonify({"ok": True, "module": mod, "field": entry, "fields": mod_fields})


@bp.route("/api/custom-fields/<string:module_name>/<string:field_key>", methods=["DELETE"])
@login_required
@permission_required("settings.view")
def api_delete_module_custom_field(module_name, field_key):
    from flask import jsonify
    mod = (module_name or "").strip().lower()
    if mod not in _CUSTOM_FIELD_MODULES:
        return jsonify({"ok": False, "error": "unsupported_module"}), 400
    tenant = _active_tenant_for_settings()
    if not tenant:
        return jsonify({"ok": False, "error": "tenant_not_set"}), 400

    settings = dict(tenant.get_settings() or {})
    cf = dict(settings.get("custom_fields") or {})
    cf[mod] = [f for f in (cf.get(mod) or []) if isinstance(f, dict) and f.get("key") != field_key]
    tenant.update_settings(custom_fields=cf)
    return jsonify({"ok": True, "module": mod, "fields": cf[mod]})

