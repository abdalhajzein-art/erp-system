import sys, os
sys.path.append(os.path.dirname(os.path.dirname(__file__)))

import json
import redis
from models.user_behavior import UserBehavior
from extensions import db

print("🔥 DEBUG: Worker module imported:", __file__)

r = redis.Redis(host="localhost", port=6379, db=0)
CHANNEL = "behavior_events"


def handle_event(event):
    print("📥 DEBUG: handle_event called with:", event)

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

        print("💾 DEBUG: Behavior saved to DB")


def run():
    print("🔥 DEBUG: run() started")

    pubsub = r.pubsub()
    pubsub.subscribe(CHANNEL)

    print("📡 Behavior Worker is running and listening for events...")

    for message in pubsub.listen():
        print("📨 DEBUG: Raw message from Redis:", message)

        if message["type"] != "message":
            continue

        payload = json.loads(message["data"])
        handle_event(payload)


if __name__ == "__main__":
    print("🔥 DEBUG: __main__ executed")
    run()