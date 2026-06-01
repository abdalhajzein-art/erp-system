from typing import Dict, Any, List


class KnowledgeExpander:
    """
    Expands a single KG into clean, separated UI-ready profiles:
    - profile (general)
    - service
    - sales
    - operations
    """

    # ------------------------------------------------------------
    # GROUP DETECTORS
    # ------------------------------------------------------------
    def _detect_profile_groups(self, kg: dict):
        return ["general"]

    def _detect_payment_groups(self, kg: dict):
        return ["payment"]

    def _detect_sales_groups(self, kg: dict):
        return ["sales"]

    def _detect_service_groups(self, kg: dict):
        """
        Service groups = كل مجموعات الصيانة/الخدمات/الزيارة/المريض/التشخيص
        أي مجموعة ليست:
        - general
        - payment
        - sales
        تعتبر خدمة
        """
        ui = kg.get("ui", {})
        groups = ui.get("groups", {})

        excluded = {"general", "payment", "sales"}

        return [g for g in groups.keys() if g not in excluded]

    def _detect_operations_groups(self, kg: dict):
        """
        العمليات التشغيلية = الحقول التي يجب أن تظهر في أمر البيع
        عادةً:
        - logistics
        - transport
        - warehouse
        - delivery
        - customs
        - shipping
        - meta (اختياري)
        """
        ops = []
        ui = kg.get("ui", {})
        groups = ui.get("groups", {})

        ops_keywords = [
            "logistics", "transport", "warehouse", "delivery",
            "shipping", "customs", "ops", "operation"
        ]

        for g in groups.keys():
            if any(k in g for k in ops_keywords):
                ops.append(g)

        return list(ops)

    # ------------------------------------------------------------
    # NORMALIZATION
    # ------------------------------------------------------------
    def _normalize_fields(self, fields: list, kg: dict):
        normalized = []
        group_labels = kg.get("ui", {}).get("group_labels", {})

        for f in fields:
            if isinstance(f, str):
                g = "general"
                normalized.append({
                    "name": f,
                    "label": f,
                    "type": "text",
                    "group": g,
                    "group_label": group_labels.get(g, g)
                })
                continue

            if isinstance(f, dict):
                if "name" not in f:
                    continue

                f = dict(f)

                if "label" not in f:
                    f["label"] = f["name"]

                if "type" not in f:
                    f["type"] = "text"

                g = f.get("group", "general")
                f["group"] = g
                f["group_label"] = f.get("group_label") or group_labels.get(g, g)

                normalized.append(f)

        return normalized

    # ------------------------------------------------------------
    # GROUPING
    # ------------------------------------------------------------
    def _group_fields(self, fields: List[Dict[str, Any]], kg: Dict[str, Any]):
        groups = {}
        ui = kg.get("ui", {})
        group_labels_map = ui.get("group_labels", {})
        group_names_map = ui.get("groups", {})

        for f in fields:
            if not isinstance(f, dict):
                continue

            group = f.get("group", "general")

            group_label = (
                f.get("group_label")
                or group_labels_map.get(group)
                or group_names_map.get(group)
                or group
            )

            if group not in groups:
                groups[group] = {
                    "group": group,
                    "group_label": group_label,
                    "fields": []
                }

            groups[group]["fields"].append(f)

        return list(groups.values())

    # ------------------------------------------------------------
    # EXPAND
    # ------------------------------------------------------------
    def expand(self, kg: dict, dna: dict) -> dict:

        if not kg:
            return {
                "kg": {},
                "customer_profile": {},
                "supplier_profile": {},
                "item_profile": {},
                "profile_ui": [],
                "service_profile": {},
                "service_ui_profile": [],
                "sales_profile": {},
                "sales_ui_profile": [],
                "operations_profile": {},
                "operations_ui_profile": [],
                "reports_profile": {},
                "workflows": {}
            }

        # Normalize
        customer_fields = self._normalize_fields(kg.get("fields", []), kg)
        supplier_fields = self._normalize_fields(kg.get("supplier_fields", []), kg)
        item_fields = self._normalize_fields(kg.get("item_fields", []), kg)

        # Detect groups
        profile_groups = self._detect_profile_groups(kg)
        payment_groups = self._detect_payment_groups(kg)
        service_groups = self._detect_service_groups(kg)
        sales_groups = self._detect_sales_groups(kg)
        operations_groups = self._detect_operations_groups(kg)

        # Extract
        profile_fields = [f for f in customer_fields if f["group"] in profile_groups]
        service_fields = [f for f in customer_fields if f["group"] in service_groups]
        sales_fields = [f for f in customer_fields if f["group"] in sales_groups]
        operations_fields = [f for f in customer_fields if f["group"] in operations_groups]

        # UI grouping
        profile_ui = self._group_fields(profile_fields, kg)
        service_ui = self._group_fields(service_fields, kg)
        sales_ui = self._group_fields(sales_fields, kg)
        operations_ui = self._group_fields(operations_fields, kg)

        return {
            "kg": kg,

            "customer_profile": {"fields": customer_fields, "kg": kg},
            "supplier_profile": {"fields": supplier_fields, "kg": kg},
            "item_profile": {"fields": item_fields, "kg": kg},

            "profile_fields": profile_fields,
            "profile_ui": profile_ui,

            "service_profile": {"fields": service_fields, "groups": list(service_groups)},
            "service_ui_profile": service_ui,

            "sales_profile": {"fields": sales_fields, "groups": list(sales_groups)},
            "sales_ui_profile": sales_ui,

            "operations_profile": {"fields": operations_fields, "groups": list(operations_groups)},
            "operations_ui_profile": operations_ui,

            "reports_profile": kg.get("reports", {}),
            "workflows": kg.get("workflows", {})
        }