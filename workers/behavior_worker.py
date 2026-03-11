import os
import json
import redis
from app import create_app
from extensions import db
from models.user_behavior import UserBehavior

# Create Flask app context
app = create_app()
app.app_context().push()

# Redis connection
REDIS_URL = os.getenv("REDIS_URL")
r = redis.Redis.from_url(REDIS_URL)

CHANNEL = "behavior_events"

def handle_event(event):
    etype = event["type"]
    data = event["data"]

    if etype == "ACCESS_EVENT":
        ub = UserBehavior(
            user_id=data.get("user_id"),
            permission_code=data.get("permission_code"),
            intent=data.get("intent"),
            impact=data.get("impact"),
            channel=data.get("channel"),
            is_sensitive=data.get("is_sensitive", False),
            is_monitored=data.get("is_monitored", False),
            is_allowed=data.get("is_allowed", True),
            endpoint=data.get("endpoint"),
            method=data.get("method"),
            ip=data.get("ip"),
            user_agent=data.get("user_agent"),
            device_type=data.get("device_type"),
            geo_location=data.get("geo_location"),
            raw_data=data.get("raw_data"),
        )

        db.session.add(ub)
        db.session.commit()

def run():
    pubsub = r.pubsub()
    pubsub.subscribe(CHANNEL)

    print("📡 Worker listening on Redis channel:", CHANNEL)

    for message in pubsub.listen():
        if message["type"] != "message":
            continue

        payload = json.loads(message["data"])
        handle_event(payload)

if __name__ == "__main__":
    run()