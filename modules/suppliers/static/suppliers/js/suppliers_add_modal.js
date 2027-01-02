/* ============================================================
   SUPPLIER ADD MODAL — TWO MAIN TABS + INNER GROUP SLIDER
============================================================ */

window.SupplierAddModal = {

    uiProfile: [],
    fieldsMap: {},
    activeMainTab: "basic",
    activeGroupTab: null,
    savedGroupScroll: 0,
    formState: {},   // ← جديد

    /* ============================================================
       OPEN MODAL
    ============================================================ */
    open() {
        this.uiProfile = [];
        this.fieldsMap = {};
        this.activeMainTab = "basic";
        this.savedGroupScroll = 0;

        UIEModal.open({
            title: "➕ مورد جديد",
            size: "xl",
            closeOnBg: false,
            body: `<div class="uie-customer-modal"><p>جاري تحميل الحقول…</p></div>`
        });

        this.loadUIProfile();
    },

    /* ============================================================
       LOAD SUPPLIER UI PROFILE
    ============================================================ */
    loadUIProfile() {
        fetch("/suppliers/api/ui-profile")
            .then(r => r.json())
            .then(res => {
                if (!res || !res.ok) {
                    if (window.UIE && UIE.toast) UIE.toast.error("تعذّر تحميل الحقول الديناميكية — تم فتح النموذج الأساسي");
                    this.uiProfile = [];
                    this.fieldsMap = {};
                    this.activeGroupTab = null;
                    setTimeout(() => this.renderModal(), 0);
                    return;
                }

                const ui = res.supplier_ui_profile || {};
                const uiGroups = ui.groups || {};
                const fields = Array.isArray(res.fields) ? res.fields : [];

                fields.forEach(f => {
                    if (!f.group) f.group = "general";
                });

                this.fieldsMap = {};
                fields.forEach(f => {
                    this.fieldsMap[f.name] = f;
                });

                this.uiProfile = (Array.isArray(ui.order) ? ui.order : [])
                    .filter(g => !["documents", "general", "basic", "main"].includes(g))
                    .map(groupKey => ({
                        group: groupKey,
                        group_label: uiGroups[groupKey] || groupKey,
                        group_label_ar: uiGroups[groupKey] || groupKey,
                        fields: fields.filter(f => f.group === groupKey)
                    }));

                this.activeGroupTab = this.uiProfile.length ? this.uiProfile[0].group : null;

                setTimeout(() => this.renderModal(), 0);
            })
            .catch(() => {
                if (window.UIE && UIE.toast) UIE.toast.error("تعذّر تحميل الحقول الديناميكية — تم فتح النموذج الأساسي");
                this.uiProfile = [];
                this.fieldsMap = {};
                this.activeGroupTab = null;
                setTimeout(() => this.renderModal(), 0);
            });
    },

/* ============================================================
         RENDER FULL MODAL
    ============================================================ */
    renderModal() {

        let html = `
            <div class="uie-tabs" id="main_tabs">
                <div class="uie-tab ${this.activeMainTab === "basic" ? "active" : ""}" data-main="basic">المعلومات الأساسية</div>
                <div class="uie-tab ${this.activeMainTab === "extra" ? "active" : ""}" data-main="extra">البيانات الإضافية</div>
            </div>

            <div class="uie-tab-bodies">

                <div class="uie-tab-body ${this.activeMainTab === "basic" ? "active" : ""}" data-main-body="basic">
                    ${this.renderBasicInfo()}
                </div>

                <div class="uie-tab-body ${this.activeMainTab === "extra" ? "active" : ""}" data-main-body="extra">
                    ${this.renderExtraInfo()}
                </div>

            </div>
        `;

        UIEModal.open({
            title: "➕ مورد جديد",
            size: "xl",
            closeOnBg: false,
            body: html,
            footer: this.renderFooter(),
            onSubmit: () => SupplierAddModal.save()
        });

        this.attachMainTabEvents();
        this.attachGroupTabEvents();
        this.attachTableEvents();

        setTimeout(() => {
            const slider = document.getElementById("group_tabs");
            if (slider) slider.scrollLeft = this.savedGroupScroll;
        }, 0);

        // 🔥 لازم يكون آخر شي — بعد ما كل العناصر تنرسم
        setTimeout(() => this.restoreState(), 0);
    },
/* ============================================================
         SAVE STATE BEFORE RENDER
    ============================================================ */
    saveState() {
        this.formState = {};

        // basic fields
        document.querySelectorAll("input[id^='sup_'], textarea[id^='sup_']").forEach(el => {
            this.formState[el.id] = el.value;
        });

        // dynamic fields
        this.formState.dynamic = this.collectDynamic();
    },

/* ============================================================
         RESTORE STATE AFTER RENDER
    ============================================================ */
    restoreState() {
        if (!this.formState) return;

        // basic fields
        Object.keys(this.formState).forEach(key => {
            if (key === "dynamic") return;
            const el = document.getElementById(key);
            if (el) el.value = this.formState[key];
        });

        // dynamic fields
        const dyn = this.formState.dynamic || {};

        Object.keys(dyn).forEach(key => {
            const val = dyn[key];

            // table
            if (Array.isArray(val)) {

                const tableField = this.fieldsMap[key];
                if (!tableField || !tableField.columns) return;

                const tbody = document.querySelector(`table[data-table="dyn_${key}"] tbody`);
                if (!tbody) return;

                tbody.innerHTML = "";

                val.forEach(row => {
                    const tr = document.createElement("tr");

                    tableField.columns.forEach(col => {

                        // SELECT COLUMN
                        if (col.type === "select") {
                            const opts = (col.options || [])
                                .map(o => `
                                    <option value="${o.value || o}">
                                        ${o.label_ar || o.label || o}
                                    </option>
                                `)
                                .join("");

                            tr.innerHTML += `
                                <td>
                                    <select class="uie-input table-input" data-col="${col.name}">
                                        ${opts}
                                    </select>
                                </td>
                            `;
                        }

                        // NUMBER / TEXT / OTHER
                        else {
                            tr.innerHTML += `
                                <td>
                                    <input type="${col.type || "text"}"
                                           class="uie-input table-input"
                                           data-col="${col.name}">
                                </td>
                            `;
                        }
                    });

                    tr.innerHTML += `
                        <td>
                            <button type="button" class="uie-btn uie-btn-danger remove-row"><span class="uie-icon uie-icon-sm" data-icon="x"></span></button>
                        </td>
                    `;

                    tbody.appendChild(tr);

                    // restore row values
                    tableField.columns.forEach(col => {
                        const input = tr.querySelector(`[data-col="${col.name}"]`);
                        if (input) input.value = row[col.name] || "";
                    });
                });

                // rebind remove-row
                tbody.querySelectorAll(".remove-row").forEach(btn => {
                    btn.onclick = () => {
                        const row = btn.closest("tr");
                        if (tbody.children.length > 1) row.remove();
                    };
                });

                return;
            }

            // normal dynamic field
            const el = document.getElementById("dyn_" + key);
            if (el) el.value = val;
        });
    },
        
/* ============================================================
        BASIC INFO TAB CONTENT
        🔥 البيسك يمنع الحقول التي يجلبها الـ KG
    ============================================================ */
    renderBasicInfo() {
        const dyn = this.fieldsMap || {};

        // 🔥 الأسماء الحقيقية حسب ملف الـ KG
        const hasDynCompany      = !!dyn["legal_name"];          // ✔ يوجد بديل ديناميكي
        const hasDynLeadTime     = false;                        // ❌ لا يوجد بديل ديناميكي مستقل
        const hasDynInternalNote = false;                        // ❌ internal_notes ليس بديلاً لـ sup_notes
        const hasDynTax          = !!dyn["tax_number"];          // ✔ صحيح
        const hasDynReg          = !!dyn["registration_number"]; // ✔ صحيح
        const hasDynPayTerms     = !!dyn["payment_terms"];       // ✔ صحيح

        return `
            <div class="uie-customer-grid">

                <div class="uie-customer-column">
                    <div class="uie-section-title">المعلومات الأساسية</div>

                    ${this.input("sup_name", "اسم المورد", "اكتب اسم المورد…")}
                    ${!hasDynCompany ? this.input("sup_company", "الشركة", "اسم الشركة…") : ""}

                    <div class="uie-section-title mt-4">معلومات التواصل</div>

                    ${this.input("sup_phone", "الهاتف", "09xxxxxxxx")}
                    ${this.input("sup_email", "البريد الإلكتروني", "example@mail.com")}
                    ${this.input("sup_address", "العنوان", "المدينة، الشارع…")}
                    ${this.input("sup_contact_person", "شخص التواصل", "اسم الشخص…")}
                    ${this.input("sup_contact_phone", "هاتف شخص التواصل", "09xxxxxxxx")}

                   

                    ${!hasDynTax      ? this.input("sup_tax_number", "الرقم الضريبي", "") : ""}
                    ${!hasDynReg      ? this.input("sup_commercial_number", "السجل التجاري", "") : ""}
                    ${!hasDynPayTerms ? this.input("sup_payment_terms", "شروط الدفع", "مثال: 30 يوم") : ""}
                    

                   

                    ${this.textarea("sup_notes", "ملاحظات", "اكتب أي ملاحظات…")}
                </div>

            </div>
        `;
    },

    /* ============================================================
       FILTER GROUPS TO SHOW ONLY REAL DYNAMIC GROUPS
       🔥 استثناء فقط الحقول الأساسية الحقيقية من الديناميكية
    ============================================================ */
    filterDynamicGroups(groups) {

        const coreFields = [
            "name", "sup_name",
            "company", "sup_company",
            "phone", "sup_phone",
            "email", "sup_email",
            "address", "sup_address",
            "contact_person", "sup_contact_person",
            "contact_phone", "sup_contact_phone"
            // لا نستثني tax_number / registration_number / payment_terms / lead_time / notes من الديناميكية
        ];

        return groups
            .filter(g => !["general", "basic", "main"].includes(g.group))
            .filter(g => {
                const dynamicFields = g.fields.filter(f => !coreFields.includes(f.name));
                return dynamicFields.length > 0;
            });
    },
    
    /* ============================================================
       EXTRA INFO TAB (GROUP TABS INSIDE)
    ============================================================ */
    renderExtraInfo() {

        if (!Array.isArray(this.uiProfile) || !this.uiProfile.length) {
            return `<p class="uie-muted-text">جاري تحميل البيانات…</p>`;
        }

        const groups = this.filterDynamicGroups(this.uiProfile);

        if (!groups.length) {
            return `<p class="uie-muted-text">لا توجد بيانات إضافية.</p>`;
        }

        if (!groups.find(g => g.group === this.activeGroupTab)) {
            this.activeGroupTab = groups[0].group;
        }

        return `
            <div class="uie-tabs" id="group_tabs">
                ${groups.map(g => `
                    <div class="uie-tab ${g.group === this.activeGroupTab ? "active" : ""}" data-group="${g.group}">
                        ${g.group_label_ar || g.group_label}
                    </div>
                `).join("")}
            </div>

            <div class="uie-tab-bodies">
                ${groups.map(g => `
                    <div class="uie-tab-body ${g.group === this.activeGroupTab ? "active" : ""}" data-group-body="${g.group}">
                        ${this.renderFields(g.fields)}
                    </div>
                `).join("")}
            </div>
        `;
    },

/* ============================================================
         MAIN TAB SWITCHING
    ============================================================ */
    attachMainTabEvents() {
        document.querySelectorAll("#main_tabs .uie-tab").forEach(tab => {
            tab.addEventListener("click", () => {
                this.saveState();   // ← السطر المطلوب فقط
                this.activeMainTab = tab.dataset.main;
                this.renderModal();
            });
        });
    },

/* ============================================================
         GROUP TAB SWITCHING
    ============================================================ */
    attachGroupTabEvents() {
        document.querySelectorAll("#group_tabs .uie-tab").forEach(tab => {
            tab.addEventListener("click", () => {

                const slider = document.getElementById("group_tabs");
                this.savedGroupScroll = slider ? slider.scrollLeft : 0;

                this.saveState();   // ← السطر المطلوب فقط
                this.activeGroupTab = tab.dataset.group;

                this.renderModal();
            });
        });
    },

    /* ============================================================
       TABLE EVENTS (ADD / REMOVE ROWS)
    ============================================================ */
    attachTableEvents() {
        document.querySelectorAll(".add-row").forEach(btn => {
            btn.onclick = () => {
                const tableId = btn.dataset.table;
                const table = document.querySelector(`table[data-table="${tableId}"] tbody`);
                if (!table) return;

                const first = table.querySelector("tr");
                if (!first) return;

                const clone = first.cloneNode(true);
                clone.querySelectorAll("input, select").forEach(el => el.value = "");
                table.appendChild(clone);

                clone.querySelectorAll(".remove-row").forEach(rbtn => {
                    rbtn.onclick = () => {
                        const row = rbtn.closest("tr");
                        const tbody = row.parentNode;
                        if (tbody.children.length > 1) row.remove();
                    };
                });
            };
        });

        document.querySelectorAll(".remove-row").forEach(btn => {
            btn.onclick = () => {
                const row = btn.closest("tr");
                const tbody = row.parentNode;
                if (tbody.children.length > 1) row.remove();
            };
        });
    },

    /* ============================================================
       FIELD RENDERERS
    ============================================================ */
    renderFields(fields) {
        return fields.map(f => {
            const id = `dyn_${f.name}`;
            const label = f.label_ar || f.label;
            const placeholder = f.placeholder || "";

            if (f.type === "textarea") return this.textarea(id, label, placeholder);
            if (f.type === "number") return this.number(id, label, placeholder);
            if (f.type === "select") return this.select(id, label, f.options || []);
            if (f.type === "date") return this.date(id, label);

            if (f.type === "file") return this.file(id, label);

            if (f.type === "table") return this.table(id, label, f.columns || []);

            return this.input(id, label, placeholder);
        }).join("");
    },

    input(id, label, placeholder) {
        return `
            <div class="uie-field">
                <label>${label}</label>
                <input id="${id}" class="uie-input" placeholder="${placeholder}">
            </div>
        `;
    },

    number(id, label, placeholder) {
        return `
            <div class="uie-field">
                <label>${label}</label>
                <input id="${id}" type="number" class="uie-input" placeholder="${placeholder}">
            </div>
        `;
    },

    textarea(id, label, placeholder) {
        return `
            <div class="uie-field">
                <label>${label}</label>
                <textarea id="${id}" class="uie-input" placeholder="${placeholder}"></textarea>
            </div>
        `;
    },

    date(id, label) {
        return `
            <div class="uie-field">
                <label>${label}</label>
                <input id="${id}" type="date" class="uie-input">
            </div>
        `;
    },

    select(id, label, options) {
        return `
            <div class="uie-field">
                <label>${label}</label>
                <select id="${id}" class="uie-select">
                    ${options.map(o => `
                        <option value="${o.value || o}">
                            ${o.label_ar || o.label || o}
                        </option>
                    `).join("")}
                </select>
            </div>
        `;
    },

    file(id, label) {
        return `
            <div class="uie-field">
                <label>${label}</label>
                <input id="${id}" type="file" class="uie-input">
            </div>
        `;
    },

    table(id, label, columns) {
        const header = columns.map(c => `<th>${c.label_ar || c.label}</th>`).join("");

        const firstRow = columns.map(col => {
            if (col.type === "select") {
                const opts = (col.options || []).map(o => `
                    <option value="${o.value || o}">
                        ${o.label_ar || o.label || o}
                    `).join("");

                return `
                    <td>
                        <select class="uie-input table-input" data-col="${col.name}">
                            ${opts}
                        </select>
                    </td>
                `;
            }

            return `
                <td>
                    <input type="${col.type || "text"}" class="uie-input table-input" data-col="${col.name}">
                </td>
            `;
        }).join("");

        return `
            <div class="uie-field">
                <label>${label}</label>

                <div class="uie-table-wrapper">
                    <table class="uie-table" data-table="${id}">
                        <thead>
                            <tr>${header}<th>إزالة</th></tr>
                        </thead>

                        <tbody>
                            <tr>
                                ${firstRow}
                                <td><button type="button" class="uie-btn uie-btn-danger remove-row"><span class="uie-icon uie-icon-sm" data-icon="x"></span></button></td>
                            </tr>
                        </tbody>
                    </table>
                </div>

                <button type="button" class="uie-btn add-row" data-table="${id}">
                    ➕ إضافة صف
                </button>
            </div>
        `;
    },

    /* ============================================================
       COLLECT DATA
    ============================================================ */
    collectDynamic() {
        const result = {};

        document.querySelectorAll("[id^='dyn_']").forEach(el => {
            const key = el.id.replace("dyn_", "");
            if (el.classList.contains("table-input")) return;
            result[key] = el.value.trim();
        });

        document.querySelectorAll("table[data-table]").forEach(table => {
            const tableKey = table.dataset.table.replace("dyn_", "");
            result[tableKey] = [];

            table.querySelectorAll("tbody tr").forEach(row => {
                const rowData = {};
                row.querySelectorAll(".table-input").forEach(input => {
                    const col = input.dataset.col;
                    rowData[col] = input.value;
                });
                result[tableKey].push(rowData);
            });
        });

        return result;
    },

    /* ============================================================
       SAVE SUPPLIER
       🔥 دعم اختفاء بعض الحقول من البيسك إذا كانت ديناميكية
    ============================================================ */
    save() {
        const getVal = (id) => {
            const el = document.getElementById(id);
            return el ? el.value.trim() : "";
        };

        const payload = {
            name:              getVal("sup_name"),
            company:           getVal("sup_company"),
            phone:             getVal("sup_phone"),
            email:             getVal("sup_email"),
            address:           getVal("sup_address"),
            contact_person:    getVal("sup_contact_person"),
            contact_phone:     getVal("sup_contact_phone"),
            tax_number:        getVal("sup_tax_number"),
            commercial_number: getVal("sup_commercial_number"),
            payment_terms:     getVal("sup_payment_terms"),
            supply_time:       getVal("sup_supply_time"),
            notes:             getVal("sup_notes"),
            dynamic:           this.collectDynamic()
        };

        if (!payload.name) {
            UIE.toast.error("اسم المورد مطلوب");
            return;
        }

        fetch("/suppliers/api/add", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        })
        .then(r => r.json())
        .then(res => {
            if (res.ok) {
                UIE.toast.success("تم إضافة المورد بنجاح");
                UIEModal.close();
                if (window.suppliersListing) suppliersListing.load();
            } else {
                UIE.toast.error("حدث خطأ أثناء الحفظ");
            }
        });
    },

    renderFooter() {
        return [
            { label: "إلغاء", type: "light", action: "close" },
            { label: "حفظ", type: "primary", action: "submit" }
        ];
    }
};