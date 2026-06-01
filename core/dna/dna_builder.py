# core/dna/dna_builder.py

def build_dna(sector: str, sub_sectors: list, kg: dict, mode: str = "customer"):
    """
    يبني DNA النهائي اعتماداً على:
    - القطاع
    - sub_sectors المستخرجة
    - ملف KG (عميل أو مورد)
    """

    if not kg:
        return _empty_dna()

    # ------------------------------------------------------------
    # 1) بناء DNA للعميل
    # ------------------------------------------------------------
    if mode == "customer":
        customer_fields = []
        for f in kg.get("fields", []):
            if f.get("group") in ("sales",):
                customer_fields.append(f["name"])

        dna = {
            "sector": sector,
            "sub_sectors": sub_sectors,

            "customers": {
                "types": ["individuals", "companies", "shops"],
                "fields": customer_fields,
            },

            "vendors": {
                "types": [],
                "fields": [],
                "ui_profile": {},
                "full_fields": []
            },

            "ui": kg.get("ui", {}),
            "reports": kg.get("reports", {}),
            "workflows": kg.get("workflows", {}),
            "rules": kg.get("rules", {}),
        }

        return dna

    # ------------------------------------------------------------
    # 2) بناء DNA للمورد
    # ------------------------------------------------------------
    if mode == "supplier":
        supplier_fields_sector = kg.get("supplier_fields", [])
        supplier_profile = kg.get("supplier_profile", {}).get("fields", [])
        supplier_ui = kg.get("supplier_profile", {}).get("ui", {})

        merged_supplier_fields = supplier_fields_sector + supplier_profile

        dna = {
            "sector": sector,
            "sub_sectors": sub_sectors,

            "customers": {
                "types": [],
                "fields": [],
            },

            "vendors": {
                "types": ["suppliers"],
                "fields": [f["name"] for f in merged_supplier_fields],
                "ui_profile": supplier_ui,
                "full_fields": merged_supplier_fields
            },

            "ui": kg.get("ui", {}),
            "reports": kg.get("reports", {}),
            "workflows": kg.get("workflows", {}),
            "rules": kg.get("rules", {}),
        }

        return dna

    return _empty_dna()


# ------------------------------------------------------------
# DNA فارغ
# ------------------------------------------------------------
def _empty_dna():
    return {
        "sector": None,
        "sub_sectors": [],
        "customers": {"types": [], "fields": []},
        "vendors": {"types": [], "fields": [], "ui_profile": {}, "full_fields": []},
        "ui": {},
        "reports": {},
        "workflows": {},
        "rules": {},
    }