from extensions import db

# فقط استورد الموديلات بدون أي شيء إضافي
from .users import User
from .roles import Role
from .permissions import Permission
from .userroles import UserRole
from .rolepermissions import RolePermission
from .customers import Customer
from .suppliers import Supplier
from .warehouses import Warehouse
from .inventory import InventoryItem
from .items import Item
from .logs import Log
from .notifications import Notification
from .settings import Setting
from .transaction import Transaction
from .user_behavior import UserBehavior

# ✔ StockMovement من ملفه الصحيح
from .stock_movement import StockMovement

# ✔ StockTransfer فقط من stock_transfer
from .stock_transfer import StockTransfer

from .files import CustomerFile

# ✔ موديلات الشراء
from .purchase_orders import PurchaseOrder, PurchaseOrderItem

# ✔ موديلات البيع (كانت ناقصة)
from .sales_orders import SalesOrder, SalesOrderItem

# ✔ موديل المصروف (كان ناقص)
from .expenses import Expense

# ✔ إضافة موديل المعاملات المالية الجديد (اسم الملف كان خطأ)
from .financial_transaction import FinancialTransaction