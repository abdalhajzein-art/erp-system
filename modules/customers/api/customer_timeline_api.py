from flask import Blueprint, request, jsonify
from extensions import db
from modules.customers.models.customer_timeline_model import CustomerTimeline
from datetime import datetime

from rbac.middleware.access_control import permission_required

customer_timeline_api = Blueprint(
    "customer_timeline_api",
    __name__,
    url_prefix="/api/customer-timeline"
)


# ============================================================
#  إنشاء Timeline جديد لعميل
# ============================================================
@customer_timeline_api.post("")
@permission_required("customers.edit")
def create_timeline():
    try:
        data = request.get_json() or {}

        customer_id = data.get("customer_id")
        title = data.get("title")
        text = data.get("text")
        tenant_id = data.get("tenant_id")

        # NEW FIELDS
        type_ = data.get("type")          # call, whatsapp, email, sms, visit, note
        channel = data.get("channel")     # inbound, outbound
        user_id = data.get("user_id")     # الموظف الذي قام بالتواصل
        priority = data.get("priority")   # low, medium, high
        sentiment = data.get("sentiment") # positive, neutral, negative

        if not customer_id or not title or not text:
            return jsonify({
                "ok": False,
                "error": "customer_id و title و text مطلوبة"
            }), 400

        timeline = CustomerTimeline(
            customer_id=customer_id,
            title=title,
            text=text,
            tenant_id=tenant_id,

            # NEW FIELDS
            type=type_,
            channel=channel,
            user_id=user_id,
            priority=priority,
            sentiment=sentiment,

            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )

        db.session.add(timeline)
        db.session.commit()

        return jsonify({
            "ok": True,
            "message": "تم إضافة الحدث للعميل",
            "timeline": timeline.to_dict()
        }), 201

    except Exception as e:
        db.session.rollback()
        return jsonify({"ok": False, "error": str(e)}), 500



# ============================================================
#  جلب كل Timeline لعميل
# ============================================================
@customer_timeline_api.get("/<int:customer_id>")
@permission_required("customers.view")
def list_timeline(customer_id):
    try:
        tenant_id = request.args.get("tenant_id")

        query = CustomerTimeline.query.filter_by(customer_id=customer_id)

        if tenant_id:
            query = query.filter_by(tenant_id=tenant_id)

        items = query.order_by(CustomerTimeline.id.desc()).all()

        return jsonify({
            "ok": True,
            "count": len(items),
            "items": [i.to_dict() for i in items]
        })

    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500



# ============================================================
#  تعديل Timeline
# ============================================================
@customer_timeline_api.put("/item/<int:item_id>")
@permission_required("customers.edit")
def update_timeline(item_id):
    try:
        timeline = CustomerTimeline.query.get(item_id)

        if not timeline:
            return jsonify({"ok": False, "error": "السجل غير موجود"}), 404

        data = request.get_json() or {}

        timeline.title = data.get("title", timeline.title)
        timeline.text = data.get("text", timeline.text)

        # NEW FIELDS
        timeline.type = data.get("type", timeline.type)
        timeline.channel = data.get("channel", timeline.channel)
        timeline.user_id = data.get("user_id", timeline.user_id)
        timeline.priority = data.get("priority", timeline.priority)
        timeline.sentiment = data.get("sentiment", timeline.sentiment)

        timeline.updated_at = datetime.utcnow()

        db.session.commit()

        return jsonify({
            "ok": True,
            "message": "تم تحديث السجل",
            "timeline": timeline.to_dict()
        })

    except Exception as e:
        db.session.rollback()
        return jsonify({"ok": False, "error": str(e)}), 500



# ============================================================
#  حذف Timeline
# ============================================================
@customer_timeline_api.delete("/item/<int:item_id>")
@permission_required("customers.edit")
def delete_timeline(item_id):
    try:
        timeline = CustomerTimeline.query.get(item_id)

        if not timeline:
            return jsonify({"ok": False, "error": "السجل غير موجود"}), 404

        db.session.delete(timeline)
        db.session.commit()

        return jsonify({
            "ok": True,
            "message": "تم حذف السجل بنجاح"
        })

    except Exception as e:
        db.session.rollback()
        return jsonify({"ok": False, "error": str(e)}), 500