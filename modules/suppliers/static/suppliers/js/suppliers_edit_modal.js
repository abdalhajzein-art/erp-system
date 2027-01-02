/* ============================================================
   SUPPLIER EDIT MODAL — SAME ENGINE AS ADD MODAL
============================================================ */

window.SupplierEditModal = {

    id: null,
    uiProfile: [],
    fieldsMap: {},
    activeMainTab: "basic",
    activeGroupTab: null,
    savedGroupScroll: 0,
    formState: {},

    supplierData: null,
    files: [],
    documentFieldNames: [],

    /* ============================================================
       OPEN MODAL
    ============================================================ */
    open(id) {
        this.id = id;
        this.uiProfile = [];
        this.fieldsMap = {};
        this.activeMainTab = "basic";
        this.activeGroupTab = null;
        this.savedGroupScroll = 0;
        this.formState = {};
        this.supplierData = null;
        this.files = [];
        this.documentFieldNames = [];

        UIEModal.open({
            title: "✏️ تعديل مورد",
            size: "xl",
            closeOnBg: false,
            body: `<div class="uie-customer-modal"><p>جاري تحميل البيانات…</p></div>`
        });

        this.loadUIProfile();
    },

    /* ============================================================
       LOAD UI PROFILE (IDENTICAL TO ADD MODAL من حيث المصدر)
    ============================================================ */
    loadUIProfile() {
        fetch("/suppliers/api/ui-profile")
            .then(r => r.json())
            .then(res => {
                if (!res || !res.ok) {
                    if (window.UIE && UIE.toast) UIE.toast.error("تعذّر تحميل الحقول الديناميكية — تم فتح التعديل الأساسي");
                    this.uiProfile = [];
                    this.fieldsMap = {};
                    this.documentFieldNames = [];
                    this.activeGroupTab = null;
                    this.loadSupplierData();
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

                // أسماء الوثائق الرسمية (للتفريق بينها وبين الوثائق الإضافية)
                this.documentFieldNames = fields
                    .filter(f => f.group === "documents" && f.type === "file")
                    .map(f => f.name);

                // في التعديل: نُبقي documents، ونبني الـ profile كامل
                this.uiProfile = (Array.isArray(ui.order) ? ui.order : [])
                    .map(groupKey => ({
                        group: groupKey,
                        group_label: uiGroups[groupKey] || groupKey,
                        group_label_ar: uiGroups[groupKey] || groupKey,
                        fields: fields.filter(f => f.group === groupKey)
                    }));

                this.activeGroupTab = this.uiProfile.length ? this.uiProfile[0].group : null;

                this.loadSupplierData();
            })
            .catch(() => {
                if (window.UIE && UIE.toast) UIE.toast.error("تعذّر تحميل الحقول الديناميكية — تم فتح التعديل الأساسي");
                this.uiProfile = [];
                this.fieldsMap = {};
                this.documentFieldNames = [];
                this.activeGroupTab = null;
                this.loadSupplierData();
            });
    },

    /* ============================================================
       LOAD SUPPLIER DATA
    ============================================================ */
    loadSupplierData() {
        fetch(`/suppliers/api/details/${this.id}`)
            .then(r => r.json())
            .then(res => {

                if (!res.ok) {
                    UIE.toast.error("تعذّر تحميل بيانات المورد");
                    return;
                }

                this.supplierData = res.supplier;
                this.loadFiles();
            });
    },

    /* ============================================================
       LOAD SUPPLIER FILES
    ============================================================ */
    loadFiles() {
        fetch(`/api/files/supplier/${this.id}`)
            .then(r => r.json())
            .then(res => {
                this.files = res.ok ? (res.files || []) : [];
                this.renderModal();
            })
            .catch(() => {
                this.files = [];
                this.renderModal();
            });
    },

    /* ============================================================
       FILTER GROUPS TO SHOW ONLY REAL DYNAMIC GROUPS
       (نفس منطق مودال الإضافة تقريباً، مع إبقاء documents)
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
       SAVE STATE BEFORE RENDER
    ============================================================ */
    saveState() {
        this.formState = this.formState || {};

        // basic fields (sup_*)
        document.querySelectorAll("input[id^='sup_'], textarea[id^='sup_']").forEach(el => {
            this.formState[el.id] = el.value;
        });

        // dynamic fields + tables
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
                        const body = row.parentNode;
                        if (body.children.length > 1) row.remove();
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
       RENDER FULL MODAL
    ============================================================ */
    renderModal() {
        const d = this.supplierData || {};
        const dyn = d.dynamic_fields || {};

        let html = `
            <div class="uie-tabs" id="main_tabs">
                <div class="uie-tab ${this.activeMainTab === "basic" ? "active" : ""}" data-main="basic">المعلومات الأساسية</div>
                <div class="uie-tab ${this.activeMainTab === "extra" ? "active" : ""}" data-main="extra">البيانات الإضافية</div>
            </div>

            <div class="uie-tab-bodies">

                <div class="uie-tab-body ${this.activeMainTab === "basic" ? "active" : ""}" data-main-body="basic">
                    ${this.renderBasicInfo(d)}
                </div>

                <div class="uie-tab-body ${this.activeMainTab === "extra" ? "active" : ""}" data-main-body="extra">
                    ${this.renderExtraInfo(dyn)}
                </div>

            </div>
        `;

        UIEModal.open({
            title: "✏️ تعديل مورد",
            size: "xl",
            closeOnBg: false,
            body: html,
            footer: this.renderFooter(),
            onSubmit: SupplierEditModal.save.bind(SupplierEditModal)
        });

        setTimeout(() => {
            this.attachMainTabEvents();
            this.attachGroupTabEvents();
            this.attachTableEvents();

            const slider = document.getElementById("group_tabs");
            if (slider) slider.scrollLeft = this.savedGroupScroll;

            // استرجاع الحالة بعد ما كل شي يترسم
            this.restoreState();
        }, 0);
    },

    /* ============================================================
        BASIC INFO TAB (مثل الإضافة لكن مع Prefill + استثناء حقول الـ KG)
    ============================================================ */
    renderBasicInfo(d) {
        const dynFields = this.fieldsMap || {};

        // 🔥 نفس منطق الإضافة تماماً
        const hasDynCompany      = !!dynFields["legal_name"];          // ✔ يوجد بديل ديناميكي
        const hasDynLeadTime     = false;                              // ❌ لا يوجد بديل ديناميكي مستقل
        const hasDynInternalNote = false;                              // ❌ internal_notes ليس بديلاً لـ sup_notes
        const hasDynTax          = !!dynFields["tax_number"];          // ✔ صحيح
        const hasDynReg          = !!dynFields["registration_number"]; // ✔ صحيح
        const hasDynPayTerms     = !!dynFields["payment_terms"];       // ✔ صحيح

        return `
            <div class="uie-customer-grid">

                <div class="uie-customer-column">
                    <div class="uie-section-title">المعلومات الأساسية</div>

                    ${this.input("sup_name", "اسم المورد", d.name || "")}
                    ${!hasDynCompany ? this.input("sup_company", "الشركة", d.company || "") : ""}

                    <div class="uie-section-title mt-4">معلومات التواصل</div>

                    ${this.input("sup_phone", "الهاتف", d.phone || "")}
                    ${this.input("sup_email", "البريد الإلكتروني", d.email || "")}
                    ${this.input("sup_address", "العنوان", d.address || "")}
                    ${this.input("sup_contact_person", "شخص التواصل", d.contact_person || "")}
                    ${this.input("sup_contact_phone", "هاتف شخص التواصل", d.contact_phone || "")}

                    <div class="uie-section-title mt-4">معلومات تجارية</div>

                    ${!hasDynTax      ? this.input("sup_tax_number", "الرقم الضريبي", d.tax_number || "") : ""}
                    ${!hasDynReg      ? this.input("sup_commercial_number", "السجل التجاري", d.commercial_number || "") : ""}
                    ${!hasDynPayTerms ? this.input("sup_payment_terms", "شروط الدفع", d.payment_terms || "") : ""}

                    <!-- الملاحظات تبقى لأنها ليست ديناميكية -->
                    ${this.textarea("sup_notes", "ملاحظات", d.notes || "")}
                </div>

            </div>
        `;
    },

    /* ============================================================
       EXTRA INFO TAB (GROUP SLIDER)
    ============================================================ */
    renderExtraInfo(dynamic) {

        let groups = this.filterDynamicGroups(this.uiProfile);

        if (!groups.length) {
            return `<p class="uie-muted-text">لا توجد بيانات إضافية.</p>`;
        }

        if (!groups.find(g => g.group === this.activeGroupTab)) {
            this.activeGroupTab = groups.length ? groups[0].group : null;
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
                        ${g.group === "documents"
                            ? this.renderDocumentsGroup(g.fields)
                            : this.renderFieldsPrefilled(g.fields, dynamic)
                        }
                    </div>
                `).join("")}
            </div>
        `;
    },

    /* ============================================================
       PREFILLED FIELDS (EDIT MODE)
    ============================================================ */
    renderFieldsPrefilled(fields, dynamic) {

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

        fields = fields.filter(f => !coreFields.includes(f.name));

        return fields.map(f => {
            const id = `dyn_${f.name}`;
            const label = f.label_ar || f.label;
            const value = dynamic[f.name] ?? "";

            if (f.type === "textarea") return this.textarea(id, label, value);
            if (f.type === "number")   return this.number(id, label, value);
            if (f.type === "select")   return this.select(id, label, f.options || [], value);
            if (f.type === "date")     return this.date(id, label, value);
            if (f.type === "file")     return this.file(id, label);

            if (f.type === "table")    return this.tablePrefilled(id, label, f.columns, value);

            return this.input(id, label, value);
        }).join("");
    },

    /* ============================================================
       PREFILLED TABLES
    ============================================================ */
    tablePrefilled(id, label, columns, rows) {
        rows = Array.isArray(rows) ? rows : [];

        const header = columns.map(c => `<th>${c.label_ar || c.label}</th>`).join("");

        const renderRow = (row = {}) => {
            return `
                <tr>
                    ${columns.map(col => {
                        const val = row[col.name] || "";

                        if (col.type === "select") {
                            const opts = (col.options || []).map(o => `
                                <option value="${o.value || o}" ${val == (o.value || o) ? "selected" : ""}>
                                    ${o.label_ar || o.label || o}
                                </option>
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
                                <input type="${col.type || "text"}" class="uie-input table-input"
                                    data-col="${col.name}" value="${val}">
                            </td>
                        `;
                    }).join("")}
                    <td><button type="button" class="uie-btn uie-btn-danger remove-row"><span class="uie-icon uie-icon-sm" data-icon="x"></span></button></td>
                </tr>
            `;
        };

        return `
            <div class="uie-field">
                <label>${label}</label>

                <div class="uie-table-wrapper">
                    <table class="uie-table" data-table="${id}">
                        <thead>
                            <tr>${header}<th>إزالة</th></tr>
                        </thead>

                        <tbody>
                            ${rows.length ? rows.map(r => renderRow(r)).join("") : renderRow()}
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
       DOCUMENTS GROUP
    ============================================================ */
    renderDocumentsGroup(fields) {
        const officialDocs = fields.filter(f => f.type === "file");

        const findFile = (docName) => {
            return this.files.find(f => f.name.split(".")[0] === docName);
        };

        const extraFiles = this.files.filter(f => {
            const base = f.name.split(".")[0];
            return !this.documentFieldNames.includes(base);
        });

        let html = `
            <div class="uie-section-title">الوثائق المطلوبة</div>
        `;

        html += officialDocs.map(f => {
            const docName = f.name;
            const label = f.label_ar || f.label;
            const existing = findFile(docName);

            if (existing) {
                return `
                    <div class="uie-field">
                        <label>${label}</label>
                        <div class="d-flex align-items-center gap-2">
                            <span class="uie-badge uie-badge-success">مرفوعة</span>
                            <span class="uie-muted-text">${existing.name}</span>
                            <button class="uie-btn uie-btn-light" onclick="window.open('${existing.url}','_blank')"><span class="uie-icon uie-icon-sm" data-icon="eye"></span> عرض</button>
                            <button class="uie-btn uie-btn-danger" onclick="SupplierEditModal.deleteFile('${existing.id}')"><span class="uie-icon uie-icon-sm" data-icon="trash"></span> حذف</button>
                        </div>
                    </div>
                `;
            }

            return `
                <div class="uie-field">
                    <label>${label}</label>
                    <input type="file" class="uie-input"
                        onchange="SupplierEditModal.uploadOfficialDoc('${docName}', this.files[0]); this.value='';">
                </div>
            `;
        }).join("");

        html += `
            <div class="uie-section-title mt-4">وثائق إضافية</div>
        `;

        if (!extraFiles.length) {
            html += `<p class="uie-muted-text">لا توجد وثائق إضافية.</p>`;
        } else {
            html += `
                <ul class="uie-list">
                    ${extraFiles.map(f => `
                        <li class="d-flex align-items-center gap-2">
                            <span>${f.name}</span>
                            <button class="uie-btn uie-btn-light" onclick="window.open('${f.url}','_blank')"><span class="uie-icon uie-icon-sm" data-icon="eye"></span> عرض</button>
                            <button class="uie-btn uie-btn-danger" onclick="SupplierEditModal.deleteFile('${f.id}')"><span class="uie-icon uie-icon-sm" data-icon="trash"></span> حذف</button>
                        </li>
                    `).join("")}
                </ul>
            `;
        }

        html += `
            <button class="uie-btn mt-2" onclick="document.getElementById('extra_doc_input').click()"><span class="uie-icon uie-icon-sm" data-icon="plus"></span> إضافة وثيقة جديدة</button>
            <input id="extra_doc_input" type="file" hidden
                 onchange="SupplierEditModal.uploadExtraDoc(this.files[0]); this.value='';">
        `;

        return html;
    },

    /* ============================================================
       FILE ACTIONS
    ============================================================ */
    uploadOfficialDoc(docKey, file) {
        if (!file) return;

        const fd = new FormData();
        fd.append("file", file);

        fetch(`/api/files/supplier/${this.id}/upload`, {
            method: "POST",
            body: fd
        })
        .then(r => r.json())
        .then(res => {
            if (res.ok) {
                UIE.toast.success("تم رفع الوثيقة");
                this.loadFiles();
            } else {
                UIE.toast.error("فشل رفع الوثيقة");
            }
        });
    },

    uploadExtraDoc(file) {
        if (!file) return;

        const fd = new FormData();
        fd.append("file", file);

        fetch(`/api/files/supplier/${this.id}/upload`, {
            method: "POST",
            body: fd
        })
        .then(r => r.json())
        .then(res => {
            if (res.ok) {
                UIE.toast.success("تم رفع الوثيقة الإضافية");
                this.loadFiles();
            } else {
                UIE.toast.error("فشل رفع الوثيقة");
            }
        });
    },

    async deleteFile(fileId) {
        if (!(window.UIE && window.UIE.confirm ? await window.UIE.confirm({ message: "هل تريد حذف هذه الوثيقة؟", danger: true }) : window.confirm("هل تريد حذف هذه الوثيقة؟"))) return;

        fetch(`/api/files/${fileId}`, {
            method: "DELETE"
        })
        .then(r => r.json())
        .then(res => {
            if (res.ok) {
                UIE.toast.success("تم حذف الوثيقة");
                this.loadFiles();
            } else {
                UIE.toast.error("فشل حذف الوثيقة");
            }
        });
    },

    /* ============================================================
       FIELD RENDERERS
    ============================================================ */
    input(id, label, value = "") {
        return `
            <div class="uie-field">
                <label>${label}</label>
                <input id="${id}" class="uie-input" value="${value}">
            </div>
        `;
    },

    number(id, label, value = "") {
        return `
            <div class="uie-field">
                <label>${label}</label>
                <input id="${id}" type="number" class="uie-input" value="${value}">
            </div>
        `;
    },

    textarea(id, label, value = "") {
        return `
            <div class="uie-field">
                <label>${label}</label>
                <textarea id="${id}" class="uie-input">${value}</textarea>
            </div>
        `;
    },

    date(id, label, value = "") {
        return `
            <div class="uie-field">
                <label>${label}</label>
                <input id="${id}" type="date" class="uie-input" value="${value}">
            </div>
        `;
    },

    select(id, label, options, value) {
        return `
            <div class="uie-field">
                <label>${label}</label>
                <select id="${id}" class="uie-select">
                    ${options.map(o => {
                        const val = o.value || o;
                        const lbl = o.label_ar || o.label || o;
                        return `<option value="${val}" ${val == value ? "selected" : ""}>${lbl}</option>`;
                    }).join("")}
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

    /* ============================================================
       MAIN TAB SWITCHING
    ============================================================ */
    attachMainTabEvents() {
        document.querySelectorAll("#main_tabs .uie-tab").forEach(tab => {
            tab.addEventListener("click", () => {
                this.saveState();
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

                this.saveState();
                this.activeGroupTab = tab.dataset.group;

                this.renderModal();
            });
        });
    },

    /* ============================================================
       TABLE EVENTS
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
       SAVE SUPPLIER (PUT)
       🔥 يدعم اختفاء بعض الحقول من البيسك إذا كانت ديناميكية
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
            dynamic_fields:    this.collectDynamic()
        };

        if (!payload.name) {
            UIE.toast.error("اسم المورد مطلوب");
            return;
        }

        fetch(`/suppliers/api/update/${this.id}`, {
            method: "PUT",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        })
        .then(r => r.json())
        .then(res => {
            if (res.ok) {
                UIE.toast.success("تم حفظ التعديلات بنجاح");
                UIEModal.close();
                if (window.suppliersListing) suppliersListing.load();
            } else {
                UIE.toast.error(res.error || "حدث خطأ أثناء الحفظ");
            }
        });
    },

    /* ============================================================
       FOOTER
    ============================================================ */
    renderFooter() {
        return [
            { label: "إلغاء", type: "light", action: "close" },
            { label: "حفظ التعديلات", type: "primary", action: "submit" }
        ];
    }
};