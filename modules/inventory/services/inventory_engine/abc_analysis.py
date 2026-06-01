# abc_analysis.py
# تصنيف الأصناف حسب أهميتها الاقتصادية.

class ABCAnalysisEngine:

    def classify(self, items: list):

        # تجهيز قيمة annual_value حسب نوع البيانات الواردة
        for item in items:

            # 1) إذا كان عنده annual_usage و unit_cost → ABC الحقيقي
            if "annual_usage" in item and "unit_cost" in item:
                usage = item.get("annual_usage") or 0
                cost = item.get("unit_cost") or 0
                item["annual_value"] = usage * cost

            # 2) إذا كان عنده value فقط (من الـ Overview)
            elif "value" in item:
                item["annual_value"] = item.get("value", 0)

            # 3) fallback آمن
            else:
                item["annual_value"] = 0

        # ترتيب العناصر حسب القيمة
        items = sorted(items, key=lambda x: x["annual_value"], reverse=True)

        total_value = sum(i["annual_value"] for i in items) or 1  # منع القسمة على صفر

        # حساب النسبة التراكمية وتحديد الفئة
        cumulative = 0
        for item in items:
            cumulative += item["annual_value"]
            percentage = (cumulative / total_value) * 100

            if percentage <= 80:
                item["class"] = "A"
            elif percentage <= 95:
                item["class"] = "B"
            else:
                item["class"] = "C"

            item["cumulative_percentage"] = round(percentage, 2)

        return items