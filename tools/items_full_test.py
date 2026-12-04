import requests
import time
import sqlite3
import os

# ============================================================
# الإعدادات
# ============================================================

BASE = "http://127.0.0.1:5000"
API = f"{BASE}/items/api"

DB_PATH = "/storage/emulated/0/Documents/erp-system/instance/dev.db"

session = requests.Session()
results = []
timings = {}

# Thresholds (بالثواني)
THRESHOLDS = {
    "Bulk Create": 10,
    "Bulk Delete": 10,
    "Stress Create 1000": 25,
    "Stress Fullview 1000": 25,
}


# ============================================================
# أداة تسجيل نتائج الاختبار
# ============================================================

def test(name, func):
    start = time.time()
    try:
        func()
        duration = time.time() - start

        # فحص الـ threshold إذا موجود
        if name in THRESHOLDS and duration > THRESHOLDS[name]:
            results.append((name, False))
            print(f"❌ {name} — تجاوز الزمن المسموح: {duration:.4f} sec (الحد {THRESHOLDS[name]} sec)")
        else:
            results.append((name, True))
            print(f"✔ {name} ({duration:.4f} sec)")
    except Exception as e:
        duration = time.time() - start
        results.append((name, False))
        print(f"❌ {name} — {e} ({duration:.4f} sec)")

    timings[name] = duration


# ============================================================
# 0) تفريغ قاعدة البيانات
# ============================================================

def clear_database():
    if not os.path.exists(DB_PATH):
        raise Exception(f"Database not found at: {DB_PATH}")

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    try:
        cur.execute("DELETE FROM items;")
    except Exception:
        print("⚠ جدول items غير موجود")

    try:
        cur.execute("DELETE FROM pending_item_deletion;")
    except Exception:
        print("⚠ جدول pending_item_deletion غير موجود — يتم تجاهله")

    conn.commit()

    try:
        cur.execute("VACUUM;")
        conn.commit()
    except Exception:
        pass

    conn.close()


# ============================================================
# 1) تسجيل الدخول
# ============================================================

def login():
    r = session.post(f"{BASE}/auth/login", data={
        "identifier": "عبد",
        "password": "0000"
    }, allow_redirects=False)

    if r.status_code not in (200, 302):
        raise Exception("Login failed")


# ============================================================
# 2) إنشاء عنصر اختبار
# ============================================================

TEST_ID = None
TEST_NAME = f"TestItem_{int(time.time())}"


def create_item():
    global TEST_ID
    r = session.post(f"{API}/create", json={
        "name": TEST_NAME,
        "code": "TESTCODE"
    }).json()

    if r.get("status") != "success":
        raise Exception("Create failed")

    TEST_ID = r["item"]


# ============================================================
# 3) GET
# ============================================================

def get_item():
    r = session.get(f"{API}/get/{TEST_ID}").json()
    if r.get("status") != "success":
        raise Exception("Get failed")


# ============================================================
# 4) UPDATE
# ============================================================

def update_item():
    r = session.put(f"{API}/update/{TEST_ID}", json={
        "name": TEST_NAME + "_UPDATED"
    }).json()

    if r.get("status") != "success":
        raise Exception("Update failed")


# ============================================================
# 5) SEARCH PAGINATED
# ============================================================

def search_paginated():
    r = session.get(f"{API}/search_paginated", params={
        "q": TEST_NAME[:4],
        "page": 1,
        "page_size": 20
    }).json()

    if r.get("status") != "success":
        raise Exception("Search failed")


# ============================================================
# 6) SHOW ALL PAGINATED
# ============================================================

def show_all():
    r = session.get(f"{API}/show_all_paginated", params={
        "page": 1,
        "page_size": 20
    }).json()

    if r.get("status") != "success":
        raise Exception("Show all failed")


# ============================================================
# 7) KPI
# ============================================================

def kpi():
    r = session.get(f"{API}/kpi/items").json()
    if r.get("status") != "success":
        raise Exception("KPI failed")


# ============================================================
# 8) FULLVIEW
# ============================================================

def fullview():
    r = session.get(f"{API}/full/{TEST_ID}").json()
    if not r.get("ok"):
        raise Exception("Fullview failed")


# ============================================================
# 9) DUPLICATE CHECK
# ============================================================

def duplicate_check():
    r = session.get(f"{API}/check_duplicate", params={
        "name": TEST_NAME
    }).json()

    if r.get("status") != "success":
        raise Exception("Duplicate check failed")


