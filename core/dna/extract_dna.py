from core.dna.classifier import Classifier
from core.dna.dna_builder import build_dna
from core.knowledge_engine.loader import load_sector_kg, SECTOR_INDEX
from core.profiles.ui_profile import AIFieldRouter
import pprint


def normalize(text):
    rep = {"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه", "ؤ": "و", "ئ": "ي"}
    text = text.lower()
    for s, t in rep.items():
        text = text.replace(s, t)
    return text


def smart_sector_validation(description, detected_sector):
    """
    طبقة تدقيق ذكية:
    - تقارن الوصف مع كل القطاعات
    - تشوف أي KG أقرب للوصف
    - إذا قطاع آخر أقرب → نصلّح القطاع
    """

    desc = normalize(description)
    words = desc.split()

    best_sector = detected_sector
    best_hits = 0

    for sector_code in SECTOR_INDEX.keys():
        kg = load_sector_kg(sector_code, mode="customer")
        if not kg:
            continue

        text_blob = ""

        # sub_sectors
        for s in kg.get("sub_sectors", []):
            text_blob += " " + normalize(s.get("label", ""))
            text_blob += " " + normalize(s.get("label_ar", ""))

        # fields
        for f in kg.get("fields", []):
            text_blob += " " + normalize(f.get("label", ""))
            text_blob += " " + normalize(f.get("label_ar", ""))

        # ui groups
        for k, v in kg.get("ui", {}).get("groups", {}).items():
            text_blob += " " + normalize(v)

        hits = sum(1 for w in words if w in text_blob)

        if hits > best_hits:
            best_hits = hits
            best_sector = sector_code

    return best_sector


def extract_dna(description: str, mode="customer"):
    """
    mode = customer / supplier
    """

    # 1) صنّف القطاع + sub_sectors
    clf = Classifier(mode=mode)
    result = clf.classify(description)

    detected_sector = result["sector"]

    if not detected_sector:
        dna = {
            "sector": None,
            "sub_sectors": [],
            "customers": {"types": [], "fields": []},
            "vendors": {"types": [], "fields": [], "ui_profile": {}, "full_fields": []},
            "ui": {},
            "reports": {},
            "workflows": {},
            "rules": {},
            "profile_fields": {},
            "operational_fields": {},
        }

        print("\n================ EXTRACT_DNA (SMART) ================")
        print("DESCRIPTION:", description)
        print("=====================================================")
        print("DETECTED SECTOR: None")
        print("================ FINAL DNA (SMART) ==================")
        pprint.pprint(dna, width=120)
        print("=====================================================\n")

        return dna

    # 2) طبقة التدقيق الذكية
    final_sector = smart_sector_validation(description, detected_sector)

    # 3) حمّل KG الصحيح حسب الـ mode
    kg = load_sector_kg(final_sector, mode=mode) or {}

    # 4) sub_sectors الصحيحة من KG الجديد
    sub_sectors = [s["value"] for s in kg.get("sub_sectors", [])]

    # 5) ابنِ DNA الأساسي
    dna = build_dna(final_sector, sub_sectors, kg, mode=mode) or {}

    # 6) بناء full_fields من KG (مضمون)
    full_fields = dna.get("full_fields") or {}

    # إذا full_fields فاضي أو مش موجود، نعبيه من kg["fields"]
    if not full_fields:
        for f in kg.get("fields", []):
            name = f.get("name")
            if not name:
                continue
            full_fields[name] = f

    dna["full_fields"] = full_fields

    # 7) مرّر الحقول عبر AI Field Router
    routed = AIFieldRouter.route(full_fields)

    dna["profile_fields"] = routed.get("profile", {})
    dna["operational_fields"] = routed.get("operations", {})

    # 8) طباعة واضحة
    print("\n================ EXTRACT_DNA (SMART) ================")
    print("DESCRIPTION:", description)
    print("=====================================================")
    print("DETECTED SECTOR:", detected_sector)
    print("AFTER VALIDATION:", final_sector)
    print("📌 LOADING KG FROM:", f"core/knowledge_engine/{'suppliers_sectors' if mode=='supplier' else 'sectors'}/{final_sector}.kg.json")
    print("PROFILE FIELDS COUNT:", len(dna.get("profile_fields", {})))
    print("OPERATIONS FIELDS COUNT:", len(dna.get("operational_fields", {})))
    print("================ FINAL DNA (SMART) ==================")
    pprint.pprint(dna, width=120)
    print("=====================================================\n")

    return dna
    
    