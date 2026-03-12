import sys
import os
from flask import Flask
from config import Config
from extensions import db, migrate
from flask_mail import Mail

sys.dont_write_bytecode = True

mail = Mail()

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    # -------------------------
    # DEBUG PRINTS (آمنة)
    # -------------------------
    print("DEBUG_DATABASE_URL =", os.getenv("DATABASE_URL"))
    print("DEBUG_SQLALCHEMY_DATABASE_URI =", os.getenv("SQLALCHEMY_DATABASE_URI"))
    print("DEBUG_INTERNAL =", os.getenv("DATABASE_URL_INTERNAL"))

    # Extensions
    db.init_app(app)
    migrate.init_app(app, db)
    mail.init_app(app)

    # تحميل كل الموديلات
    import models

    # Login Manager
    from flask_login import LoginManager
    from models.users import User
    login_manager = LoginManager()
    login_manager.login_view = "auth.login"
    login_manager.init_app(app)

    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))

    # Blueprints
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


app = create_app()

if __name__ == "__main__":
    # ⭐ Debug Mode يعتمد على Environment Variable فقط
    debug_mode = os.getenv("FLASK_DEBUG") == "1"

    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 5000)),
        debug=debug_mode
    )