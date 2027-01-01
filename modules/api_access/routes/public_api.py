from flask import Blueprint, g, jsonify, request
from extensions import db
from sqlalchemy import or_

from modules.api_access.models.api_key_model import api_key_required
from modules.customers.models.customers_model import Customer
from modules.items.models.items_model import Item
from modules.suppliers.models.suppliers_model import Supplier
from modules.api_access.services.webhooks_service import deliver_webhook, enqueue_webhook


bp = Blueprint("public_api", __name__, url_prefix="/api/v1")
MAX_PAGE_SIZE = 100
CONTACT_FIELDS = {
    "name": 150,
    "email": 255,
    "phone": 50,
    "address": 255,
    "type": 50,
    "tags": 255,
}


def _item_data(item):
    return {
        "id": item.id,
        "code": item.code,
        "name": item.name,
        "type": item.type,
        "status": item.status,
        "base_price": item.base_price,
    }


def _customer_data(customer):
    return {
        "id": customer.id,
        "name": customer.name,
        "email": customer.email,
        "phone": customer.phone,
        "type": customer.type,
        "status": customer.status,
        "created_at": customer.created_at.isoformat() if customer.created_at else None,
    }


def _supplier_data(supplier):
    return {
        "id": supplier.id,
        "name": supplier.name,
        "email": supplier.email,
        "phone": supplier.phone,
        "type": supplier.type,
        "status": supplier.status,
        "created_at": supplier.created_at.isoformat() if supplier.created_at else None,
    }


def _pagination_args():
    try:
        page = int(request.args.get("page", "1"))
        per_page = int(request.args.get("per_page", "50"))
    except (TypeError, ValueError):
        return None, (jsonify(error="invalid_pagination"), 400)

    if page < 1 or per_page < 1 or per_page > MAX_PAGE_SIZE:
        return None, (jsonify(error="invalid_pagination"), 400)
    return (page, per_page), None


def _list_response(model, serializer):
    pagination, error = _pagination_args()
    if error:
        return error

    page, per_page = pagination
    query = model.query.filter(model.tenant_id == g.current_tenant_id)
    if model is Customer:
        query = query.filter(
            or_(Customer.status.is_(None), Customer.status != "archived")
        )
    elif model is Supplier:
        query = query.filter(
            or_(Supplier.is_archived.is_(False), Supplier.is_archived.is_(None))
        )
    total = query.count()
    rows = (
        query.order_by(model.id.asc())
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )
    return jsonify(
        data=[serializer(row) for row in rows],
        pagination={
            "page": page,
            "per_page": per_page,
            "total": total,
            "total_pages": (total + per_page - 1) // per_page,
            "has_next": page * per_page < total,
            "has_previous": page > 1,
        },
    )


def _detail_response(model, record_id, serializer):
    row = model.query.filter_by(
        id=record_id,
        tenant_id=g.current_tenant_id,
    ).first()
    if row and (
        (model is Customer and row.status == "archived")
        or (model is Supplier and row.is_archived)
    ):
        row = None
    if not row:
        return jsonify(error="not_found"), 404
    return jsonify(data=serializer(row))


def _validated_contact_values(require_name):
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return None, (jsonify(error="invalid_json", message="A JSON object is required"), 400)

    unknown_fields = set(payload) - CONTACT_FIELDS.keys()
    if unknown_fields:
        return None, (
            jsonify(error="unsupported_fields", fields=sorted(unknown_fields)),
            400,
        )
    if not payload and not require_name:
        return None, (
            jsonify(error="validation_error", message="At least one field is required"),
            400,
        )

    values = {}
    for field, max_length in CONTACT_FIELDS.items():
        if field not in payload:
            continue
        value = payload[field]
        if field == "name" and (not isinstance(value, str) or not value.strip()):
            return None, (
                jsonify(error="validation_error", fields={"name": "required"}),
                400,
            )
        if value is not None and not isinstance(value, str):
            return None, (
                jsonify(
                    error="validation_error",
                    fields={field: "must_be_string"},
                ),
                400,
            )
        if isinstance(value, str) and len(value.strip()) > max_length:
            return None, (
                jsonify(error="validation_error", fields={field: "too_long"}),
                400,
            )
        values[field] = value.strip() if isinstance(value, str) else value

    if require_name and "name" not in values:
        return None, (jsonify(error="validation_error", fields={"name": "required"}), 400)
    return values, None


