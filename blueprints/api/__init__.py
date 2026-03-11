from flask import Blueprint

# استيراد جميع الـ API Blueprints
from .auth_api import bp as auth_api
from .customers_api import bp as customers_api   # ← مفقودة عندك
from .purchase_orders_api import bp as purchase_orders_api
from .sales_orders_api import bp as sales_orders_api
from .suppliers_api import bp as suppliers_api
from .warehouses_api import bp as warehouses_api
from .users_api import bp as users_api
from .userroles_api import bp as userroles_api
from .rolepermissions_api import bp as rolepermissions_api
from .settings_api import bp as settings_api
from .session_api import bp as session_api
from .stock_api import bp as stock_api
from .welcome_api import bp as welcome_api
from .roles_api import bp as roles_api
from .behavior_api import bp as behavior_api

# قائمة جاهزة للتسجيل في app.py
api_blueprints = [
    auth_api,
    customers_api,          # ← لازم يكون هون
    purchase_orders_api,
    sales_orders_api,
    suppliers_api,
    warehouses_api,
    users_api,
    userroles_api,
    rolepermissions_api,
    settings_api,
    session_api,
    stock_api,
    welcome_api,
    roles_api,
    behavior_api,
]