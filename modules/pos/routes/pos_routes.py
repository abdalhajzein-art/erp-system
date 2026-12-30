# ============================================================
#   POS Module — Fast Retail / Restaurant Quick-Sale Screen
#   - Barcode / live search item picker
#   - Touch-friendly cart, discount, cash/card/transfer
#   - Persisted PosSale + Auto StockMovement (OUT)
#   - Auto Double-Entry JournalEntry (when CoA accounts exist)
#   - Printable 80mm thermal receipt
# ============================================================

from datetime import datetime, date
from flask import Blueprint, g, jsonify, render_template, request, url_for
from flask_login import current_user, login_required

from extensions import db
from modules.items.models.items_model import Item
from modules.warehouses.models.warehouses_model import Warehouse
from modules.tenants.models.tenant_model import Tenant
from modules.pos.models.pos_model import PosSale
from modules.inventory.models.inventory_model import InventoryItem
from modules.inventory.models.stock_movement_model import StockMovement
from modules.accounting.models.accounting_models import Account, JournalEntry, JournalEntryLine

pos_bp = Blueprint(
    "pos",
    __name__,
    url_prefix="/pos",
    template_folder="../templates",
)


def _current_tenant_id():
    return getattr(g, "current_tenant_id", None) or getattr(current_user, "tenant_id", None)


def _next_receipt_no(tenant_id):
    last = PosSale.query.filter_by(tenant_id=tenant_id).order_by(PosSale.id.desc()).first()
    seq = ((last.id or 0) + 1) if last else 1
    return f"POS-{tenant_id}-{seq:06d}"


def _auto_post_pos_journal(tenant_id, sale, user_id):
    """ينشئ قيد بيع مزدوج متوازن تلقائياً إن توفّر حساب أصول (صندوق/بنك) وحساب إيرادات."""
    cash_acc = (
        Account.query.filter_by(tenant_id=tenant_id, account_type="asset", is_group=False, is_active=True)
        .order_by(Account.code.asc())
        .first()
    )
    rev_acc = (
        Account.query.filter_by(tenant_id=tenant_id, account_type="revenue", is_group=False, is_active=True)
        .order_by(Account.code.asc())
        .first()
    )
    if not cash_acc or not rev_acc or sale.total <= 0:
        return False

    desc = f"مبيعات نقطة البيع {sale.receipt_no}"
    entry = JournalEntry(
        tenant_id=tenant_id,
        entry_no=f"JE-{sale.receipt_no}",
        entry_date=datetime.utcnow(),
        description=desc,
        source="pos_sale",
        reference_type="pos_sale",
        reference_id=sale.id,
        status="posted",
        created_by=user_id,
    )
    db.session.add(entry)
    db.session.flush()

    db.session.add(JournalEntryLine(
        entry_id=entry.id, account_id=cash_acc.id, debit=sale.total, credit=0.0, description=desc
    ))
    db.session.add(JournalEntryLine(
        entry_id=entry.id, account_id=rev_acc.id, debit=0.0, credit=sale.total, description=desc
    ))
    return True


@pos_bp.route("/")
@login_required
def index():
    tenant_id = _current_tenant_id()
    items = (
        Item.query.filter_by(tenant_id=tenant_id, status="active")
        .order_by(Item.name.asc())
        .all()
        if tenant_id
        else []
    )
    warehouses = (
        Warehouse.query.filter_by(tenant_id=tenant_id, is_archived=False)
        .order_by(Warehouse.id.asc())
        .all()
        if tenant_id
        else []
    )
    recent_sales = (
        PosSale.query.filter_by(tenant_id=tenant_id)
        .order_by(PosSale.id.desc())
        .limit(10)
        .all()
        if tenant_id
        else []
    )
    return render_template("pos/index.html", items=items, warehouses=warehouses, recent_sales=recent_sales)