def _create_contact(model, serializer):
    values, error = _validated_contact_values(require_name=True)
    if error:
        return error

    values["tenant_id"] = g.current_tenant_id
    row = model(**values)
    db.session.add(row)
    db.session.flush()
    if model is Customer:
        deliveries = enqueue_webhook(g.current_tenant_id, "customer.created", serializer(row))
    else:
        deliveries = enqueue_webhook(g.current_tenant_id, "supplier.created", serializer(row))
    db.session.commit()
    for delivery in deliveries:
        deliver_webhook(delivery)
    response = jsonify(data=serializer(row))
    response.status_code = 201
    response.headers["Location"] = request.base_url.rstrip("/") + f"/{row.id}"
    return response


def _update_contact(model, record_id, serializer):
    values, error = _validated_contact_values(require_name=False)
    if error:
        return error

    row = model.query.filter_by(
        id=record_id,
        tenant_id=g.current_tenant_id,
    ).first()
    if row and (
        (model is Customer and row.status == "archived")
        or (model is Supplier and row.is_archived)
    ):
        row = None
    if not row:
        return jsonify(error="not_found"), 404

    for field, value in values.items():
        setattr(row, field, value)
    if model is Customer:
        deliveries = enqueue_webhook(g.current_tenant_id, "customer.updated", serializer(row))
    else:
        deliveries = enqueue_webhook(g.current_tenant_id, "supplier.updated", serializer(row))
    db.session.commit()
    for delivery in deliveries:
        deliver_webhook(delivery)
    return jsonify(data=serializer(row))


def _archive_contact(model, record_id):
    row = model.query.filter_by(
        id=record_id,
        tenant_id=g.current_tenant_id,
    ).first()
    if not row:
        return jsonify(error="not_found"), 404

    row.status = "archived"
    if model is Supplier:
        row.is_archived = True
    deliveries = enqueue_webhook(
        g.current_tenant_id,
        "customer.archived" if model is Customer else "supplier.archived",
        {"id": row.id, "status": "archived"},
    )
    db.session.commit()
    for delivery in deliveries:
        deliver_webhook(delivery)
    return "", 204


@bp.get("/items")
@api_key_required("items:read")
def list_items():
    return _list_response(Item, _item_data)


@bp.get("/items/<int:item_id>")
@api_key_required("items:read")
def get_item(item_id):
    return _detail_response(Item, item_id, _item_data)


@bp.get("/customers")
@api_key_required("customers:read")
def list_customers():
    return _list_response(Customer, _customer_data)


@bp.get("/customers/<int:customer_id>")
@api_key_required("customers:read")
def get_customer(customer_id):
    return _detail_response(Customer, customer_id, _customer_data)


@bp.post("/customers")
@api_key_required("customers:write")
def create_customer():
    return _create_contact(Customer, _customer_data)


@bp.patch("/customers/<int:customer_id>")
@api_key_required("customers:write")
def update_customer(customer_id):
    return _update_contact(Customer, customer_id, _customer_data)


@bp.delete("/customers/<int:customer_id>")
@api_key_required("customers:write")
def archive_customer(customer_id):
    return _archive_contact(Customer, customer_id)


@bp.get("/suppliers")
@api_key_required("suppliers:read")
def list_suppliers():
    return _list_response(Supplier, _supplier_data)


@bp.get("/suppliers/<int:supplier_id>")
@api_key_required("suppliers:read")
def get_supplier(supplier_id):
    return _detail_response(Supplier, supplier_id, _supplier_data)


@bp.post("/suppliers")
@api_key_required("suppliers:write")
def create_supplier():
    return _create_contact(Supplier, _supplier_data)


@bp.patch("/suppliers/<int:supplier_id>")
@api_key_required("suppliers:write")
def update_supplier(supplier_id):
    return _update_contact(Supplier, supplier_id, _supplier_data)


@bp.delete("/suppliers/<int:supplier_id>")
@api_key_required("suppliers:write")
def archive_supplier(supplier_id):
    return _archive_contact(Supplier, supplier_id)
