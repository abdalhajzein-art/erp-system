import json
import redis
import uuid
from datetime import datetime
from flask import current_app

# ============================================================
# Redis Client (Lazy Initialization + Safe)
# ============================================================

_redis_client = None

def get_redis():
    """
    Lazy Redis initialization.
    إذا Redis غير متوفر → نرجع None بدون كسر النظام.
    """
    global _redis_client

    if _redis_client is None:
        try:
            redis_url = current_app.config.get("REDIS_URL")

            if redis_url:
                _redis_client = redis.from_url(redis_url, decode_responses=True)
            else:
                _redis_client = redis.Redis(
                    host=current_app.config.get("REDIS_HOST", "localhost"),
                    port=current_app.config.get("REDIS_PORT", 6379),
                    db=current_app.config.get("REDIS_DB", 0),
                    decode_responses=True
                )

        except Exception:
            _redis_client = None

    return _redis_client


# قناة الأحداث
CHANNEL = "behavior_events"

# fallback queue (in-memory)
_fallback_queue = []


# ============================================================
# Publish Event
# ============================================================

def publish_event(event_type, data):
    """
    يرسل حدث إلى Redis Pub/Sub.
    إذا Redis غير متوفر → يتم تخزين الحدث في fallback queue.
    """

    payload = {
        "type": event_type,
        "event_id": str(uuid.uuid4()),
        "timestamp": datetime.utcnow().isoformat(),
        "data": data,
    }

    client = get_redis()

    if not client:
        print("⚠️ Redis unavailable → Event queued locally:", payload)
        _fallback_queue.append(payload)
        return

    try:
        client.publish(CHANNEL, json.dumps(payload))
    except Exception as e:
        print("⚠️ Redis publish failed:", e)
        print("Event queued locally:", payload)
        _fallback_queue.append(payload)


# ============================================================
# Flush Fallback Queue (Worker will call this)
# ============================================================

def flush_fallback():
    """
    يحاول إرسال الأحداث المتراكمة في الذاكرة إلى Redis.
    يتم استدعاؤه من الـ worker.
    """
    client = get_redis()
    if not client:
        return 0

    sent = 0
    while _fallback_queue:
        event = _fallback_queue.pop(0)
        try:
            client.publish(CHANNEL, json.dumps(event))
            sent += 1
        except Exception:
            _fallback_queue.insert(0, event)
            break

    return sent


# ============================================================
# Subscribe (Used by Worker)
# ============================================================

def subscribe():
    """
    الاشتراك في قناة الأحداث.
    يستخدمه الـ worker فقط.
    """
    client = get_redis()
    if not client:
        print("❌ Redis unavailable → Worker cannot subscribe.")
        return None

    try:
        pubsub = client.pubsub()
        pubsub.subscribe(CHANNEL)
        return pubsub
    except Exception as e:
        print("❌ Redis subscribe failed:", e)
        return None