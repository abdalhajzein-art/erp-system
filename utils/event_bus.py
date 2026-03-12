import json
import redis

r = redis.Redis(host="localhost", port=6379, db=0)

CHANNEL = "behavior_events"

def publish_event(event_type, data):
    payload = {
        "type": event_type,
        "data": data,
    }

    try:
        r.publish(CHANNEL, json.dumps(payload))
    except Exception:
        # Redis not available (development mode)
        pass