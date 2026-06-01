from modules.customers.models.customers_model import Customer
from modules.items.models.items_model import Item
from modules.inventory.models.inventory_model import InventoryItem


# ============================
#   إحصائيات الصفحة الرئيسية
# ============================
def get_dashboard_stats():
    customers_count = Customer.query.count()
    items_count = Item.query.count()
    low_stock_count = InventoryItem.query.filter(
        InventoryItem.min_quantity != None
    ).count()

    # بيانات ثابتة (يمكن جعلها ديناميكية لاحقًا)
    usd_rate = 11059
    last_activity = "لم يتم تسجيل نشاط بعد"
    quote = "النجاح ليس ضربة حظ، بل نتيجة عمل مستمر وصبر طويل."

    tips = [
        "راجع مخزونك يوميًا لتجنب النقص المفاجئ.",
        "استخدم التصنيفات لتنظيم العناصر بشكل أفضل.",
        "سجّل كل حركة مالية فور حدوثها.",
    ]

    return {
        "customers_count": customers_count,
        "items_count": items_count,
        "low_stock_count": low_stock_count,
        "usd_rate": usd_rate,
        "last_activity": last_activity,
        "quote": quote,
        "tips": tips,
    }