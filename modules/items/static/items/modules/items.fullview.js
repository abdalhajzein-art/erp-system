/* ============================================================
   ITEMS FULLVIEW — ENTERPRISE EDITION (API LAYER SYNCED)
============================================================ */

window.ItemsFullView = {

    modal: null,
    data: null,
    itemId: null,

    /* ============================================================
       OPEN FULLVIEW
    ============================================================ */
    async open(id) {
        this.itemId = id;

        const tpl = document.getElementById("item-fullview-template");
        const fragment = tpl.content.firstElementChild.cloneNode(true);

        UIEModal.open({
            title: "عرض كامل",
            body: fragment,
            size: "xl",
            mode: "center"
        });

        const body = document.getElementById("item-fullview-body");
        body.innerHTML = `<div class="loading">جاري التحميل...</div>`;

        const res = await ItemsAPI.fullview(id);

        if (!res || !res.ok) {
            body.innerHTML = `<div class="error">تعذّر تحميل التفاصيل</div>`;
            return;
        }

        this.data = res.item;
        this.render();
        this.initEvents();
    },

    /* ============================================================
       RENDER FULLVIEW
    ============================================================ */
    render() {
        const item = this.data;
        const o = item.overview;
        const adv = item.advanced || {};
        const body = document.getElementById("item-fullview-body");

        body.innerHTML = `
            <div class="uie-tabs">

                <div class="uie-tabs-header">
                    <button class="tab active" data-tab="overview">نظرة عامة</button>
                    <button class="tab" data-tab="behavior">السلوكيات</button>
                    <button class="tab" data-tab="units">الوحدات</button>
                    <button class="tab" data-tab="attributes">الخصائص</button>
                    <button class="tab" data-tab="customfields">حقول مخصّصة</button>
                    <button class="tab" data-tab="weight">الوزن والحجم</button>
                    <button class="tab" data-tab="relations">العلاقات</button>
                    <button class="tab" data-tab="stats">الإحصائيات</button>
                    <button class="tab" data-tab="prices">تاريخ الأسعار</button>
                    <button class="tab" data-tab="timeline">السجل الزمني</button>
                </div>

                <div class="uie-tabs-body">

                    <!-- OVERVIEW -->
                    <div class="tab-content active" id="overview">
                        ${this.card("نظرة عامة", `
                            ${this.row("الاسم", o.name, "name")}
                            ${this.row("الكود", o.code, "code")}
                            ${this.row("SKU", o.sku || "—", "sku")}
                            ${this.row("النوع", o.type, "type")}
                            ${this.row("السلوك", o.behavior || "—", "behavior")}
                            ${this.row("الحالة", o.status, "status")}
                            ${this.row("الوحدة الأساسية", o.base_unit || "—", "base_unit")}
                            ${this.row("سعر البيع", o.base_price, "base_price")}
                            ${this.row("سعر الشراء", o.cost_price, "cost_price")}
                        `)}

                        ${this.card("ملخص الشراء والاستخدام", `
                            ${this.row("إجمالي الكمية المشتراة", o.total_quantity || 0, "total_quantity")}
                            ${this.row("إجمالي قيمة المشتريات", o.total_amount || 0, "total_amount")}
                            ${this.row("عدد أوامر الشراء", o.purchase_count || 0, "purchase_count")}
                            ${this.row("متوسط سعر الشراء", o.avg_price || 0, "avg_price")}
                            ${this.row("أقل سعر شراء", o.min_price || 0, "min_price")}
                            ${this.row("أعلى سعر شراء", o.max_price || 0, "max_price")}
                            ${this.row("عدد الموردين", o.suppliers_count || 0, "suppliers_count")}
                            ${this.row("عدد المخازن", o.warehouses_count || 0, "warehouses_count")}
                        `)}

                        ${this.card("معلومات الإنشاء والتعديل", `
                            ${this.row("تاريخ الإنشاء", o.created_at || "—", "created_at")}
                            ${this.row("آخر تعديل", o.updated_at || "—", "updated_at")}
                        `)}
                    </div>

                    <!-- BEHAVIOR -->
                    <div class="tab-content" id="behavior">
                        ${this.card("السلوكيات", `
                            <div class="uie-flags">
                                ${this.flag("صلاحية", "is_expirable", o.is_expirable)}
                                ${this.flag("دفعات", "is_batch_tracked", o.is_batch_tracked)}
                                ${this.flag("تسلسلي", "is_serial_tracked", o.is_serial_tracked)}
                                ${this.flag("مركّب", "is_composite", o.is_composite)}
                                ${this.flag("له وزن", "has_weight", o.has_weight)}
                                ${this.flag("له حجم", "has_volume", o.has_volume)}
                            </div>
                        `)}
                    </div>

                    <!-- UNITS -->
                    <div class="tab-content" id="units">
                        ${this.card("الوحدات والتحويلات", `
                            ${
                                item.units?.length
                                ? item.units.map(u => `
                                    <div class="row unit-row" data-unit-id="${u.id}">
                                        <span class="value" data-editable="unit_name:${u.id}">${u.name}</span>
                                        <span>=</span>
                                        <span class="value" data-editable="unit_factor:${u.id}">${u.factor}</span>
                                        <span>${o.base_unit}</span>
                                        <button class="btn-delete-unit" data-delete-unit="${u.id}"><span class="uie-icon uie-icon-sm" data-icon="trash"></span></button>
                                    </div>
                                `).join("")
                                : `<p class="empty">لا توجد وحدات مرتبطة</p>`
                            }
                        `)}
                    </div>

                    <!-- ATTRIBUTES -->
                    <div class="tab-content" id="attributes">
                        ${this.card("الخصائص", `
                            ${
                                item.attributes?.length
                                ? item.attributes.map(a => `
                                    <div class="row attr-row" data-attr-id="${a.id}">
                                        <span class="value" data-editable="attr_key:${a.id}">${a.key}</span>
                                        <span class="value" data-editable="attr_value:${a.id}">${a.value}</span>
                                        <button class="btn-delete-attr" data-delete-attr="${a.id}"><span class="uie-icon uie-icon-sm" data-icon="trash"></span></button>
                                    </div>
                                `).join("")
                                : `<p class="empty">لا توجد خصائص</p>`
                            }
                        `)}
                    </div>

                    <!-- WEIGHT -->
                    <div class="tab-content" id="weight">
                        ${this.card("الوزن والحجم", `
                            ${this.row("الوزن الصافي", o.net_weight || "—", "net_weight")}
                            ${this.row("الوزن الإجمالي", o.gross_weight || "—", "gross_weight")}
                            ${this.row("الحجم", o.volume || "—", "volume")}

                            <div class="row">
                                <span class="label">الأبعاد:</span>
                                <span class="value dims">
                                    <span data-editable="length">${o.length || "—"}</span>
                                    ×
                                    <span data-editable="width">${o.width || "—"}</span>
                                    ×
                                    <span data-editable="height">${o.height || "—"}</span>
                                </span>
                            </div>
                        `)}
                    </div>

                    <!-- RELATIONS -->
                    <div class="tab-content" id="relations">
                        ${this.card("الموردين", `
                            ${
                                item.relations.suppliers?.length
                                ? item.relations.suppliers.map(s => `
                                    <div class="row">
                                        <span class="label">${s.supplier_name}</span>
                                        <span class="value">إجمالي الكمية: ${s.total_quantity || 0}</span>
                                        <span class="value">إجمالي القيمة: ${s.total_amount || 0}</span>
                                        <span class="value">عدد الطلبات: ${s.orders_count || 0}</span>
                                        <span class="value">متوسط سعر الشراء: ${s.avg_unit_price || 0}</span>
                                        <span class="value">آخر سعر شراء: ${s.last_unit_price || 0}</span>
                                    </div>
                                `).join("")
                                : `<p class="empty">لا يوجد موردين</p>`
                            }
                        `)}

                        ${this.card("المخازن", `
                            ${
                                item.relations.warehouses?.length
                                ? item.relations.warehouses.map(w => `
                                    <div class="row">
                                        <span class="label">${w.warehouse_name}</span>
                                        <span class="value">إجمالي الكمية: ${w.total_quantity || 0}</span>
                                        <span class="value">إجمالي القيمة: ${w.total_amount || 0}</span>
                                        <span class="value">عدد الحركات: ${w.orders_count || 0}</span>
                                    </div>
                                `).join("")
                                : `<p class="empty">لا يوجد مخازن</p>`
                            }
                        `)}

                        ${this.card("آخر أوامر الشراء", `
                            ${
                                item.relations.last_orders?.length
                                ? item.relations.last_orders.map(lo => `
                                    <div class="row">
                                        <span class="label">أمر #${lo.po_number}</span>
                                        <span class="value">${lo.supplier_name}</span>
                                        <span class="value">الكمية: ${lo.quantity}</span>
                                        <span class="value">السعر: ${lo.unit_price}</span>
                                        <span class="value">التاريخ: ${lo.order_date}</span>
                                    </div>
                                `).join("")
                                : `<p class="empty">لا يوجد طلبات</p>`
                            }
                        `)}
                    </div>

                    <!-- STATS -->
                    <div class="tab-content" id="stats">
                        ${this.card("الإحصائيات المتقدمة", `
                            ${this.row("عدد أوامر الشراء المرتبطة", adv.total_orders || 0, "advanced_total_orders")}
                            ${this.row("متوسط قيمة أمر الشراء", adv.avg_po_value || 0, "advanced_avg_po_value")}
                        `)}

                        ${this.card("ملخص سريع", `
                            ${this.row("إجمالي الكمية المشتراة", o.total_quantity || 0, "total_quantity")}
                            ${this.row("إجمالي قيمة المشتريات", o.total_amount || 0, "total_amount")}
                            ${this.row("متوسط سعر الشراء", o.avg_price || 0, "avg_price")}
                            ${this.row("أقل سعر شراء", o.min_price || 0, "min_price")}
                            ${this.row("أعلى سعر شراء", o.max_price || 0, "max_price")}
                            ${this.row("عدد الموردين", o.suppliers_count || 0, "suppliers_count")}
                            ${this.row("عدد المخازن", o.warehouses_count || 0, "warehouses_count")}
                        `)}
                    </div>

                    <!-- PRICES -->
                    <div class="tab-content" id="prices">
                        ${this.card("تاريخ أسعار الشراء", `
                            ${
                                item.relations.prices?.length
                                ? item.relations.prices.map(p => `
                                    <div class="row">
                                        <span class="label">${p.order_date}</span>
                                        <span class="value">${p.supplier_name}</span>
                                        <span class="value">السعر: ${p.unit_price}</span>
                                    </div>
                                `).join("")
                                : `<p class="empty">لا يوجد سجل للأسعار</p>`
                            }
                        `)}
                    </div>

                    <!-- CUSTOM FIELDS (TENANT DYNAMIC) -->
                    <div id="customfields" class="tab-content">
                        <div id="fv-customfields-root" style="padding:12px;color:#94a3b8;font-size:13px;">اضغط على التبويب لتحميل الحقول المخصّصة…</div>
                    </div>

                    <!-- TIMELINE -->
                    <div class="tab-content" id="timeline">
                        ${this.card("السجل الزمني", `
                            ${
                                item.timeline?.length
                                ? item.timeline.map(t => `
                                    <div class="row">
                                        <span class="time">${t.date}</span>
                                        <span class="event">${t.event}</span>
                                    </div>
                                `).join("")
                                : `<p class="empty">لا يوجد سجل</p>`
                            }
                        `)}
                    </div>

                </div>
            </div>
        `;
    },

    /* ============================================================
       HELPERS
    ============================================================ */
    card(title, body) {
        return `
            <div class="uie-card">
                <div class="uie-card-header"><h3>${title}</h3></div>
                <div class="uie-card-body">${body}</div>
            </div>
        `;
    },

    row(label, value, key) {
        return `
            <div class="row">
                <span class="label">${label}:</span>
                <span class="value" data-editable="${key}">${value}</span>
            </div>
        `;
    },

    flag(label, key, active) {
        return `
            <span class="flag ${active ? "active" : ""}" data-toggle="${key}">
                ${label}
            </span>
        `;
    },

    /* ============================================================
       EVENTS
    ============================================================ */
    initEvents() {

        const root = document.getElementById("item-fullview-body");

        /* Tabs */
        root.querySelectorAll(".uie-tabs-header .tab").forEach(btn => {
            btn.onclick = () => {
                root.querySelectorAll(".tab").forEach(t => t.classList.remove("active"));
                root.querySelectorAll(".tab-content").forEach(c => c.classList.remove("active"));

                btn.classList.add("active");
                root.querySelector(`#${btn.dataset.tab}`).classList.add("active");
                if (btn.dataset.tab === "customfields") this.loadCustomFields();
            };
        });

        /* Inline Editing */
        root.querySelectorAll("[data-editable]").forEach(el => {
            el.onclick = () => this.startEdit(el);
        });

        /* Behavior Toggles */
        root.querySelectorAll("[data-toggle]").forEach(flag => {
            flag.onclick = () => this.toggleFlag(flag);
        });

        /* Delete Unit */
        root.querySelectorAll("[data-delete-unit]").forEach(btn => {
            btn.onclick = () => this.deleteUnit(btn.dataset.deleteUnit);
        });

        /* Delete Attribute */
        root.querySelectorAll("[data-delete-attr]").forEach(btn => {
            btn.onclick = () => this.deleteAttribute(btn.dataset.deleteAttr);
        });
    },

    /* ============================================================
       INLINE EDIT
    ============================================================ */
    startEdit(el) {
        if (el.classList.contains("editing")) return;

        const original = el.innerText.trim();
        const key = el.dataset.editable;

        el.classList.add("editing");
        el.innerHTML = `<input type="text" value="${original}" class="edit-input">`;

        const input = el.querySelector("input");
        input.focus();

        input.onblur = () => this.saveEdit(el, key, input.value, original);
        input.onkeydown = e => {
            if (e.key === "Enter") this.saveEdit(el, key, input.value, original);
            if (e.key === "Escape") this.cancelEdit(el, original);
        };
    },

    cancelEdit(el, original) {
        el.classList.remove("editing");
        el.innerText = original;
    },

    async saveEdit(el, key, value, original) {
        const id = this.itemId;

        try {
            if (key.includes(":")) {
                const [field, targetId] = key.split(":");

                if (field === "unit_name") {
                    await ItemsAPI.updateUnit(id, targetId, { name: value });
                }
                else if (field === "unit_factor") {
                    await ItemsAPI.updateUnit(id, targetId, { factor: value });
                }
                else if (field === "attr_key") {
                    await ItemsAPI.updateAttribute(id, targetId, { key: value });
                }
                else if (field === "attr_value") {
                    await ItemsAPI.updateAttribute(id, targetId, { value: value });
                }
            }
            else {
                await ItemsAPI.update(id, { [key]: value });
            }

            el.classList.remove("editing");
            el.innerText = value;

        } catch (e) {
            UIE.toast.error("تعذّر حفظ التعديل");
            this.cancelEdit(el, original);
        }
    },

    /* ============================================================
       FLAG TOGGLE
    ============================================================ */
    async toggleFlag(flag) {
        const key = flag.dataset.toggle;
        const newValue = !flag.classList.contains("active");

        const res = await ItemsAPI.update(this.itemId, { [key]: newValue });

        if (res.ok) {
            flag.classList.toggle("active");
        }
    },

    /* ============================================================
       DELETE UNIT
    ============================================================ */
    async deleteUnit(unitId) {
        if (!(window.UIE && window.UIE.confirm ? await window.UIE.confirm({ message: "هل تريد حذف هذه الوحدة؟", danger: true }) : window.confirm("هل تريد حذف هذه الوحدة؟"))) return;

        await ItemsAPI.deleteUnit(unitId);
        this.open(this.itemId);
    },

    /* ============================================================
       DELETE ATTRIBUTE
    ============================================================ */
    async deleteAttribute(attrId) {
        if (!(window.UIE && window.UIE.confirm ? await window.UIE.confirm({ message: "هل تريد حذف هذه الخاصية؟", danger: true }) : window.confirm("هل تريد حذف هذه الخاصية؟"))) return;

        await ItemsAPI.deleteAttribute(attrId);
        this.open(this.itemId);
    },

    /* ============================================================
       TENANT CUSTOM FIELDS — LOAD & SAVE
    ============================================================ */
    async loadCustomFields() {
        const root = document.getElementById("fv-customfields-root");
        if (!root) return;
        root.innerHTML = `<div style="padding:12px;color:#94a3b8;">جاري تحميل الحقول المخصّصة…</div>`;

        const esc = s => String(s == null ? "" : s)
            .replace(/&/g, "&amp;").replace(/</g, "&lt;")
            .replace(/>/g, "&gt;").replace(/"/g, "&quot;");

        try {
            const [fRes, vRes] = await Promise.all([
                fetch("/items/api/custom-fields"),
                fetch(`/items/api/${this.itemId}/custom-values`)
            ]);
            if (!fRes.ok) throw new Error("fields_http_" + fRes.status);
            const fData = await fRes.json();
            const vData = vRes.ok ? await vRes.json() : { values: {} };
            const fields = Array.isArray(fData.fields) ? fData.fields : [];
            const values = (vData && vData.values) || {};

            if (!fields.length) {
                root.innerHTML = `
                    <div style="padding:18px;border:1px dashed rgba(148,163,184,0.28);border-radius:12px;text-align:center;">
                        <div style="margin-bottom:10px;color:#cbd5e1;">لم تضف أي حقول مخصّصة لشركتك بعد.</div>
                        <button type="button" class="uie-btn primary" onclick="if(window.ItemsCustomizer) ItemsCustomizer.open();"><span class="uie-icon uie-icon-sm" data-icon="settings"></span> تخصيص الحقول الآن</button>
                    </div>`;
                return;
            }

            const inputs = fields.map(f => {
                const key = f.key;
                const val = values[key] != null ? values[key] : "";
                const label = esc(f.label_ar || key);
                if (f.type === "select" && Array.isArray(f.options) && f.options.length) {
                    const opts = [`<option value="">— اختر —</option>`].concat(
                        f.options.map(o => `<option value="${esc(o)}" ${String(val) === String(o) ? "selected" : ""}>${esc(o)}</option>`)
                    ).join("");
                    return `<label style="display:grid;gap:4px;font-size:12px;color:#cbd5e1;"><span>${label}</span><select class="uie-input" data-cf-key="${esc(key)}">${opts}</select></label>`;
                }
                const itype = f.type === "number" ? "number" : (f.type === "date" ? "date" : "text");
                return `<label style="display:grid;gap:4px;font-size:12px;color:#cbd5e1;"><span>${label}</span><input class="uie-input" type="${itype}" data-cf-key="${esc(key)}" value="${esc(val)}"></label>`;
            }).join("");

            root.innerHTML = `
                <form onsubmit="ItemsFullView.saveCustomFields(event)" style="display:grid;gap:12px;">
                    <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:10px;">
                        ${inputs}
                    </div>
                    <div style="display:flex;gap:8px;flex-wrap:wrap;">
                        <button type="submit" class="uie-btn primary" style="padding:8px 16px;"><span class="uie-icon uie-icon-sm" data-icon="save"></span> حفظ القيم المخصّصة</button>
                        <button type="button" class="uie-btn light" style="padding:8px 14px;" onclick="if(window.ItemsCustomizer) ItemsCustomizer.open();"><span class="uie-icon uie-icon-sm" data-icon="settings"></span> إدارة الحقول</button>
                    </div>
                </form>`;
        } catch (err) {
            root.innerHTML = `<div style="padding:14px;color:#fca5a5;">تعذّر تحميل الحقول المخصّصة حالياً.</div>`;
        }
    },

    async saveCustomFields(ev) {
        ev.preventDefault();
        const root = document.getElementById("fv-customfields-root");
        if (!root) return;
        const values = {};
        root.querySelectorAll("[data-cf-key]").forEach(el => {
            values[el.dataset.cfKey] = el.value;
        });
        try {
            const res = await fetch(`/items/api/${this.itemId}/custom-values`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ values })
            });
            const data = await res.json();
            if (!res.ok || !data.ok) throw new Error("save_failed");
            if (window.UIE && UIE.notify && UIE.notify.success) {
                UIE.notify.success("تم حفظ قيم الحقول المخصّصة بنجاح");
            } else if (window.UIE && UIE.toast && UIE.toast.success) {
                UIE.toast.success("تم حفظ قيم الحقول المخصّصة بنجاح");
            }
        } catch (err) {
            if (window.UIE && UIE.notify && UIE.notify.error) {
                UIE.notify.error("تعذّر حفظ قيم الحقول المخصّصة");
            }
        }
    }
};