from typing import Dict, Any
from core.knowledge_engine.expander import KnowledgeExpander
from core.knowledge_engine.loader import load_sector_kg

from core.profiles.customer_profile import build_customer_profile
from core.profiles.supplier_profile import build_supplier_profile
from core.profiles.item_profile import build_item_profile
from core.profiles.ui_profile import build_ui_profiles


def generate_profiles(dna: Dict[str, Any]) -> Dict[str, Any]:

    print("🔥 GENERATOR CALLED — FINAL FIXED VERSION ACTIVE")

    sector = dna.get("sector")
    sub_sectors = dna.get("sub_sectors", [])

    # ------------------------------------------------------------
    # 1) تحميل الـ KG الحقيقي
    # ------------------------------------------------------------
    kg = load_sector_kg(sector)

    # ------------------------------------------------------------
    # 2) توسيع الـ KG باستخدام expander الجديد
    # ------------------------------------------------------------
    expander = KnowledgeExpander()
    expanded = expander.expand(kg=kg, dna=dna)

    print("📌 EXPANDED KEYS:", list(expanded.keys()))

    # ------------------------------------------------------------
    # 3) بناء البروفايلات الأساسية
    # ------------------------------------------------------------
    customer_profile = build_customer_profile(dna, expanded)
    supplier_profile = build_supplier_profile(dna, expanded)
    item_profile = build_item_profile(dna, expanded)

    # ------------------------------------------------------------
    # 4) UI Profiles (عميل فقط)
    # ------------------------------------------------------------
    ui_profiles = build_ui_profiles(
        dna=dna,
        expanded=expanded,
        customer_profile=customer_profile,
        supplier_profile=supplier_profile,
        item_profile=item_profile
    )

    # ------------------------------------------------------------
    # 5) تجميع النتيجة النهائية — الآن كاملة
    # ------------------------------------------------------------
    return {
        # --------------------------------------------------------
        # البروفايلات الأساسية
        # --------------------------------------------------------
        "customer_profile": customer_profile,
        "supplier_profile": supplier_profile,
        "item_profile": item_profile,

        # --------------------------------------------------------
        # UI Profiles
        # --------------------------------------------------------
        "customer_ui_profile": ui_profiles.get("customer_ui_profile", []),
        "supplier_ui_profile": [],
        "item_ui_profile": ui_profiles.get("item_ui_profile", []),

        # --------------------------------------------------------
        # Service Profiles (لـ ServiceModal)
        # --------------------------------------------------------
        "service_profile": expanded.get("service_profile", {}),
        "service_ui_profile": expanded.get("service_ui_profile", []),

        # --------------------------------------------------------
        # Sales Profiles (لـ SOAddModal)
        # --------------------------------------------------------
        "sales_profile": expanded.get("sales_profile", {}),
        "sales_ui_profile": expanded.get("sales_ui_profile", []),

        # --------------------------------------------------------
        # Operations Profiles (SOAddModal → dynamic_ops)
        # --------------------------------------------------------
        "operations_profile": expanded.get("operations_profile", {}),
        "operations_ui_profile": expanded.get("operations_ui_profile", []),

        # --------------------------------------------------------
        # Reports + Workflows
        # --------------------------------------------------------
        "reports_profile": expanded.get("reports_profile", {}),
        "workflows": expanded.get("workflows", {}),

        # --------------------------------------------------------
        # Merged sectors
        # --------------------------------------------------------
        "merged_sectors": expanded.get("merged_sectors", [])
    }