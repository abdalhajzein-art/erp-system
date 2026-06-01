# core/dna/classifier.py

from core.dna.intent_detector import IntentDetector
from core.knowledge_engine.loader import load_sector_kg

class Classifier:

    def __init__(self, mode="customer"):
        self.intent = IntentDetector()
        self.mode = mode  # صار ما له داعي، بس ممكن نخليه إذا بدك تحفظ القيمة

    def classify(self, description: str):

        # 1) تحديد القطاع
        sector = self.intent.detect(description)

        if not sector:
            return {
                "sector": None,
                "sub_sectors": [],
                "reason": "intent_detector_no_match"
            }

        # 2) تحميل KG (بدون mode)
        kg = load_sector_kg(sector)

        if not kg:
            return {
                "sector": sector,
                "sub_sectors": [],
                "reason": "kg_not_found"
            }

        # 3) sub_sectors جاهزة من KG
        sub_sectors = [s["value"] for s in kg.get("sub_sectors", [])]

        return {
            "sector": sector,
            "sub_sectors": sub_sectors,
            "reason": "intent_detector_match"
        }