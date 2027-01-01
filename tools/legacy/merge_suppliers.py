import json

# -----------------------------
# 1) تحميل ملف التجارة الأساسي
# -----------------------------
with open("trade.kg.json", "r", encoding="utf-8") as f:
    data = json.load(f)

# -----------------------------
# 2) إضافة مجموعات الموردين داخل ui.groups
# -----------------------------
supplier_groups = {
    "suppliers": "بيانات الموردين",
    "supplier_profile": "ملف المورد",
    "supplier_evaluation": "تقييم المورد"
}

data["ui"]["groups"].update(supplier_groups)

# -----------------------------
# 3) إضافة supplier_profile داخل الملف
# -----------------------------
data["supplier_profile"] = {
    "fields": [
        {"name": "supplier_code", "label": "كود المورد", "type": "text"},
        {"name": "supplier_rating", "label": "تقييم المورد", "type": "number"},
        {"name": "contact_person", "label": "اسم مسؤول التواصل", "type": "text"},
        {"name": "contact_phone", "label": "هاتف التواصل", "type": "text"},
        {"name": "contact_email", "label": "البريد الإلكتروني", "type": "text"},
        {"name": "payment_terms", "label": "شروط الدفع", "type": "text"},
        {"name": "notes", "label": "ملاحظات", "type": "textarea"}
    ]
}

# -----------------------------
# 4) إضافة قواعد الموردين داخل rules
# -----------------------------
data["rules"]["supplier_rules"] = {
    "required_fields": ["supplier_name", "supplier_country", "supplied_category"],
    "rating_scale": [1, 2, 3, 4, 5],
    "auto_flag_if_late": True
}

# -----------------------------
# 5) كتابة الملف النهائي
# -----------------------------
with open("trade.kg.final.json", "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, indent=2)

print("✔ تم إنشاء الملف النهائي: trade.kg.final.json")