# ============================================================
# 10) AUTOCOMPLETE
# ============================================================

def autocomplete():
    r = session.get(f"{API}/autocomplete", params={
        "q": TEST_NAME[:2]
    }).json()

    if r.get("status") != "success":
        raise Exception("Autocomplete failed")


# ============================================================
# 11) NORMALIZED SEARCH
# ============================================================

def normalized():
    r = session.get(f"{API}/normalized_search", params={
        "q": TEST_NAME[:2]
    }).json()

    if r.get("status") != "success":
        raise Exception("Normalized search failed")


# ============================================================
# 12) DELETE
# ============================================================

def delete_item():
    r = session.delete(f"{API}/delete/{TEST_ID}").json()
    if r.get("status") != "success":
        raise Exception("Delete failed")


# ============================================================
# 13) BULK CREATE
# ============================================================

def bulk_create():
    for i in range(30):
        name = f"BulkItem_{i}_{int(time.time())}"
        r = session.post(f"{API}/create", json={
            "name": name,
            "code": f"BC{i}"
        }).json()

        if r.get("status") != "success":
            raise Exception(f"Bulk create failed at item {i}")


# ============================================================
# 14) BULK DELETE
# ============================================================

def bulk_delete():
    r = session.get(f"{API}/show_all_paginated", params={
        "page": 1,
        "page_size": 500
    }).json()

    for item in r.get("items", []):
        session.delete(f"{API}/delete/{item['id']}")


# ============================================================
# 15) STRESS: CREATE 1000 ITEMS
# ============================================================

STRESS_IDS = []


def stress_create_1000():
    global STRESS_IDS
    STRESS_IDS = []

    for i in range(1000):
        name = f"StressItem_{i}_{int(time.time())}"
        r = session.post(f"{API}/create", json={
            "name": name,
            "code": f"ST{i}"
        }).json()

        if r.get("status") != "success":
            raise Exception(f"Stress create failed at item {i}")

        STRESS_IDS.append(r["item"])


# ============================================================
# 16) STRESS: FULLVIEW 1000 ITEMS
# ============================================================

def stress_fullview_1000():
    if not STRESS_IDS:
        raise Exception("No stress IDs available")

    for item_id in STRESS_IDS:
        r = session.get(f"{API}/full/{item_id}").json()
        if not r.get("ok"):
            raise Exception(f"Stress fullview failed at item {item_id}")


# ============================================================
# RUN
# ============================================================

print("\n==============================")
print("🧨 تفريغ قاعدة البيانات")
print("==============================")
test("Clear Database", clear_database)

print("\n==============================")
print("🔐 تسجيل الدخول")
print("==============================")
test("Login", login)

print("\n==============================")
print("🧪 اختبارات الوظائف الأساسية")
print("==============================")

test("Create Item", create_item)
test("Get Item", get_item)
test("Update Item", update_item)
test("Search Paginated", search_paginated)
test("Show All Paginated", show_all)
test("KPI", kpi)
test("Fullview", fullview)
test("Duplicate Check", duplicate_check)
test("Autocomplete", autocomplete)
test("Normalized Search", normalized)
test("Delete Item", delete_item)

print("\n==============================")
print("🧪 اختبارات Bulk")
print("==============================")

test("Bulk Create", bulk_create)
test("Bulk Delete", bulk_delete)

print("\n==============================")
print("🌪 اختبارات Stress (إعصار)")
print("==============================")

test("Stress Create 1000", stress_create_1000)
test("Stress Fullview 1000", stress_fullview_1000)

# ============================================================
# REPORT
# ============================================================

print("\n==============================")
print("📊 ITEMS MODULE TEST REPORT")
print("==============================")

passed = sum(1 for _, ok in results if ok)
failed = sum(1 for _, ok in results if not ok)

for name, ok in results:
    print(f"{'✔' if ok else '❌'} {name}")

print("\n==============================")
print(f"✔ Passed: {passed}")
print(f"❌ Failed: {failed}")
print("==============================")

print("\n==============================")
print("⏱ PERFORMANCE")
print("==============================")

slowest = max(timings, key=timings.get)
fastest = min(timings, key=timings.get)

for name, t in timings.items():
    print(f"{name}: {t:.4f} sec")

print("\nأبطأ اختبار:", slowest, f"{timings[slowest]:.4f} sec")
print("أسرع اختبار:", fastest, f"{timings[fastest]:.4f} sec")
print("==============================\n")