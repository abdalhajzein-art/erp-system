# ============================================================
#   SaaS Billing & Subscription Automation Module
#   - System Owner (/billing/): manage all tenant plans & invoices
#     * 1-click generate monthly invoice
#     * 1-click mark paid -> auto-activates Tenant & syncs plan
#     * 1-click suspend overdue tenant
#   - Tenant View (/billing/my-plan): view own plan, quota & invoices
# ============================================================

from datetime import datetime, timedelta
from flask import Blueprint, flash, g, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from extensions import db
from modules.billing.entitlements import apply_plan
from modules.billing.models.billing_model import (
    PLAN_PRICES,
    PaymentIntent,
    SubscriptionInvoice,
)
from modules.tenants.models.tenant_model import Tenant
from modules.system_owner.routes.system_owner_routes import system_owner_required

billing_bp = Blueprint(
    "billing",
    __name__,
    url_prefix="/billing",
    template_folder="../templates",
)


def _next_invoice_no(tenant_id):
    last = SubscriptionInvoice.query.order_by(SubscriptionInvoice.id.desc()).first()
    seq = ((last.id or 0) + 1) if last else 1
    return f"INV-{tenant_id}-{datetime.utcnow().strftime('%Y%m')}-{seq:04d}"


@billing_bp.route("/")
@login_required
@system_owner_required
def index():
    tenants = Tenant.query.order_by(Tenant.id.desc()).all()
    tenant_map = {t.id: t for t in tenants}
    invoices = SubscriptionInvoice.query.order_by(SubscriptionInvoice.id.desc()).limit(100).all()

    total_mrr = sum(PLAN_PRICES.get((t.plan or "starter").lower(), 0) for t in tenants if t.is_active())
    paid_sum = sum(i.amount or 0 for i in invoices if i.status == "paid")
    pending_sum = sum(i.amount or 0 for i in invoices if i.status in ("pending", "overdue"))

    return render_template(
        "billing/billing_admin.html",
        tenants=tenants,
        tenant_map=tenant_map,
        invoices=invoices,
        plan_prices=PLAN_PRICES,
        kpis={
            "mrr": total_mrr,
            "paid": paid_sum,
            "pending": pending_sum,
            "active_tenants": sum(1 for t in tenants if t.is_active()),
        },
    )


@billing_bp.route("/generate/<int:tenant_id>", methods=["POST"])
@login_required
@system_owner_required
def generate_invoice(tenant_id):
    tenant = Tenant.query.get_or_404(tenant_id)
    plan = (request.form.get("plan") or tenant.plan or "starter").lower()
    if plan not in PLAN_PRICES:
        plan = "starter"
    amount = request.form.get("amount", type=float)
    if amount is None or amount < 0:
        amount = PLAN_PRICES[plan]

    now = datetime.utcnow()
    inv = SubscriptionInvoice(
        tenant_id=tenant.id,
        invoice_no=_next_invoice_no(tenant.id),
        plan=plan,
        amount=round(amount, 2),
        currency=(request.form.get("currency") or "USD").upper()[:10],
        status="pending",
        period_start=now,
        period_end=now + timedelta(days=30),
        note=(request.form.get("note") or f"اشتراك شهري — باقة {plan}")[:255],
    )
    db.session.add(inv)
    db.session.commit()
    flash(f"تم إصدار الفاتورة {inv.invoice_no} بنجاح.", "success")
    return redirect(url_for("billing.index"))


@billing_bp.route("/invoices/<int:inv_id>/mark-paid", methods=["POST"])
@login_required
@system_owner_required
def mark_paid(inv_id):
    inv = SubscriptionInvoice.query.get_or_404(inv_id)
    inv.status = "paid"
    inv.paid_at = datetime.utcnow()

    tenant = db.session.get(Tenant, inv.tenant_id)
    if tenant:
        tenant.status = "active"
        if tenant.plan != inv.plan:
            apply_plan(tenant, inv.plan)

    db.session.commit()
    flash(f"تم تأكيد دفع {inv.invoice_no} وتفعيل الشركة تلقائياً.", "success")
    return redirect(url_for("billing.index"))


@billing_bp.route("/tenants/<int:tenant_id>/suspend", methods=["POST"])
@login_required
@system_owner_required
def suspend_tenant(tenant_id):
    tenant = Tenant.query.get_or_404(tenant_id)
    tenant.status = "suspended"
    db.session.commit()
    flash(f"تم إيقاف «{tenant.display_name or tenant.legal_name}» مؤقتاً.", "success")
    return redirect(url_for("billing.index"))


@billing_bp.route("/payment-intent/<int:inv_id>", methods=["POST"])
@login_required
def create_payment_intent(inv_id):
    tid = getattr(g, "current_tenant_id", None) or getattr(
        current_user,
        "tenant_id",
        None,
    )
    invoice = SubscriptionInvoice.query.filter_by(
        id=inv_id,
        tenant_id=int(tid),
    ).first_or_404()
    provider = (request.form.get("provider") or "manual").strip().lower()
    if provider not in {"manual", "bank_transfer"}:
        provider = "manual"
    existing = PaymentIntent.query.filter_by(
        tenant_id=invoice.tenant_id,
        invoice_id=invoice.id,
        status="pending",
    ).first()
    if existing:
        flash("يوجد نية دفع معلّقة لهذه الفاتورة.", "success")
        return redirect(url_for("billing.my_plan"))
    intent = PaymentIntent(
        tenant_id=invoice.tenant_id,
        invoice_id=invoice.id,
        provider=provider,
        reference=f"PAY-{invoice.invoice_no}-{datetime.utcnow().strftime('%H%M%S')}",
        amount=invoice.amount,
        currency=invoice.currency,
        status="pending",
        payload={"invoice_no": invoice.invoice_no, "provider": provider},
    )
    db.session.add(intent)
    db.session.commit()
    flash("تم إنشاء نية الدفع بانتظار التأكيد.", "success")
    return redirect(url_for("billing.my_plan"))


@billing_bp.route("/my-plan")
@login_required
def my_plan():
    tid = getattr(g, "current_tenant_id", None) or getattr(current_user, "tenant_id", None)
    tenant = db.session.get(Tenant, int(tid)) if tid else None
    from modules.api_access.models.api_key_model import (
        API_MONTHLY_LIMITS,
        current_month_api_usage,
    )

    plan = (tenant.plan or "starter").lower() if tenant else "starter"
    invoices = (
        SubscriptionInvoice.query.filter_by(tenant_id=int(tid))
        .order_by(SubscriptionInvoice.id.desc())
        .all()
        if tid
        else []
    )
    return render_template(
        "billing/my_plan.html",
        tenant=tenant,
        invoices=invoices,
        plan_prices=PLAN_PRICES,
        api_monthly_usage=current_month_api_usage(int(tid)) if tid else 0,
        api_monthly_limit=API_MONTHLY_LIMITS.get(
            plan,
            API_MONTHLY_LIMITS["starter"],
        ),
    )
