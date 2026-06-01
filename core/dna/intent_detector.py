# core/dna/intent_detector.py

class IntentDetector:

    def __init__(self):
        # ممكن لاحقاً نضيف قواميس جاهزة هون
        pass

    def detect(self, description: str) -> str:
        """
        يحلل وصف النشاط ويحدد القطاع المناسب بناءً على نية النشاط
        وليس بناءً على الكلمات المفتاحية فقط.
        """

        text = description.strip().lower()

        # -----------------------------
        # 1) قطاعات واضحة جداً (Direct Rules)
        # -----------------------------

        if any(w in text for w in ["مطعم", "وجبات", "طعام", "فود", "كافيه"]):
            return "restaurant"

        if any(w in text for w in ["صيدلية", "دواء", "pharmacy"]):
            return "pharmacy"

        if any(w in text for w in ["عيادة", "مركز طبي", "مستشفى", "تحاليل", "مختبر"]):
            return "healthcare"

        if any(w in text for w in ["مزرعة", "محاصيل", "زراعة", "دواجن", "أبقار", "أغنام"]):
            return "agriculture"

        if any(w in text for w in ["مقاولات", "إنشاءات", "بناء", "مقاول"]):
            return "construction"

        if any(w in text for w in ["معمل", "مصنع", "تصنيع", "إنتاج"]):
            return "manufacturing"

        if any(w in text for w in ["شحن", "نقل", "توصيل", "لوجستي", "تخزين"]):
            return "logistics"

        if any(w in text for w in ["استيراد", "تصدير", "استيراد وتصدير"]):
            return "trade"

        if any(w in text for w in ["فندق", "ضيافة", "منتجع"]):
            return "hospitality"

        if any(w in text for w in ["مدرسة", "تعليم", "تدريب", "أكاديمية"]):
            return "education"

        if any(w in text for w in ["محاماة", "محامي", "استشارات", "هندسي", "مكتب هندسي"]):
            return "professional"

        if any(w in text for w in ["عقار", "عقارات", "سمسار", "وساطة عقارية"]):
            return "real_estate"

        if any(w in text for w in ["رياضة", "نادي", "لياقة", "gym"]):
            return "sports"

        if any(w in text for w in ["برمجة", "تطوير", "سوفتوير", "تطبيقات"]):
            return "tech"

        if any(w in text for w in ["اتصالات", "شبكات", "إنترنت"]):
            return "telecom"

        if any(w in text for w in ["سياحة", "سفر", "رحلات"]):
            return "tourism"

        if any(w in text for w in ["إعلام", "صحافة", "إنتاج محتوى"]):
            return "media"

        if any(w in text for w in ["مالية", "محاسبة", "استثمار"]):
            return "finance"

        if any(w in text for w in ["تأمين", "وثائق", "مطالبات"]):
            return "insurance"

        if any(w in text for w in ["منظمة", "جمعية", "غير ربحي"]):
            return "nonprofit"

        if any(w in text for w in ["تعدين", "محجر", "مناجم"]):
            return "mining"

        if any(w in text for w in ["تبريد", "cold storage", "ثلاجات"]):
            return "cold_storage"

        if any(w in text for w in ["مجتمع", "community", "جمعية أهلية"]):
            return "community"

        if any(w in text for w in ["معدات طبية", "أجهزة طبية"]):
            return "medical"

        # -----------------------------
        # 2) تجارة أصناف متعددة → Retail
        # -----------------------------
        if any(w in text for w in ["محل", "متجر", "سوبرماركت", "ميني ماركت", "بيع كل شي"]):
            return "retail"

        # -----------------------------
        # 3) تجارة صنف واحد → حسب الصنف
        # -----------------------------
        if any(w in text for w in ["موبايل", "جوال", "موبايلات"]):
            return "electronics"

        if "عطور" in text:
            return "beauty"

        if "إكسسوارات" in text:
            return "retail"

        if any(w in text for w in ["أجهزة كهربائية", "الكترونيات"]):
            return "electronics"
# -----------------------------
        # NEW: قطاع فلاتر المياه
        # -----------------------------
        if any(w in text for w in [
            "فلتر", "فلاتر", "مياه", "تنقية", "ro",
            "شمعات", "مضخة", "خزان", "tds",
            "فحص الفلتر", "تبديل الشمعات", "صيانة فلتر"
        ]):
            return "water_filters"
        # -----------------------------
        # 4) fallback
        # -----------------------------
        return "services"