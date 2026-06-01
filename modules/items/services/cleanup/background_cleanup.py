import threading
import time
from flask import current_app
from modules.items.services.items_service import items_service

# ============================================================
# Background Worker — Fast Mode (for stress testing)
# ============================================================

def background_delete_worker(app):
    """
    Background deletion worker.
    Runs every 5 seconds and deletes up to 500 items per batch.
    Uses app.app_context() to avoid context errors.
    """
    with app.app_context():
        while True:
            try:
                deleted = items_service.process_deletion_batch(limit=500)
                if deleted > 0:
                    print(f"[BackgroundDelete] Deleted {deleted} items")
            except Exception as e:
                print("[BackgroundDelete] ERROR:", e)

            time.sleep(5)  # fast cycle for testing


def start_background_worker(app):
    """
    Starts the worker thread once when Flask starts.
    """
    t = threading.Thread(target=background_delete_worker, args=(app,), daemon=True)
    t.start()
    print("🔥 Background deletion worker started (FAST MODE)")