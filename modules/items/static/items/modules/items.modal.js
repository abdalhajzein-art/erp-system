/* ============================================================
   ITEMS MODAL — ENTERPRISE EDITION (AI-POWERED) — v5
============================================================ */

window.ItemsModal = {

    CURRENT_ID: null,
    ORIGINAL_UNITS: [],
    ORIGINAL_ATTRS: [],
    onSave: null,   // ← NEW

    /* ============================================================
       OPEN NEW
    ============================================================ */
    async openNew(opts = {}) {
        this.CURRENT_ID = null;
        this.ORIGINAL_UNITS = [];
        this.ORIGINAL_ATTRS = [];

        this.onSave = opts.onSave || null;   // ← NEW

        this.open();
        setTimeout(() => this.generatePreviewCode(), 60);
    },

    /* ============================================================
       توليد كود تلقائي (Preview Only)
    ============================================================ */
    async generatePreviewCode() {
        try {
            const res = await ItemsAPI.nextCode();
            if (res?.ok && res.code) {
                const el = document.querySelector("#item-code");
                if (el) el.value = res.code;
            }
        } catch (e) {}
    },

    /* ============================================================
       OPEN EDIT
    ============================================================ */
    async openEdit(id) {
        this.CURRENT_ID = id;
        this.ORIGINAL_UNITS = [];
        this.ORIGINAL_ATTRS = [];

        const data = await ItemsAPI.get(id);
        if (!data || !data.ok) {
            UIE.toast.error("تعذر تحميل بيانات العنصر");
            return;
        }

        const item = data.item;
        this.open(item);

        setTimeout(() => this.fill(item), 40);
    },

    /* ============================================================
       OPEN MODAL
    ============================================================ */
    open(item = null) {
        UIEModal.open({
            title: item ? "تعديل عنصر" : "عنصر جديد",
            size: "xl",
            closeOnBg: false,
            body: this.renderContent(),
            actions: this.renderActions()
        });

        this.initEvents();
        this.loadSectorProfile(item);

        if (item) this.fill(item);
    },

    /* ============================================================
       SECTOR DYNAMIC FIELDS (PR #4) — يرسمها الخادم حسب قطاع الشركة
       ============================================================ */
    sectorProfile: null,

    async loadSectorProfile(item) {
        if (!this.sectorProfile) {
            try {
                const res = await fetch("/items/api/ui-profile");
                const json = await res.json();
                const payload = json && json.data ? json.data : json;
                this.sectorProfile = (json && json.ok && payload) ? payload : { count: 0, html: "" };
            } catch (e) {
                this.sectorProfile = { count: 0, html: "" };
            }
        }
        const profile = this.sectorProfile || { count: 0, html: "" };
        const root = document.getElementById("item-dynamic-fields");
        const tabBtn = document.getElementById("tab-btn-dynamic");
        if (!root) return;
        root.innerHTML = profile.count > 0 ? (profile.html || "") : "";
        if (tabBtn) tabBtn.hidden = !(profile.count > 0);
        if (item && window.UIEDynamicFields) UIEDynamicFields.fill(root, item.dynamic_fields || {});
    },

    collectDynamic() {
        const root = document.getElementById("uie-modal-body") || document;
        return window.UIEDynamicFields ? UIEDynamicFields.collect(root) : {};
    },

    close() {
        UIEModal.close();
    },

    renderContent() {
        const tpl = document.getElementById("item-modal-content");
        return tpl ? tpl.innerHTML : '<p><span class="uie-icon uie-icon-sm" data-icon="x"></span> template غير موجود</p>';
    },

    renderActions() {
        return `
            <button class="uie-btn light" onclick="ItemsModal.close()">إلغاء</button>
            <button class="uie-btn primary" onclick="ItemsModal.save()">حفظ</button>
        `;
    },

    /* ============================================================
       EVENTS
    ============================================================ */
    initEvents() {

        // Tabs
        document.querySelectorAll(".uie-tab").forEach(tab => {
            tab.onclick = () => {
                document.querySelectorAll(".uie-tab").forEach(t => t.classList.remove("active"));
                tab.classList.add("active");

                const key = tab.dataset.tab;
                document.querySelectorAll(".uie-tab-section").forEach(sec => sec.classList.remove("active"));
                document.getElementById(`tab-${key}`).classList.add("active");
            };
        });

        // Add unit
        const btnUnit = document.getElementById("btn-add-unit");
        if (btnUnit) btnUnit.onclick = () => this.addUnitRow();

        // Add attribute
        const btnAttr = document.getElementById("btn-add-attribute");
        if (btnAttr) btnAttr.onclick = () => this.addAttributeRow();

        // Name autocomplete + duplicate check
        const nameInput = document.getElementById("item-name");
        if (nameInput) {
            let timer = null;
            nameInput.addEventListener("input", () => {
                clearTimeout(timer);
                timer = setTimeout(() => this.handleNameChange(nameInput.value), 250);
            });
        }
    },

    /* ============================================================
       AUTOCOMPLETE + DUPLICATE CHECK
    ============================================================ */
    async handleNameChange(value) {
        const boxAuto = document.getElementById("item-name-autocomplete");
        const boxWarn = document.getElementById("item-name-warnings");

        if (boxAuto) {
            boxAuto.innerHTML = "";
            boxAuto.classList.remove("active");
        }
        if (boxWarn) boxWarn.innerHTML = "";

        const name = (value || "").trim();
        if (!name) return;

        const auto = await ItemsAPI.autocomplete(name);

        if (boxAuto && auto.ok) {
            let html = "";

            if (auto.cleaned_name && auto.cleaned_name !== name) {
                html += `
                    <div class="auto-ai-suggestion">
                        🔥 اقتراح ذكي: <span>${auto.cleaned_name}</span>
                    </div>
                `;
            }

            if (auto.items?.length) {
                html += auto.items
                    .slice(0, 5)
                    .map(i => `<div class="auto-item">${i.name}</div>`)
                    .join("");
            }

            boxAuto.innerHTML = html;

            if (html.trim().length > 0) {
                boxAuto.classList.add("active");
            }

            boxAuto.querySelectorAll(".auto-item").forEach(el => {
                el.onclick = () => {
                    const input = document.getElementById("item-name");
                    if (input) input.value = el.textContent.trim();
                    boxAuto.innerHTML = "";
                    boxAuto.classList.remove("active");
                };
            });

            const ai = boxAuto.querySelector(".auto-ai-suggestion span");
            if (ai) {
                ai.onclick = () => {
                    const input = document.getElementById("item-name");
                    if (input) input.value = ai.textContent.trim();
                    boxAuto.innerHTML = "";
                    boxAuto.classList.remove("active");
                };
            }
        }

        const dup = await ItemsAPI.checkDuplicate(name);

        if (!dup.ok) return;

        let warnHTML = "";

        if (dup.exact_match && dup.existing_item) {
            warnHTML += `
                <div class="warn-exact">
                    ⚠ يوجد صنف مطابق تمامًا:
                    <div class="warn-item">${dup.existing_item.name}</div>
                </div>
            `;
        }

        if (dup.similar_matches?.length) {
            warnHTML += `
                <div class="warn-similar-title"><span class="uie-icon uie-icon-sm" data-icon="alert-triangle"></span> أصناف مشابهة:</div>
                ${dup.similar_matches
                    .map(m => `<div class="warn-item">${m.name}</div>`)
                    .join("")}
            `;
        }

        if (dup.cleaned_name && dup.cleaned_name !== name) {
            warnHTML += `
                <div class="warn-cleaned">
                    🔥 الاسم المقترح: <span>${dup.cleaned_name}</span>
                </div>
            `;
        }

        boxWarn.innerHTML = warnHTML;
    },

    /* ============================================================
       FILL FORM
    ============================================================ */
    fill(item) {
        const root = document.getElementById("uie-modal-body");
        if (!root) return;

        const set = (sel, val) => {
            const el = root.querySelector(sel);
            if (el) el.value = val ?? "";
        };

        set("#item-name", item.name);
        set("#item-code", item.code);
        set("#item-type", item.type);
        set("#item-status", item.status);
        set("#item-behavior", item.behavior);

        root.querySelector("#item-is-expirable").checked = !!item.is_expirable;
        root.querySelector("#item-is-batch").checked = !!item.is_batch_tracked;
        root.querySelector("#item-is-serial").checked = !!item.is_serial_tracked;
        root.querySelector("#item-is-composite").checked = !!item.is_composite;
        root.querySelector("#item-has-weight").checked = !!item.has_weight;
        root.querySelector("#item-has-volume").checked = !!item.has_volume;

        set("#item-base-unit", item.base_unit);
        set("#item-base-price", item.base_price);
        set("#item-cost-price", item.cost_price);
        set("#item-shelf-life-days", item.shelf_life_days);
        set("#item-expiry-date", item.expiry_date);

        set("#item-net-weight", item.net_weight);
        set("#item-gross-weight", item.gross_weight);
        set("#item-volume", item.volume);

        set("#item-length", item.length);
        set("#item-width", item.width);
        set("#item-height", item.height);

        this.loadUnits(item.units || []);
        this.loadAttributes(item.attributes || []);

        this.ORIGINAL_UNITS = (item.units || []).map(u => u.id).filter(Boolean);
        this.ORIGINAL_ATTRS = (item.attributes || []).map(a => a.id).filter(Boolean);
    },

    /* ============================================================
       UNITS
    ============================================================ */
    loadUnits(units) {
        const list = document.getElementById("units-list");
        if (!list) return;

        list.innerHTML = "";
        units.forEach(u => this.addUnitRow(u));
    },

    addUnitRow(unit = null) {
        const list = document.getElementById("units-list");
        if (!list) return;

        const row = document.createElement("div");
        row.className = "unit-row";
        if (unit?.id) row.dataset.id = unit.id;

        row.innerHTML = `
            <input class="unit-name" placeholder="اسم الوحدة" value="${unit?.name || ""}">
            <input class="unit-factor" placeholder="معامل" type="number" value="${unit?.factor || ""}">
            <label class="uie-toggle small">
                <input type="checkbox" class="unit-is-base" ${unit?.is_base ? "checked" : ""}>
                أساسية
            </label>
            <button class="btn-delete-unit">حذف</button>
        `;

        row.querySelector(".btn-delete-unit").onclick = () => row.remove();
        list.appendChild(row);
    },

    collectUnits() {
        return [...document.querySelectorAll(".unit-row")].map(r => ({
            id: r.dataset.id ? parseInt(r.dataset.id) : null,
            name: r.querySelector(".unit-name").value.trim(),
            factor: parseFloat(r.querySelector(".unit-factor").value || 0),
            is_base: r.querySelector(".unit-is-base").checked
        }));
    },

    /* ============================================================
       ATTRIBUTES
    ============================================================ */
    loadAttributes(attrs) {
        const list = document.getElementById("attributes-list");
        if (!list) return;

        list.innerHTML = "";
        attrs.forEach(a => this.addAttributeRow(a));
    },

    addAttributeRow(attr = null) {
        const list = document.getElementById("attributes-list");
        if (!list) return;

        const row = document.createElement("div");
        row.className = "attr-row";
        if (attr?.id) row.dataset.id = attr.id;

        row.innerHTML = `
            <input class="attr-key" placeholder="الاسم" value="${attr?.key || ""}">
            <input class="attr-value" placeholder="القيمة" value="${attr?.value || ""}">
            <select class="attr-type">
                <option value="text" ${attr?.type === "text" ? "selected" : ""}>نص</option>
                <option value="number" ${attr?.type === "number" ? "selected" : ""}>رقم</option>
                <option value="select" ${attr?.type === "select" ? "selected" : ""}>اختيار</option>
            </select>
            <button class="btn-delete-attr">حذف</button>
        `;

        row.querySelector(".btn-delete-attr").onclick = () => row.remove();
        list.appendChild(row);
    },

    collectAttributes() {
        return [...document.querySelectorAll(".attr-row")].map(r => ({
            id: r.dataset.id ? parseInt(r.dataset.id) : null,
            key: r.querySelector(".attr-key").value.trim(),
            value: r.querySelector(".attr-value").value.trim(),
            type: r.querySelector(".attr-type").value
        }));
    },

    /* ============================================================
       COLLECT FORM
    ============================================================ */
    collectForm() {
        const root = document.getElementById("uie-modal-body");
        const get = sel => root.querySelector(sel);

        const name = get("#item-name").value.trim();
        if (!name) {
            UIE.toast.error("اسم العنصر مطلوب");
            throw new Error("validation");
        }

        return {
            name,
            code: get("#item-code").value.trim(),
            type: get("#item-type").value,
            status: get("#item-status").value,
            behavior: get("#item-behavior")?.value.trim() || null,

            base_unit: get("#item-base-unit")?.value.trim() || null,
            base_price: parseFloat(get("#item-base-price")?.value || 0),
            cost_price: parseFloat(get("#item-cost-price")?.value || 0),
            shelf_life_days: get("#item-shelf-life-days")?.value || null,
            expiry_date: get("#item-expiry-date")?.value || null,

            has_weight: get("#item-has-weight")?.checked || false,
            has_volume: get("#item-has-volume")?.checked || false,
            is_composite: get("#item-is-composite")?.checked || false,
            is_expirable: get("#item-is-expirable")?.checked || false,
            is_batch_tracked: get("#item-is-batch")?.checked || false,
            is_serial_tracked: get("#item-is-serial")?.checked || false,

            net_weight: parseFloat(get("#item-net-weight")?.value || 0) || null,
            gross_weight: parseFloat(get("#item-gross-weight")?.value || 0) || null,
            volume: parseFloat(get("#item-volume")?.value || 0) || null,

            length: parseFloat(get("#item-length")?.value || 0) || null,
            width: parseFloat(get("#item-width")?.value || 0) || null,
            height: parseFloat(get("#item-height")?.value || 0) || null,

            dynamic_fields: this.collectDynamic()
        };
    },

    /* ============================================================
       SAVE (CREATE / UPDATE)
    ============================================================ */
    async save() {
        let payload;
        try {
            payload = this.collectForm();
        } catch {
            return;
        }

        const units = this.collectUnits();
        const attrs = this.collectAttributes();

        try {
            if (this.CURRENT_ID === null) {
                await this._createItem(payload, units, attrs);
            } else {
                await this._updateItem(this.CURRENT_ID, payload, units, attrs);
            }

            UIEModal.close();
            document.dispatchEvent(new Event("items:reload"));

        } catch (e) {
            if (e.message === "duplicate") return;
            if (e.message !== "validation")
                UIE.toast.error("حدث خطأ أثناء الحفظ");
        }
    },

    /* ============================================================
       CREATE ITEM — WITH CALLBACK SUPPORT
    ============================================================ */
    async _createItem(payload, units, attrs) {
        const res = await ItemsAPI.create(payload);

        if (res?.duplicate || res?.exact_match || res?.similar_matches?.length) {
            this.showDuplicateModal(res, () => {
                this.forceCreate(payload, units, attrs);
            });
            throw new Error("duplicate");
        }

        if (!res || !res.ok) {
            UIE.toast.error(res.error || "فشل إنشاء العنصر");
            throw new Error("create_failed");
        }

        const id = res.item;

        for (const u of units) {
            if (!u.name) continue;
            await ItemsAPI.addUnit(id, {
                name: u.name,
                factor: u.factor || 1,
                is_base: u.is_base || false
            });
        }

        for (const a of attrs) {
            if (!a.key) continue;
            await ItemsAPI.addAttribute(id, {
                key: a.key,
                value: a.value,
                type: a.type || "text"
            });
        }

        // ← NEW: callback
        if (this.onSave) {
            this.onSave({
                id,
                name: payload.name,
                price: payload.base_price || 0
            });
        }

        EventBus.emit("items:changed");
    },

    /* ============================================================
       FORCE CREATE
    ============================================================ */
    async forceCreate(payload, units, attrs) {
        const res = await ItemsAPI.createFast(payload);

        if (!res || !res.ok) {
            UIE.toast.error("تعذر إنشاء العنصر رغم التجاهل");
            return;
        }

        const id = res.item;

        for (const u of units) {
            if (!u.name) continue;
            await ItemsAPI.addUnit(id, {
                name: u.name,
                factor: u.factor || 1,
                is_base: u.is_base || false
            });
        }

        for (const a of attrs) {
            if (!a.key) continue;
            await ItemsAPI.addAttribute(id, {
                key: a.key,
                value: a.value,
                type: a.type || "text"
            });
        }

        // ← NEW: callback
        if (this.onSave) {
            this.onSave({
                id,
                name: payload.name,
                price: payload.base_price || 0
            });
        }

        UIEModal.close();
        EventBus.emit("items:changed");
        document.dispatchEvent(new Event("items:reload"));
    },

    /* ============================================================
       UPDATE ITEM
    ============================================================ */
    async _updateItem(id, payload, units, attrs) {
        const res = await ItemsAPI.update(id, payload);

        if (res?.duplicate || res?.exact_match || res?.similar_matches?.length) {
            this.showDuplicateModal(res, () => {
                this.forceUpdate(id, payload, units, attrs);
            });
            throw new Error("duplicate");
        }

        const currentIds = units.map(u => u.id).filter(Boolean);
        const toDelete = this.ORIGINAL_UNITS.filter(oldId => !currentIds.includes(oldId));

        for (const delId of toDelete) {
            await ItemsAPI.deleteUnit(delId);
        }

        for (const u of units) {
            if (!u.name) continue;
            if (!u.id) {
                await ItemsAPI.addUnit(id, {
                    name: u.name,
                    factor: u.factor || 1,
                    is_base: u.is_base || false
                });
            }
        }

        const currentAttrIds = attrs.map(a => a.id).filter(Boolean);
        const toDeleteAttrs = this.ORIGINAL_ATTRS.filter(oldId => !currentAttrIds.includes(oldId));

        for (const delId of toDeleteAttrs) {
            await ItemsAPI.deleteAttribute(delId);
        }

        for (const a of attrs) {
            if (!a.key) continue;
            if (!a.id) {
                await ItemsAPI.addAttribute(id, {
                    key: a.key,
                    value: a.value,
                    type: a.type || "text"
                });
            }
        }

        EventBus.emit("items:changed");
    },

    /* ============================================================
       FORCE UPDATE (IGNORE DUPLICATE)
    ============================================================ */
    async forceUpdate(id, payload, units, attrs) {
        await ItemsAPI.update(id, payload);

        for (const u of units) {
            if (!u.name) continue;
            if (!u.id) {
                await ItemsAPI.addUnit(id, {
                    name: u.name,
                    factor: u.factor || 1,
                    is_base: u.is_base || false
                });
            }
        }

        for (const a of attrs) {
            if (!a.key) continue;
            if (!a.id) {
                await ItemsAPI.addAttribute(id, {
                    key: a.key,
                    value: a.value,
                    type: a.type || "text"
                });
            }
        }

        UIEModal.close();
        EventBus.emit("items:changed");
        document.dispatchEvent(new Event("items:reload"));
    },

    /* ============================================================
       DUPLICATE MODAL
    ============================================================ */
    showDuplicateModal(res, onConfirm) {
        const similar = res.similar_matches || res.suggestions || [];
        const existing = res.existing_item || null;

        let html = `
            <div class="duplicate-box">
                <div class="duplicate-title"><span class="uie-icon uie-icon-sm" data-icon="alert-triangle"></span> تشابه في أسماء الأصناف</div>
        `;

        if (existing) {
            html += `
                <div class="duplicate-section">
                    <div class="duplicate-subtitle">تطابق كامل:</div>
                    <div class="duplicate-item strong">${existing.name}</div>
                </div>
            `;
        }

        if (similar.length) {
            html += `
                <div class="duplicate-section">
                    <div class="duplicate-subtitle">أصناف مشابهة:</div>
                    ${similar.map(s => `<div class="duplicate-item">${s.name}</div>`).join("")}
                </div>
            `;
        }

        if (res.cleaned_name) {
            html += `
                <div class="duplicate-section">
                    <div class="duplicate-subtitle">اقتراح ذكي:</div>
                    <div class="duplicate-item ai">${res.cleaned_name}</div>
                </div>
            `;
        }

        html += `
                <div class="duplicate-actions">
                    <button class="uie-btn light" id="dup-cancel">إلغاء</button>
                    <button class="uie-btn primary" id="dup-confirm">تأكيد رغم التحذير</button>
                </div>
            </div>
        `;

        UIEModal.open({
            title: "تحذير — تشابه في الأصناف",
            size: "md",
            body: html,
            closeOnBg: false
        });

        document.getElementById("dup-cancel").onclick = () => UIEModal.close();
        document.getElementById("dup-confirm").onclick = () => {
            UIEModal.close();
            if (typeof onConfirm === "function") onConfirm();
        };
    }
};