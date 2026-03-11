import sys
import subprocess
import time
import signal
import os
from flask import Flask
from config import Config
from extensions import db
from flask_migrate import Migrate
from flask_mail import Mail
from utils.clean_cache import clean_import_cache

# تعطيل كاش بايثون وتنظيف الاستيراد
sys.dont_write_bytecode = True
clean_import_cache()

migrate = Migrate()
mail = Mail()

# قائمة لتتبع العمليات الخلفية لضمان إغلاقها
background_processes = []

def run_command(command, daemon=False, capture_output=False):
    try:
        if daemon:
            proc = subprocess.Popen(
                command,
                stdout=subprocess.PIPE if capture_output else subprocess.DEVNULL,
                stderr=subprocess.PIPE if capture_output else subprocess.DEVNULL,
                text=True
            )
            background_processes.append(proc)
            return proc
        else:
            return subprocess.run(command, check=True)
    except Exception as e:
        print(f">>> Error executing {command}: {e}")

# 🔥 إغلاق نظيف 100%
def cleanup_processes(signum=None, frame=None):
    print("\n>>> CLEAN SHUTDOWN INITIATED...")

    print(">>> Stopping background workers...")
    for proc in background_processes:
        try:
            proc.terminate()
            proc.wait(timeout=2)
        except:
            pass

    print(">>> Shutting down Redis...")
    try:
        subprocess.run(["redis-cli", "shutdown"],
                       stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL)
    except:
        pass

    print(">>> CLEANUP COMPLETE. GOODBYE!")
    sys.exit(0)

signal.signal(signal.SIGINT, cleanup_processes)
signal.signal(signal.SIGTERM, cleanup_processes)

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    mail.init_app(app)

    db.init_app(app)
    migrate.init_app(app, db)

    from flask_login import LoginManager
    from models.users import User
    login_manager = LoginManager()
    login_manager.login_view = "auth.login"
    login_manager.init_app(app)

    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))

    # Register Blueprints
    from blueprints.auth.routes import bp as auth_bp
    from blueprints.main.routes import bp as main_bp
    from blueprints.dashboard.routes import bp as dashboard_bp
    from blueprints.users.routes import bp as users_bp
    from blueprints.roles.routes import bp as roles_bp
    from blueprints.permissions.routes import bp as permissions_bp
    from blueprints.userroles.routes import bp as userroles_bp
    from blueprints.rolepermissions.routes import bp as rolepermissions_bp
    from blueprints.customers.routes import bp as customers_bp
    from blueprints.suppliers.routes import bp as suppliers_bp
    from blueprints.inventory.routes import bp as inventory_bp
    from blueprints.warehouses.routes import bp as warehouses_bp
    from blueprints.notifications.routes import bp as notifications_bp
    from blueprints.logs.routes import bp as logs_bp
    from blueprints.settings.routes import bp as settings_bp
    from blueprints.profile.routes import bp as profile_bp
    from blueprints.behavior.routes import bp as behavior_bp
    from blueprints.session.routes import bp as session_bp
    from blueprints.welcome.routes import bp as welcome_bp
    from blueprints.items.routes import bp as items_bp
    from blueprints.stock.routes import bp as stock_bp
    from blueprints.purchase_orders.routes import bp as purchase_orders_bp
    from blueprints.sales_orders.routes import bp as sales_orders_bp
    from blueprints.expenses.routes import bp as expenses_bp
    from blueprints.global_edit_modal import global_edit_modal_bp

    html_blueprints = [
        auth_bp, main_bp, dashboard_bp, users_bp, roles_bp,
        permissions_bp, userroles_bp, rolepermissions_bp,
        customers_bp, suppliers_bp, inventory_bp, warehouses_bp,
        notifications_bp, logs_bp, settings_bp, profile_bp,
        behavior_bp, session_bp, welcome_bp, items_bp,
        stock_bp, purchase_orders_bp, sales_orders_bp,
        expenses_bp, global_edit_modal_bp,
    ]

    for bp in html_blueprints:
        app.register_blueprint(bp)

    from blueprints.api import api_blueprints
    for api in api_blueprints:
        app.register_blueprint(api)

    return app


# ---------------------------------------------------------
# 🔥 الجزء الأخير — Redis + Worker + Flask فقط (بدون نفق خارجي)
# ---------------------------------------------------------

app = create_app()

if __name__ == "__main__":
    print("\n>>> INITIALIZING SYSTEM SERVICES...")

    print(">>> Starting Redis Server...")
    run_command(["redis-server", "--daemonize", "yes"])
    time.sleep(1)

    print(">>> Seeding Permissions...")
    with app.app_context():
        try:
            from utils.seed_permissions import seed_permissions
            seed_permissions()
        except Exception as e:
            print(f">>> Warning: seed_permissions() failed: {e}")

    print(">>> Launching Behavior Worker...")
    run_command([sys.executable, "workers/behavior_worker.py"], daemon=True)

    print(">>> ALL SYSTEMS GO — FLASK SERVER STARTED")
    try:
        app.run(debug=True, use_reloader=False, host="0.0.0.0", port=5000)
    except Exception as e:
        print(f">>> Flask crashed: {e}")
    finally:
        cleanup_processes()