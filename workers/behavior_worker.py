import json
from app import create_app
from extensions import db
from models.user_behavior import UserBehavior
from utils.event_bus import subscribe, flush_fallback, CHANNEL
from blueprints.behavior.services import (
    log_access_event,
    log_system_event,
    log_business_event,
)

# ============================================================
#   Setup Flask App Context
# ============================================================

app = create_app()
app.app_context().push()


# ============================================================
#   Handle Event
# ============================================================

def handle_event(event):
    """
    event = {
        "type": "ACCESS_EVENT" / "SYSTEM_EVENT" / "BUSINESS_EVENT",
        "event_id": "...",
        "timestamp": "...",
        "data": {...}
    }
    """

    if not isinstance(event, dict):
        print("⚠️ Ignored invalid event:", event)
        return

    etype = event.get("type")
    data = event.get("data", {}) or {}

    if not etype:
        print("⚠️ Ignored event: missing type")
        return

    try:
        if etype == "ACCESS_EVENT":
            log_access_event(
                user_id=data.get("user_id"),
                permission_code=data.get("permission_code"),
                is_allowed=data.get("is_allowed", False),
                is_sensitive=data.get("is_sensitive", False),
                impact=data.get("impact"),
                channel=data.get("channel"),
                ip=data.get("ip"),
                user_agent=data.get("user_agent"),
                endpoint=data.get("endpoint"),
                method=data.get("method"),
                raw_data=json.dumps(data.get("raw_data", {})) if data.get("raw_data") else None,
                tenant_id=data.get("tenant_id"),
            )

        elif etype == "SYSTEM_EVENT":
            log_system_event(
                user_id=data.get("user_id"),
                action=data.get("action"),
                message=data.get("message"),
                ip=data.get("ip"),
                user_agent=data.get("user_agent"),
                tenant_id=data.get("tenant_id"),
            )

        elif etype == "BUSINESS_EVENT":
            log_business_event(
                user_id=data.get("user_id"),
                entity=data.get("entity"),
                entity_id=data.get("entity_id"),
                action=data.get("action"),
                details=json.dumps(data.get("details")) if isinstance(data.get("details"), (dict, list)) else data.get("details"),
                ip=data.get("ip"),
                user_agent=data.get("user_agent"),
                tenant_id=data.get("tenant_id"),
            )

        else:
            print(f"⚠️ Unknown event type: {etype}")
            return

    except Exception as e:
        db.session.rollback()
        print("❌ Error saving behavior:", e)
        print("Event data:", data)


# ============================================================
#   Worker Loop
# ============================================================

def run():
    pubsub = subscribe()
    if not pubsub:
        print("❌ Worker stopped: cannot subscribe to Redis channel")
        return

    # حاول نفلّش أي أحداث متراكمة في fallback queue
    flushed = flush_fallback()
    if flushed:
        print(f"📤 Flushed {flushed} queued events from fallback.")

    print("📡 Behavior Worker listening on Redis channel:", CHANNEL)

    for message in pubsub.listen():
        raw = message.get("data")

        if not isinstance(raw, str):
            continue

        try:
            payload = json.loads(raw)
        except Exception:
            print("⚠️ Ignored invalid JSON message:", raw)
            continue

        try:
            handle_event(payload)
        except Exception as e:
            print("❌ Worker error:", e)
            print("Payload:", payload)


if __name__ == "__main__":
    run()