@pos_bp.route("/checkout", methods=["POST"])
@login_required
def checkout():
    tenant_id = _current_tenant_id()
    if not tenant_id:
        return jsonify({"ok": False, "error": "لا توجد شركة محددة."}), 400

    # 0) الفترة المحاسبية المقفلة تمنع إصدار فواتير جديدة
    from modules.tax_compliance.models.compliance_model import is_date_locked
    # تاريخ العمل المحلي (نفس اصطلاح إنشاء الفترات وفحصها في compliance_routes) —
    # استخدام utcnow كان يسمح بالبيع داخل فترة مقفلة لعدة ساعات بعد منتصف الليل المحلي
    if is_date_locked(tenant_id, date.today()):
        return jsonify({"ok": False, "error": "الفترة المحاسبية الحالية مقفلة — لا يمكن إصدار فواتير."}), 409

    data = request.get_json(silent=True) or {}
    raw_lines = data.get("items") or []
    if not raw_lines:
        return jsonify({"ok": False, "error": "السلة فارغة."}), 400

    warehouse_id = data.get("warehouse_id")
    if warehouse_id:
        warehouse_id = int(warehouse_id)
    else:
        default_wh = (
            Warehouse.query.filter_by(tenant_id=tenant_id, is_archived=False)
            .order_by(Warehouse.id.asc())
            .first()
        )
        warehouse_id = default_wh.id if default_wh else None

    verified_lines = []
    subtotal = 0.0
    for line in raw_lines:
        item_id = line.get("id")
        qty = float(line.get("qty") or 0)
        price = float(line.get("price") or 0)
        if not item_id or qty <= 0:
            continue
        item = Item.query.filter_by(id=item_id, tenant_id=tenant_id).first()
        if not item:
            continue
        line_total = round(qty * price, 2)
        subtotal += line_total
        verified_lines.append({
            "id": item.id,
            "code": item.code,
            "name": item.name,
            "qty": qty,
            "price": price,
            "total": line_total,
        })

    if not verified_lines:
        return jsonify({"ok": False, "error": "لا توجد أصناف صالحة في السلة."}), 400

    discount = max(0.0, float(data.get("discount") or 0))
    total = max(0.0, round(subtotal - discount, 2))
    payment_method = str(data.get("payment_method") or "cash")
    if payment_method not in ("cash", "card", "transfer"):
        payment_method = "cash"
    paid = float(data.get("paid") or total)
    change_due = max(0.0, round(paid - total, 2))

    sale = PosSale(
        tenant_id=tenant_id,
        receipt_no=_next_receipt_no(tenant_id),
        warehouse_id=warehouse_id,
        cashier_id=current_user.id,
        payment_method=payment_method,
        subtotal=round(subtotal, 2),
        discount=round(discount, 2),
        total=total,
        paid=round(paid, 2),
        change_due=change_due,
        items_json=verified_lines,
    )
    db.session.add(sale)
    db.session.flush()

    # 0.5) ختم الفاتورة في سلسلة السلامة المالية (بصمة مربوطة بالفاتورة السابقة)
    from modules.tax_compliance.services.fiscal_chain import seal_sale, last_sealed_hash
    seal_sale(sale, last_sealed_hash(tenant_id))

    # 1) خصم المخزون وتوثيق حركة OUT في دفتر المخزون المركزي
    stock_deducted = False
    if warehouse_id:
        for vl in verified_lines:
            inv = InventoryItem.query.filter_by(
                tenant_id=tenant_id,
                item_id=vl["id"],
                warehouse_id=warehouse_id,
            ).first()
            before_qty = float(inv.on_hand or 0) if inv else 0.0
            after_qty = before_qty - vl["qty"]
            if inv:
                inv.on_hand = after_qty
            else:
                inv = InventoryItem(
                    tenant_id=tenant_id,
                    item_id=vl["id"],
                    warehouse_id=warehouse_id,
                    on_hand=after_qty,
                )
                db.session.add(inv)
            db.session.add(StockMovement(
                tenant_id=tenant_id,
                item_id=vl["id"],
                warehouse_id=warehouse_id,
                movement_type="OUT",
                quantity=vl["qty"],
                reference_type="pos_sale",
                reference_id=sale.id,
                note=f"صرف تلقائي نقطة البيع {sale.receipt_no}",
                on_hand_before=before_qty,
                on_hand_after=after_qty,
            ))
            stock_deducted = True

    # 2) ترحيل قيد يومية مزدوج تلقائي إن توفّرت الحسابات في الدليل
    accounting_posted = False
    try:
        accounting_posted = _auto_post_pos_journal(tenant_id, sale, current_user.id)
    except Exception:
        accounting_posted = False

    db.session.commit()

    return jsonify({
        "ok": True,
        "sale_id": sale.id,
        "receipt_no": sale.receipt_no,
        "total": sale.total,
        "stock_deducted": stock_deducted,
        "accounting_posted": accounting_posted,
        "receipt_url": url_for("pos.receipt", sale_id=sale.id),
    })


@pos_bp.route("/receipt/<int:sale_id>")
@login_required
def receipt(sale_id):
    tenant_id = _current_tenant_id()
    sale = PosSale.query.filter_by(id=sale_id, tenant_id=tenant_id).first_or_404()
    tenant = db.session.get(Tenant, int(tenant_id)) if tenant_id else None
    from modules.tax_compliance.models.compliance_model import TaxSetting, build_zatca_tlv_qr
    from modules.tax_compliance.services.zatca_service import tlv_to_svg
    from modules.tax_compliance.services.fiscal_chain import verify_sale
    tax_setting = TaxSetting.query.filter_by(tenant_id=tenant_id).first() if tenant_id else None
    vat_rate = float(tax_setting.vat_rate or 0) if (tax_setting and tax_setting.vat_enabled) else 0.0
    vat_amount = round(float(sale.total or 0) - (float(sale.total or 0) / (1 + vat_rate / 100.0)), 2) if vat_rate > 0 else 0.0
    zatca_tlv = None
    if tax_setting and tax_setting.zatca_qr_enabled:
        zatca_tlv = build_zatca_tlv_qr(
            tax_setting.seller_name or (tenant.legal_name if tenant else "DNA ERP"),
            tax_setting.tax_number or (tenant.tax_id if tenant else ""),
            sale.created_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
            sale.total,
            vat_amount,
        )
    return render_template(
        "pos/receipt.html",
        sale=sale,
        tenant=tenant,
        vat_rate=vat_rate,
        vat_amount=vat_amount,
        zatca_tlv=zatca_tlv,
        zatca_qr_svg=tlv_to_svg(zatca_tlv) if zatca_tlv else None,
        chain_ok=verify_sale(sale),
    )
