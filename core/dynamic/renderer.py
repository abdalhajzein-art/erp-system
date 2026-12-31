from markupsafe import escape as _html_escape


class DynamicRenderer:
    """
    Renders dynamic UI based on the DNA-expanded profile.
    Supports:
    - dynamic fields
    - dynamic groups
    - dynamic ordering
    - visibility rules
    - table fields
    """

    # ---------------------------------------------------------
    # 🔥 Resolve options (supports options_ref)
    # ---------------------------------------------------------
    def resolve_options(self, field):
        # 1) direct options
        options = field.get("options", [])

        # 2) options_ref → load from KG
        options_ref = field.get("options_ref")
        if options_ref and hasattr(self, "kg"):
            ref_list = self.kg.get(options_ref, [])
            if isinstance(ref_list, list):
                options = ref_list

        return options

    # ---------------------------------------------------------
    # 🔥 Render a single field
    # ---------------------------------------------------------
    def render_field(self, field: dict) -> str:
        f_name = field.get("name")
        f_label = field.get("label_ar") or field.get("label", f_name)
        f_type = field.get("type", "text")
        f_hint = field.get("hint", "")
        f_required = field.get("required", False)
        f_columns = field.get("columns", [])

        required_attr = "required" if f_required else ""

        # ---------------------------------------------------------
        # 🟩 TABLE FIELD (supports options_ref inside columns)
        # ---------------------------------------------------------
        if f_type == "table":
            columns_html = ""
            for col in f_columns:
                col_label = col.get("label_ar") or col.get("label")
                columns_html += f"<th>{col_label}</th>"

            row_cells = ""
            for col in f_columns:
                col_name = col.get("name")
                col_type = col.get("type", "text")

                # resolve options for table columns
                col_options = self.resolve_options(col)

                if col_type == "select":
                    options_html = ""
                    for o in col_options:
                        if isinstance(o, dict):
                            value = o.get("value")
                            label = o.get("label_ar") or o.get("label")
                        else:
                            value = o
                            label = o
                        options_html += f"<option value='{value}'>{label}</option>"

                    row_cells += f"""
                    <td>
                        <select name="{f_name}[0][{col_name}]" class="uie-input-field">
                            {options_html}
                        </select>
                    </td>
                    """
                else:
                    row_cells += f"""
                    <td>
                        <input type="{col_type}" name="{f_name}[0][{col_name}]" class="uie-input-field">
                    </td>
                    """

            return f"""
            <div class="uie-input">
                <label>{f_label}</label>

                <table class="uie-table" id="table-{f_name}">
                    <thead>
                        <tr>{columns_html}<th>إزالة</th></tr>
                    </thead>
                    <tbody>
                        <tr>
                            {row_cells}
                            <td><button type="button" data-array-remove="1">✖</button></td>
                        </tr>
                    </tbody>
                </table>

                <button type="button" class="uie-btn" data-array-add="{f_name}">إضافة صف</button>

                <small class="uie-hint">{f_hint}</small>
            </div>
            """

        # ---------------------------------------------------------
        # TEXT
        if f_type == "text":
            return f"""
            <div class="uie-input">
                <label>{f_label}</label>
                <input type="text" name="{f_name}" class="uie-input-field" {required_attr}>
                <small class="uie-hint">{f_hint}</small>
            </div>
            """

        # NUMBER
        if f_type == "number":
            return f"""
            <div class="uie-input">
                <label>{f_label}</label>
                <input type="number" name="{f_name}" class="uie-input-field" {required_attr}>
                <small class="uie-hint">{f_hint}</small>
            </div>
            """

        # TEXTAREA
        if f_type == "textarea":
            return f"""
            <div class="uie-input">
                <label>{f_label}</label>
                <textarea name="{f_name}" class="uie-input-field" {required_attr}></textarea>
                <small class="uie-hint">{f_hint}</small>
            </div>
            """

        # ---------------------------------------------------------
        # SELECT (supports options_ref)
        # ---------------------------------------------------------
        if f_type == "select":
            f_options = self.resolve_options(field)

            options_html = ""
            for o in f_options:
                if isinstance(o, dict):
                    value = o.get("value")
                    label = o.get("label_ar") or o.get("label")
                else:
                    value = o
                    label = o
                options_html += f"<option value='{value}'>{label}</option>"

            return f"""
            <div class="uie-input">
                <label>{f_label}</label>
                <select name="{f_name}" class="uie-input-field" {required_attr}>
                    {options_html}
                </select>
                <small class="uie-hint">{f_hint}</small>
            </div>
            """

        # ---------------------------------------------------------
        # FALLBACK
        # ---------------------------------------------------------
        return f"""
        <div class="uie-input">
            <label>{f_label}</label>
            <input type="text" name="{f_name}" class="uie-input-field" {required_attr}>
            <small class="uie-hint">{f_hint}</small>
        </div>
        """

    # ---------------------------------------------------------
    # 🔥 Render a group (section)
    # ---------------------------------------------------------
    def render_group(self, group_key: str, fields: list, ui_profile: dict) -> str:

        group_labels = ui_profile.get("group_labels", {})
        group_label = group_labels.get(group_key, group_key)

        fields_html = "".join([self.render_field(f) for f in fields])

        return f"""
        <div class="uie-group">
            <h4 class="uie-group-title">{group_label}</h4>
            <div class="uie-group-body">
                {fields_html}
            </div>
        </div>
        """

    # ---------------------------------------------------------
    # 🔥 Render full UI profile
    # ---------------------------------------------------------
    def render_ui(self, ui_profile: dict, fields: list) -> str:
        groups = ui_profile.get("groups", {})
        order = ui_profile.get("order", list(groups.keys()))

        field_map = {f["name"]: f for f in fields}

        html = ""

        for group_key in order:
            if group_key not in groups:
                continue

            group_def = groups[group_key]

            # الشكل القديم: قائمة أسماء
            if isinstance(group_def, list):
                group_fields = [
                    field_map[f_name]
                    for f_name in group_def
                    if f_name in field_map
                ]

            # الشكل الجديد: group داخل الحقول
            else:
                group_fields = [
                    f for f in fields
                    if f.get("group") == group_key
                ]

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