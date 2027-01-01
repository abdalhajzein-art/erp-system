from markupsafe import escape as _html_escape


class DynamicRenderer:
    """
    يرسم حقول الـ KG الديناميكية إلى HTML بنظام التصميم UIE (فئات shell.css):

    - الحقول الديناميكية بأنواعها (نص/رقم/نص طويل/تاريخ/منطقي/قائمة/جدول)
    - المجموعات بعناوينها وترتيبها (ui_profile.order / group داخل الحقل)
    - خيارات options_ref من الـ KG (renderer.kg)
    - بادئة اسم اختيارية (name_prefix) لتمييز الحقول الديناميكية داخل نموذج
      (مثال: dyn__brand) مع data-dyn-field="<name>" الأصلي لتسهيل الجمع
    - توقيل كل النصوص (labels/hints/options) — لا HTML خام من البيانات

    التوافق: name لكل عنصر يبقى كما هو (نافذة الخدمات تجمع القيم بـ FormData).
    """

    #: بادئة تُضاف قبل اسم الحقل في خاصية name (تُضبط لكل استخدام)
    name_prefix = ""
    #: قاموس الـ KG لحلّ options_ref
    kg = None

    # ---------------------------------------------------------
    # 🔥 Resolve options (supports options_ref)
    # ---------------------------------------------------------
    def resolve_options(self, field):
        # 1) direct options
        options = field.get("options", []) or []

        # 2) options_ref → load from KG
        options_ref = field.get("options_ref")
        if options_ref and self.kg:
            ref_list = self.kg.get(options_ref, [])
            if isinstance(ref_list, list):
                options = ref_list

        return options

    # ---------------------------------------------------------
    # 🔥 Helpers
    # ---------------------------------------------------------
    def _input_name(self, field_name: str) -> str:
        return f"{self.name_prefix}{field_name}"

    @staticmethod
    def _options_html(field, blank_label: str = "") -> str:
        html = ""
        if blank_label:
            html += f'<option value="">{_html_escape(blank_label)}</option>'
        for o in field:
            if isinstance(o, dict):
                value = o.get("value")
                label = o.get("label_ar") or o.get("label") or value
            else:
                value = o
                label = o
            html += f'<option value="{_html_escape(str(value))}">{_html_escape(str(label))}</option>'
        return html

    def _field_open(self, field):
        f_label = field.get("label_ar") or field.get("label") or field.get("name")
        f_hint = field.get("hint") or ""
        hint_html = f'<small class="uie-hint">{_html_escape(str(f_hint))}</small>' if f_hint else ""
        return (
            f'<div class="uie-field">'
            f'<label class="uie-label">{_html_escape(str(f_label))}</label>',
            hint_html,
        )

    def _field_close(self, hint_html: str) -> str:
        return f"{hint_html}</div>"

    # ---------------------------------------------------------
    # 🔥 Render a single field
    # ---------------------------------------------------------
    def render_field(self, field: dict) -> str:
        f_name = field.get("name")
        f_type = (field.get("type") or "text").lower()
        f_required = bool(field.get("required", False))
        f_columns = field.get("columns", []) or []
        f_placeholder = field.get("placeholder") or ""

        required_attr = " required" if f_required else ""
        name = self._input_name(f_name)
        placeholder = f' placeholder="{_html_escape(str(f_placeholder))}"' if f_placeholder else ""
        dyn_attr = f' data-dyn-field="{_html_escape(str(f_name))}"'

        # ---------------------------------------------------------
        # 🟩 TABLE FIELD (supports options_ref inside columns)
        # ---------------------------------------------------------
        if f_type == "table":
            open_html, hint_html = self._field_open(field)
            columns_html = "".join(
                f"<th>{_html_escape(str(col.get('label_ar') or col.get('label') or col.get('name')))}</th>"
                for col in f_columns
            )
            row_cells = ""
            for col in f_columns:
                col_name = col.get("name")
                col_type = (col.get("type") or "text").lower()
                col_input = f'name="{name}[0][{col_name}]"'
                if col_type == "select":
                    row_cells += (
                        f'<td><select {col_input} class="uie-select">'
                        f'{self._options_html(self.resolve_options(col))}</select></td>'
                    )
                else:
                    row_cells += f'<td><input type="{col_type}" {col_input} class="uie-input"></td>'

            return (
                f"{open_html}"
                f'<table class="uie-table" id="table-{_html_escape(str(f_name))}">'
                f"<thead><tr>{columns_html}<th>إزالة</th></tr></thead>"
                f'<tbody><tr>{row_cells}<td><button type="button" data-array-remove="1">إزالة</button></td></tr></tbody>'
                f"</table>"
                f'<button type="button" class="uie-btn light" data-array-add="{_html_escape(str(f_name))}">إضافة صف</button>'
                f"{self._field_close(hint_html)}"
            )

        # ---------------------------------------------------------
        # BOOLEAN (checkbox)
        # ---------------------------------------------------------
        if f_type in ("boolean", "bool", "checkbox"):
            open_html, hint_html = self._field_open(field)
            checked = " checked" if f_required else ""
            return (
                f'<div class="uie-field">{dyn_attr}>'
                f'<label class="uie-label"><input type="checkbox" name="{name}" value="1"{checked}> '
                f"{_html_escape(str(field.get('label_ar') or field.get('label') or f_name))}</label>"
                f"{hint_html}</div>"
            )

        # ---------------------------------------------------------
        # SELECT (supports options_ref)
        # ---------------------------------------------------------
        if f_type == "select":
            open_html, hint_html = self._field_open(field)
            return (
                f"{open_html}"
                f'<select name="{name}" class="uie-select"{required_attr}{dyn_attr}>'
                f'{self._options_html(self.resolve_options(field), blank_label="— اختر —")}</select>'
                f"{self._field_close(hint_html)}"
            )

        # ---------------------------------------------------------
        # TEXTAREA
        # ---------------------------------------------------------
        if f_type == "textarea":
            open_html, hint_html = self._field_open(field)
            return (
                f"{open_html}"
                f'<textarea name="{name}" class="uie-textarea"{required_attr}{placeholder}{dyn_attr}></textarea>'
                f"{self._field_close(hint_html)}"
            )

        # ---------------------------------------------------------
        # DATE / DATETIME / NUMBER / TEXT (and fallback)
        # ---------------------------------------------------------
        input_type = "text"
        if f_type in ("number", "int", "integer", "float"):
            input_type = "number"
        elif f_type == "date":
            input_type = "date"
        elif f_type in ("datetime", "timestamp"):
            input_type = "datetime-local"

        open_html, hint_html = self._field_open(field)
        return (
            f"{open_html}"
            f'<input type="{input_type}" name="{name}" class="uie-input"{required_attr}{placeholder}{dyn_attr}>'
            f"{self._field_close(hint_html)}"
        )

    # ---------------------------------------------------------
    # 🔥 Render a group (section)
    # ---------------------------------------------------------
    def render_group(self, group_key: str, fields: list, ui_profile: dict) -> str:

        group_labels = ui_profile.get("group_labels", {})
        group_label = group_labels.get(group_key, group_key)

        fields_html = "".join([self.render_field(f) for f in fields])

        return (
            f'<section class="uie-dynamic-group" data-dyn-group="{_html_escape(str(group_key))}">'
            f'<div class="uie-section-title">{_html_escape(str(group_label))}</div>'
            f'<div class="uie-grid-2">{fields_html}</div>'
            f"</section>"
        )

    # ---------------------------------------------------------
    # 🔥 Render full UI profile
    # ---------------------------------------------------------
    def render_ui(self, ui_profile: dict, fields: list) -> str:
        groups = ui_profile.get("groups", {})
        order = ui_profile.get("order", list(groups.keys()))

        field_map = {f["name"]: f for f in fields}

        html = ""

        for group_key in order:
            if group_key in groups:
                group_def = groups[group_key]
                # الشكل القديم: قائمة أسماء
                if isinstance(group_def, list):
                    group_fields = [field_map[f_name] for f_name in group_def if f_name in field_map]
                # الشكل الجديد: group داخل الحقول
                else:
                    group_fields = [f for f in fields if f.get("group") == group_key]
            else:
                # المجموعة معرّفة بعناوين فقط (group_labels) — الحقول تحمل المفتاح
                group_fields = [f for f in fields if f.get("group") == group_key]

            if not group_fields:
                continue

            html += self.render_group(group_key, group_fields, ui_profile)

        return html

    # ---------------------------------------------------------
    # 🔥 Render full modal
    # ---------------------------------------------------------
    def render_dynamic_modal(self, title: str, ui_profile: dict, fields: list) -> str:
        ui_html = self.render_ui(ui_profile, fields)

        safe_title = _html_escape(str(title or ""))
        return f"""
        <div class="uie-modal">
            <div class="uie-modal-header">
                <h3>{safe_title}</h3>
            </div>

            <div class="uie-modal-body">
                {ui_html}
            </div>

            <div class="uie-modal-footer">
                <button class="uie-btn uie-btn-primary" onclick="submitDynamicForm()">حفظ</button>
            </div>
        </div>
        """
