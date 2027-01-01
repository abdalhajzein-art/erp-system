from flask import Blueprint, g, jsonify, request

from modules.api_access.models.api_key_model import api_key_required
from modules.customers.models.customers_model import Customer
from modules.items.models.items_model import Item
from modules.suppliers.models.suppliers_model import Supplier


bp = Blueprint("public_api", __name__, url_prefix="/api/v1")
MAX_PAGE_SIZE = 100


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
    if not row:
        return jsonify(error="not_found"), 404
    return jsonify(data=serializer(row))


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


@bp.get("/suppliers")
@api_key_required("suppliers:read")
def list_suppliers():
    return _list_response(Supplier, _supplier_data)


@bp.get("/suppliers/<int:supplier_id>")
@api_key_required("suppliers:read")
def get_supplier(supplier_id):
    return _detail_response(Supplier, supplier_id, _supplier_data)
