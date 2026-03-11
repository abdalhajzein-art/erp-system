from flask import Blueprint, jsonify, Response, stream_with_context
from utils.access_control import require_auth
from extensions import db

from models.customers import Customer
from models.suppliers import Supplier
from models.items import Item
from models.inventory import InventoryItem

import json
import time

bp = Blueprint("dashboard_api", __name__, url_prefix="/api/dashboard")


# ============================================================
# KPIs (عدادات)
# ============================================================
@bp.get("/kpis")
@require_auth
def api_kpis():
    return jsonify({
        "ok": True,
        "customers": Customer.query.count(),
        "suppliers": Supplier.query.count(),
        "items": Item.query.filter_by(status="active").count(),
        "inventory": InventoryItem.query.count(),
        "value": db.session.query(
            db.func.sum(InventoryItem.on_hand * Item.base_price)
        ).join(Item, Item.id == InventoryItem.item_id).scalar() or 0
    })


# ============================================================
# SSE — بث حي للعدادات
# ============================================================
@bp.get("/stream/kpis")
@require_auth
def api_stream_kpis():

    def event_stream():
        last_payload = None

        while True:
            payload = {
                "customers": Customer.query.count(),
                "suppliers": Supplier.query.count(),
                "items": Item.query.filter_by(status="active").count(),
                "inventory": InventoryItem.query.count(),
                "value": db.session.query(
                    db.func.sum(InventoryItem.on_hand * Item.base_price)
                ).join(Item, Item.id == InventoryItem.item_id).scalar() or 0
            }

            data_str = json.dumps(payload)

            if data_str != last_payload:
                last_payload = data_str
                yield f"data: {data_str}\n\n"

            time.sleep(2)

    return Response(
        stream_with_context(event_stream()),
        mimetype="text/event-stream"
    )