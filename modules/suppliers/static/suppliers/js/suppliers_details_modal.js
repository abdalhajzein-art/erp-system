/* ============================================================
   SUPPLIER DETAILS MODAL — FINAL VERSION (UI PROFILE BASED)
============================================================ */

const SupplierDetailsModal = {
    currentId: null,
    reportLoaded: false,
    uiProfile: null,
    fieldsMap: {},

    async open(id) {
        this.currentId = id;
        this.reportLoaded = false;
        this.uiProfile = null;
        this.fieldsMap = {};

        UIEModal.open({
            title: "تفاصيل المورد",
            body: `
                <div class="supplier-details-modal">
                    <div class="sdm-loading">جاري تحميل البيانات…</div>
                </div>
            `,
            footer: [],
            size: "lg",
            mode: "center",
            class: ""
        });

        try {
            const tplRes = await fetch("/suppliers/details-modal-template");
            if (!tplRes.ok) throw new Error(`Details template request failed (${tplRes.status})`);
            const body = document.querySelector("#uie-modal-body");
            if (!body) throw new Error("Supplier details modal body is missing");
            body.innerHTML = await tplRes.text();

            await this.loadUIProfile();
            await this.loadAll(id);
        } catch (error) {
            console.error("Supplier details modal failed to open:", error);
            const body = document.querySelector("#uie-modal-body");
            if (body) {
                body.innerHTML = `
                    <div class="supplier-details-modal">
                        <div class="sdm-empty">تعذّر تحميل تفاصيل المورد. أعد المحاولة.</div>
                    </div>
                `;
            }
        }
    },

    /* ============================================================
       LOAD SUPPLIER UI PROFILE (SAME SOURCE AS ADD MODAL)
    ============================================================ */
    async loadUIProfile() {
        try {
            const res = await fetch("/suppliers/api/ui-profile");
            const json = await res.json();

            if (!json.ok) {
                console.error("Failed to load supplier UI profile");
                return;
            }

            const ui = json.supplier_ui_profile || {};
            const fields = json.fields || [];

            fields.forEach(f => {
                if (!f.group) f.group = "general";
            });

            this.fieldsMap = {};
            fields.forEach(f => {
                this.fieldsMap[f.name] = f;
            });

            this.uiProfile = (ui.order || [])
                .filter(groupKey => !["documents", "general", "basic", "main"].includes(groupKey))
                .map(groupKey => ({
                    group: groupKey,
                    group_label: ui.groups[groupKey],
                    group_label_ar: ui.groups[groupKey],
                    fields: fields.filter(f => f.group === groupKey)
                }));

        } catch (e) {
            console.error("Error loading supplier UI profile", e);
        }
    },

    /* ============================================================
       LOAD ALL BASIC DATA
    ============================================================ */
    async loadAll(id) {
        try {
            const detailsRes = await fetch(`/suppliers/api/details/${id}`);
            if (!detailsRes.ok) throw new Error(`Supplier details request failed (${detailsRes.status})`);
            const details = await detailsRes.json();
            if (!details.ok) throw new Error(details.msg || "Supplier details were unavailable");

            const supplier = details.supplier || details;
            let files = [];
            let filesError = false;
            try {
                const filesRes = await fetch(`/api/files/supplier/${id}`);
                if (!filesRes.ok) throw new Error(`Supplier files request failed (${filesRes.status})`);
                const filesJson = await filesRes.json();
                if (!filesJson.ok) throw new Error(filesJson.error || "Supplier files were unavailable");
                files = filesJson.files || [];
            } catch (error) {
                filesError = true;
                console.error("Supplier attachments failed to load:", error);
            }

            this.render(supplier, files, filesError);

        } catch (e) {
            console.error("Supplier details failed to load:", e);
            const body = document.querySelector("#uie-modal-body");
            if (body) {
                body.innerHTML = `
                    <div class="supplier-details-modal">
                        <div class="sdm-empty">حدث خطأ أثناء تحميل البيانات.</div>
                    </div>
                `;
            }
        }
    },

    render(supplier, files, filesError = false) {
        const body = document.querySelector("#uie-modal-body");
        if (!body) return;

        body.querySelector('[data-pane="basic"]').innerHTML   = this.renderBasicTab(supplier);
        body.querySelector('[data-pane="files"]').innerHTML   = this.renderFilesTab(files, filesError);
        body.querySelector('[data-pane="actions"]').innerHTML = this.renderActionsTab(supplier);

        // تبويب الحقول الإضافية — النسخة الذكية
        const dynPane = body.querySelector('[data-pane="dynamic"]');
        if (dynPane) {
            dynPane.innerHTML = this.renderDynamicTab(supplier);
        }

        this.bindTabEvents();
        this.bindActions(supplier);
        this.bindFileUpload(supplier.id);
    },

    /* ============================================================
       BASIC TAB
    ============================================================ */
    renderBasicTab(s) {
        return `
            <div class="sdm-fields">

                <div class="sdm-field">
                    <div class="sdm-field-label">الاسم</div>
                    <div class="sdm-field-value">${s.name}</div>
                </div>

                <div class="sdm-field">
                    <div class="sdm-field-label">الهاتف</div>
                    <div class="sdm-field-value">${s.phone || "-"}</div>
                </div>

                <div class="sdm-field">
                    <div class="sdm-field-label">البريد الإلكتروني</div>
                    <div class="sdm-field-value">${s.email || "-"}</div>
                </div>

                <div class="sdm-field">
                    <div class="sdm-field-label">العنوان</div>
                    <div class="sdm-field-value">${s.address || "-"}</div>
                </div>

                <div class="sdm-field">
                    <div class="sdm-field-label">نوع المورد</div>
                    <div class="sdm-field-value">${s.type || "-"}</div>
                </div>

                <div class="sdm-field">
                    <div class="sdm-field-label">الحالة</div>
                    <div class="sdm-field-value">${s.status || "-"}</div>
                </div>

                <div class="sdm-field">
                    <div class="sdm-field-label">الوسوم</div>
                    <div class="sdm-field-value">${s.tags || "-"}</div>
                </div>

                <div class="sdm-field">
                    <div class="sdm-field-label">الدرجة</div>
                    <div class="sdm-field-value">${s.grade?.toUpperCase() || "-"}</div>
                </div>

                <div class="sdm-field" style="grid-column: span 2;">
                    <div class="sdm-field-label">ملاحظات</div>
                    <div class="sdm-field-value">${s.notes || "-"}</div>
                </div>

                <div class="sdm-field">
                    <div class="sdm-field-label">تاريخ الإنشاء</div>
                    <div class="sdm-field-value">${s.created_at}</div>
                </div>

                <div class="sdm-field">
                    <div class="sdm-field-label">آخر تعديل</div>
                    <div class="sdm-field-value">${s.updated_at}</div>
                </div>

            </div>
        `;
    },

    /* ============================================================
       FILES TAB
    ============================================================ */
    renderFilesTab(files, filesError = false) {
        const list = filesError
            ? `<div class="sdm-empty">تعذّر تحميل الملفات؛ قد لا تتوفر لك صلاحية عرض المرفقات.</div>`
            : files.length
            ? files.map(f => `
                <div class="sdm-file-item">
                    <div class="sdm-file-main">
                        <span><span class="uie-icon uie-icon-sm" data-icon="file-text"></span></span>
                        <div>
                            <div class="sdm-file-name">${f.name}</div>
                            <div class="sdm-file-size">${f.size}</div>
                        </div>
                    </div>
                    <div class="sdm-file-actions">
                        <a href="/api/files/download/${f.id}" target="_blank">تحميل</a>
                    </div>
                </div>
            `).join("")
            : `<div class="sdm-empty">لا توجد ملفات مرفقة.</div>`;

        return `
            <div style="margin-bottom:12px;">
                <input type="file" id="sdm-file-upload" style="display:none;">
                <button class="sdm-btn primary" id="sdm-upload-btn"><span class="uie-icon uie-icon-sm" data-icon="upload"></span> رفع ملف</button>
            </div>

            <div class="sdm-files-list">${list}</div>
        `;
    },

    bindFileUpload(supplierId) {
        const uploadBtn = document.getElementById("sdm-upload-btn");
        const fileInput = document.getElementById("sdm-file-upload");

        if (!uploadBtn || !fileInput) return;

        uploadBtn.onclick = () => fileInput.click();

        fileInput.onchange = async () => {
            const file = fileInput.files[0];
            if (!file) return;

            const formData = new FormData();
            formData.append("file", file);

            await fetch(`/api/files/supplier/${supplierId}/upload`, {
                method: "POST",
                body: formData
            });

            this.loadAll(supplierId);
        };
    },

    /* ============================================================
       ACTIONS TAB
    ============================================================ */
    renderActionsTab(s) {
        return `
            <div class="sdm-actions">

                <button class="sdm-btn primary" data-action="edit">
                    ✏️ تعديل المورد
                </button>

                <button class="sdm-btn danger" data-action="delete">
                    🗑️ حذف المورد
                </button>

                <button class="sdm-btn" data-action="open-page">
                    🧭 فتح صفحة المورد الكاملة
                </button>

                <button class="sdm-btn" data-action="add-file">
                    📤 إضافة ملف
                </button>

            </div>
        `;
    },

    bindActions(s) {
        const body = document.querySelector("#uie-modal-body");
        if (!body) return;

        body.querySelector('[data-action="edit"]').onclick = () => {
            SupplierEditModal.openById(s.id);
        };

        body.querySelector('[data-action="delete"]').onclick = () => {
            UIEDeleteModal.afterDelete = () => {
                UIEModal.close();
                suppliersListing.load();
            };
            UIEDeleteModal.open(s.id, s.name);
        };

        body.querySelector('[data-action="open-page"]').onclick = () => {
            window.location.href = `/suppliers/view_full/${s.id}`;
        };

        body.querySelector('[data-action="add-file"]').onclick = () => {
            document.getElementById("sdm-file-upload").click();
        };
    },

/* ============================================================
       DYNAMIC FIELDS — SHOW ONLY WHAT WAS ACTUALLY SAVED
    ============================================================ */
    renderDynamicTab(supplier) {
        const dynamic = supplier.dynamic || supplier.dynamic_fields || {};

        // إذا ما في ديناميكية محفوظة
        if (!Object.keys(dynamic).length) {
            return `<div class="sdm-empty">لا توجد بيانات إضافية.</div>`;
        }

        let html = "";

        Object.keys(dynamic).forEach(key => {
            const rawValue = dynamic[key];
            if (rawValue === undefined || rawValue === null || rawValue === "") return;

            // جلب تعريف الحقل من الـ UI Profile (اختياري)
            const field = this.fieldsMap?.[key] || {};
            const label = field.label_ar || field.label || key;
            const type = field.type || "text";

            let formatted = rawValue;

            // رقم
            if (type === "number") {
                const n = Number(rawValue);
                formatted = isNaN(n) ? rawValue : n.toLocaleString("ar-SY");
            }

            // تاريخ
            if (type === "date" || type === "datetime") {
                const d = new Date(rawValue);
                formatted = isNaN(d.getTime())
                    ? rawValue
                    : d.toLocaleDateString("ar-SY");
            }

            // Boolean
            if (type === "boolean") {
                formatted = rawValue ? "نعم" : "لا";
            }

            // Select
            if (type === "select" && field.options?.length) {
                const opt = field.options.find(o => o.value == rawValue);
                formatted = opt ? (opt.label_ar || opt.label) : rawValue;
            }

            // جدول
            if (Array.isArray(rawValue)) {
                if (!rawValue.length) return;

                formatted = `
                    <table class="sdm-table">
                        <thead>
                            <tr>
                                ${field.columns.map(c => `
                                    <th>${c.label_ar || c.label}</th>
                                `).join("")}
                            </tr>
                        </thead>
                        <tbody>
                            ${rawValue.map(row => `
                                <tr>
                                    ${field.columns.map(c => {
                                        const colValue = row[c.name];

                                        if (c.type === "select" && c.options?.length) {
                                            const opt = c.options.find(o => o.value == colValue);
                                            return `<td>${opt ? (opt.label_ar || opt.label) : "-"}</td>`;
                                        }

                                        if (c.type === "number") {
                                            const n = Number(colValue);
                                            return `<td>${isNaN(n) ? "-" : n.toLocaleString("ar-SY")}</td>`;
                                        }

                                        return `<td>${colValue || "-"}</td>`;
                                    }).join("")}
                                </tr>
                            `).join("")}
                        </tbody>
                    </table>
                `;
            }

            html += `
                <div class="sdm-field smart-field">
                    <div class="sdm-field-label">
                        <span class="smart-icon"><span class="uie-icon uie-icon-sm" data-icon="settings"></span></span>
                        ${label}
                    </div>
                    <div class="sdm-field-value">${formatted}</div>
                </div>
            `;
        });

        return html;
    },

/* ============================================================
        REPORTS TAB
    ============================================================ */
    async loadReports(supplierId) {
        if (this.reportLoaded) return;
        this.reportLoaded = true;

        const body = document.querySelector("#uie-modal-body");
        if (!body) return;

        const loadingEl = body.querySelector(".sdm-report-loading");
        const contentEl = body.querySelector(".sdm-report-content");

        try {
            const res = await fetch(`/suppliers/api/${supplierId}/report-data`);
            const json = await res.json();

            if (!json.ok) throw new Error("failed");

            const r = json.report;

            body.querySelector("#sdm-r-total-purchases").innerText =
                r.kpis.total_purchases ?? 0;

            body.querySelector("#sdm-r-invoices-count").innerText =
                r.kpis.purchase_count ?? 0;

            body.querySelector("#sdm-r-avg-invoice").innerText =
                r.kpis.avg_order_value ?? "-";

            body.querySelector("#sdm-r-last-invoice").innerText =
                r.kpis.last_purchase || "-";

            const orders = r.orders || [];
            const tbody = body.querySelector("#sdm-last-invoices-body");
            tbody.innerHTML = "";

            if (orders.length) {
                orders.slice(0, 5).forEach(o => {
                    tbody.innerHTML += `
                        <tr>
                            <td>${o.id}</td>
                            <td>${o.date}</td>
                            <td>${o.total}</td>
                            <td>${o.status}</td>
                        </tr>
                    `;
                });
            } else {
                tbody.innerHTML = `
                    <tr>
                        <td colspan="4" style="text-align:center; color:#777;">
                            لا توجد مشتريات
                        </td>
                    </tr>
                `;
            }

            /* ----------------------------------------------------
                🔥 عرض الحقول الديناميكية (ديناميكي بالكامل)
            ---------------------------------------------------- */
            const dynContainer = body.querySelector("#sdm-dynamic-groups");
            dynContainer.innerHTML = "";

            const dyn = r.dynamic || [];

            if (!dyn.length) {
                dynContainer.innerHTML = `
                    <div class="sdm-empty">لا توجد بيانات إضافية.</div>
                `;
            } else {
                dyn.forEach(f => {
                    const prettyKey = f.key
                        .replace(/_/g, " ")
                        .replace(/\b\w/g, c => c.toUpperCase());

                    dynContainer.innerHTML += `
                        <div class="sdm-field">
                            <div class="sdm-field-label">${prettyKey}</div>
                            <div class="sdm-field-value">${this.formatDynamicValue(f)}</div>
                        </div>
                    `;
                });
            }

            /* ---------------------------------------------------- */

            loadingEl.style.display = "none";
            contentEl.style.display = "block";

        } catch (e) {
            loadingEl.innerHTML = `<div class="sdm-empty">تعذّر تحميل التقارير.</div>`;
        }
    },

    formatDynamicValue(f) {
        const v = f.value;

        if (Array.isArray(v) && typeof v[0] === "object") {
            return `<pre>${JSON.stringify(v, null, 2)}</pre>`;
        }

        if (Array.isArray(v)) {
            return v.join(", ");
        }

        if (typeof v === "object" && v !== null) {
            return `<pre>${JSON.stringify(v, null, 2)}</pre>`;
        }

        return v || "-";
    },

    /* ============================================================
       TABS
    ============================================================ */
    bindTabEvents() {
        const body = document.querySelector("#uie-modal-body");
        if (!body) return;

        const tabs = body.querySelectorAll(".sdm-tab");
        const panes = body.querySelectorAll(".sdm-pane");

        tabs.forEach(tab => {
            tab.onclick = async () => {
                const target = tab.dataset.tab;

                tabs.forEach(t => t.classList.remove("active"));
                panes.forEach(p => p.classList.remove("active"));

                tab.classList.add("active");
                body.querySelector(`.sdm-pane[data-pane="${target}"]`).classList.add("active");

                if (target === "reports") {
                    await this.loadReports(this.currentId);

                    const excelBtn = document.getElementById("sdm-export-excel");
                    if (excelBtn) {
                        excelBtn.onclick = () =>
                            exportSupplierExcel(this.currentId);
                    }
                    // المرحلة 6: زر PDF يفتح كشف حساب المورد القابل للطباعة
                    const pdfBtn = document.getElementById("sdm-export-pdf");
                    if (pdfBtn) {
                        pdfBtn.onclick = () =>
                            window.open(`/print/supplier-statement/${this.currentId}`, "_blank");
                    }
                }
            };
        });
    }
};