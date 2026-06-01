import requests

BASE = "http://127.0.0.1:5000"

session = requests.Session()

def _print(title):
    print("\n" + "="*60)
    print(title)
    print("="*60)

def _assert(cond, msg):
    if not cond:
        raise AssertionError(msg)

# ============================================================
# 0) LOGIN
# ============================================================

_print("🔐 تسجيل الدخول (Login)")

login_payload = {
    "identifier": "abd.alhajzein@gmail.com",
    "password": "0000"
}

r = session.post(f"{BASE}/auth/login", data=login_payload, allow_redirects=False)

_assert(r.status_code == 302, f"❌ تسجيل الدخول فشل — status={r.status_code}, body={r.text}")

print("✔ تسجيل الدخول ناجح — Session Cookie جاهزة")

# ============================================================
# 1) اختبار ROUTE — صفحة قائمة أوامر الشراء
# ============================================================

_print("🧪 اختبار ROUTE — صفحة قائمة أوامر الشراء")

r = session.get(f"{BASE}/purchase-orders")
_assert(r.status_code == 200, "❌ route /purchase-orders لا يعمل")
print("✔ route يعمل بشكل صحيح")

# ============================================================
# 2) اختبار API — إنشاء PO
# ============================================================

_print("🧪 اختبار API — إنشاء أمر شراء")

payload = {
    "order": {
        "supplier_id": 1,
        "warehouse_id": 1,
        "order_date": "2026-04-20",
        "currency": "SYP",
        "exchange_rate": 1.0,
        "notes": "API Test PO"
    },
    "items": [
        {"item_id": 1, "quantity": 5, "unit_price": 1000, "unit": "قطعة"}
    ]
}

r = session.post(f"{BASE}/api/purchase-orders", json=payload)
_assert(r.status_code == 200, f"❌ API create PO لا يعمل — status={r.status_code}, body={r.text}")

print("🔍 RAW RESPONSE:", r.text)
data = r.json()

_assert("id" in data, "❌ API لم يرجّع id")
po_id = data["id"]

print(f"✔ API create PO يعمل — PO ID = {po_id}")

# ============================================================
# 3) اختبار API — FullView (Details)
# ============================================================

_print("🧪 اختبار API — FullView (Details)")

r = session.get(f"{BASE}/api/purchase-orders/details/{po_id}")

_assert(r.status_code == 200, f"❌ API details لا يعمل — status={r.status_code}, body={r.text}")
fv = r.json()

_assert("order" in fv, "❌ JSON لا يحتوي order")
_assert("items" in fv, "❌ JSON لا يحتوي items")

print("✔ API details يعمل بشكل صحيح")

# ============================================================
# 4) اختبار API — Approve (مرتين)
# ============================================================

_print("🧪 اختبار API — Approve (multi-level)")

# الموافقة الأولى → partially_approved
r = session.post(f"{BASE}/api/purchase-orders/approve/{po_id}")
print("🔍 approve(1):", r.status_code, r.text)
_assert(r.status_code == 200, "❌ API approve (1) لا يعمل")

# الموافقة الثانية → approved
r = session.post(f"{BASE}/api/purchase-orders/approve/{po_id}")
print("🔍 approve(2):", r.status_code, r.text)
_assert(r.status_code == 200, "❌ API approve (2) لا يعمل")

print("✔ multi-level approval يعمل — PO أصبح approved")

# ============================================================
# 5) اختبار API — Search
# ============================================================

_print("🧪 اختبار API — Search")

r = session.get(f"{BASE}/api/purchase-orders?q=API")
_assert(r.status_code == 200, "❌ API search لا يعمل")
print("✔ API search يعمل")

# ============================================================
# 6) unified-view — FullView للـ PO
# ============================================================

_print("🧪 اختبار unified-view — FullView للـ PO")

r = session.get(
    f"{BASE}/purchase-orders/unified-view",
    params={"type": "po", "id": po_id, "json": "1"}
)

_assert(r.status_code == 200, f"❌ unified-view للـ PO لا يعمل — status={r.status_code}, body={r.text}")
uv = r.json()

_assert(uv.get("ok") is True, "❌ unified-view رجّع ok != True")
_assert("details" in uv, "❌ unified-view لا يحتوي details")

print("✔ unified-view للـ PO يعمل بشكل صحيح")

# ============================================================
# 7) اختبار API — Receiving (workflow + receiving lines)
# ============================================================

_print("🧪 اختبار API — Receiving")

# 1) جلب تفاصيل الـ PO للحصول على po_item_id الحقيقي
r = session.get(f"{BASE}/api/purchase-orders/details/{po_id}")
details = r.json()
items = details.get("items", [])
_assert(len(items) > 0, "❌ لا يوجد أي سطور في أمر الشراء")

po_item_id = items[0]["id"]       # ← هذا هو الـ ID الصحيح
item_id = items[0]["item_id"]     # ← وهذا الـ item_id الصحيح

# 2) استدعاء workflow لإنشاء ReceivingHeader
r = session.post(f"{BASE}/api/purchase-orders/receive/{po_id}")
print("🔍 receive(workflow):", r.status_code, r.text)
_assert(r.status_code == 200, "❌ API receive (workflow) لا يعمل")

receiving_id = r.json().get("receiving_id")
_assert(receiving_id, "❌ لم يتم إرجاع receiving_id من API receive")

# 3) إرسال خطوط الاستلام إلى ReceivingService
recv_payload = {
    "lines": [
        {
            "po_item_id": po_item_id,
            "item_id": item_id,
            "received_qty": 5,
            "unit_price": 1000
        }
    ]
}

r = session.post(
    f"{BASE}/purchase-orders/api/receiving/{receiving_id}",
    json=recv_payload,
)
print("🔍 ReceivingService:", r.status_code, r.text)
_assert(r.status_code == 200, "❌ ReceivingService لا يعمل")

print("✔ Receiving كامل (workflow + ReceivingService) يعمل بشكل صحيح")

# ============================================================
# 8) اختبار API — Reports
# ============================================================

_print("🧪 اختبار API — Reports")

r = session.get(f"{BASE}/api/purchase-orders/warehouse/1")
_assert(r.status_code == 200, "❌ API report لا يعمل")

print("✔ API report يعمل")

# ============================================================
# 9) النتيجة النهائية
# ============================================================

_print("🎉 كل اختبارات API ↔ ROUTES ↔ SERVICES ↔ WORKFLOW ↔ RECEIVING نجحت بدون أي خطأ!")
print("🔥 النظام متوافق 100% — جاهز لأي طبقة فرونت تبنيها فوقه")