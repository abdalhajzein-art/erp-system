/* ============================================================
   SUPPLIERS LISTING — FINAL VERSION (Dynamic + Groups + Arabic)
============================================================ */

window._archiveOpen = false;

const suppliersListing = {

    items: [],
    isLoading: false,
    apiList: "/suppliers/api/list",

    /* الآن الفلاتر تشمل الديناميكية */
    filters: { 
        search: "",
        dynamic: {}   // ← إضافة رسمية
    },

    _showAll: false,
    searchTimer: null,
    requestId: 0,

    /* UI Profile */
    uiProfile: null,
    fieldsMeta: {},
    groupsMeta: {},

    /* INIT */
    async init() {
        this.box = document.getElementById("suppliers_list");
        this.searchInput = document.getElementById("supplier_search");
        this.overviewBox = document.getElementById("suppliers_overview");

        if (!this.box || !this.searchInput || !this.overviewBox) return;

        this.box.classList.add("smart-line-list");
        this.searchInput.placeholder = "اكتب للبحث عن مورد…";

        this.searchInput.addEventListener("input", () => {
            this.filters.search = this.searchInput.value.trim();
            clearTimeout(this.searchTimer);
            this.searchTimer = setTimeout(() => this.load(), 300);
        });

        /* تحميل النتائج */
        this.load();
    },

    /* ============================================================
       LOAD SUPPLIER UI PROFILE
    ============================================================ */
    async loadUIProfile() {
        try {
            const res = await fetch("/suppliers/api/ui-profile");
            const data = await res.json();
            if (!data.ok) return;

            const ui = data.supplier_ui_profile || {};
            const fields = data.fields || [];

            this.groupsMeta = ui.groups || {};

            this.fieldsMeta = {};
            fields.forEach(f => {
                this.fieldsMeta[f.name] = {
                    label: f.label_ar || f.label || f.name,
                    type: f.type,
                    options: f.options || null,
                    columns: f.columns || null,
                    group: f.group || "general"
                };
            });

        } catch (e) {
            this.fieldsMeta = {};
            this.groupsMeta = {};
        }
    },

    /* ============================================================
       RENDER DYNAMIC FILTERS
    ============================================================ */
    renderDynamicFilters() {
        const box = document.getElementById("dynamic_filters");
        if (!box) return;

        box.innerHTML = "";

        const fields = Object.entries(this.fieldsMeta).map(([key, meta]) => ({
            key,
            label: meta.label,
            type: meta.type,
            options: meta.options
        }));

        fields.forEach(f => {
            const div = document.createElement("div");
            div.className = "dynamic-filter-box";

            /* نوع الحقل */
            if (f.type === "select" && f.options) {
                div.innerHTML = `
                    <label class="uie-filter-label">${f.label}</label>
                    <select data-field="${f.key}" class="uie-input dynamic-filter">
                        <option value="">الكل</option>
                        ${f.options.map(o => `
                            <option value="${o.value}">${o.label_ar || o.label}</option>
                        `).join("")}
                    </select>
                `;
            } 
            else {
                div.innerHTML = `
                    <label class="uie-filter-label">${f.label}</label>
                    <input 
                        type="text"
                        data-field="${f.key}"
                        class="uie-input dynamic-filter"
                        placeholder="${f.label}…"
                    >
                `;
            }

            box.appendChild(div);
        });

        this.attachDynamicFilterEvents();
    },

    /* ============================================================
       EVENTS FOR DYNAMIC FILTERS
    ============================================================ */
    attachDynamicFilterEvents() {
        document.querySelectorAll(".dynamic-filter").forEach(input => {
            input.addEventListener("input", () => {
                const field = input.dataset.field;
                const value = input.value.trim();

                this.filters.dynamic[field] = value;

                this.load();
            });
        });
    },

    /* SHOW / HIDE OVERVIEW */
    hideOverview() {
        if (this.overviewBox) this.overviewBox.style.display = "none";
    },

    showOverview() {
        if (this.overviewBox) this.overviewBox.style.display = "block";
    },

    /* ============================================================
       LOAD RESULTS — NOW WITH DYNAMIC FILTERS
    ============================================================ */
    load() {
        if (window._archiveOpen) return;
        const requestId = ++this.requestId;

        let q = (this.filters.search || "").trim();

        if (q === "عرض الكل") { this._showAll = true; q = ""; }
        else this._showAll = false;

        const params = new URLSearchParams();

        /* البحث النصي */
        if (!this._showAll && q !== "") params.append("q", q);

        Object.entries(this.filters.fixed || {}).forEach(([key, value]) => {
            if (value) params.append(key, value);
        });

        /* الفلاتر الديناميكية */
        Object.entries(this.filters.dynamic).forEach(([key, value]) => {
            if (value && value !== "") {
                params.append(`dyn_${key}`, value);
            }
        });

        const url = params.toString()
            ? `${this.apiList}?${params.toString()}`
            : this.apiList;

        this.isLoading = true;
        this.render();

        fetch(url)
            .then(r => r.json())
            .then(data => {
                if (requestId !== this.requestId) return;
                this.items = data.items || [];
                this.isLoading = false;
                this.render();
            })
            .catch(() => {
                if (requestId !== this.requestId) return;
                this.items = [];
                this.isLoading = false;
                this.render();
            });
    },

    /* ============================================================
       COMPUTE OVERVIEW STATS — FIXED DAILY SPARKLINE
    ============================================================ */
    computeOverviewStats() {
        const stats = { total: 0, newThisMonth: 0, activeCount: 0, activeRate: 0, newRate: 0, sparkCounts: {} };
        if (!this.items || !this.items.length) return stats;

        stats.total = this.items.length;

        const now = new Date();
        const month = now.getMonth();
        const year = now.getFullYear();

        this.items.forEach(s => {
            if (s.status === "active") stats.activeCount++;

            if (s.created_at) {
                let raw = s.created_at.trim().replace(" ", "T");
                if (/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/.test(raw)) raw += ":00";
                raw += "Z";

                const d = new Date(raw);
                if (!isNaN(d.getTime())) {

                    const dayKey = d.toISOString().slice(0, 10);
                    stats.sparkCounts[dayKey] = (stats.sparkCounts[dayKey] || 0) + 1;

                    if (d.getMonth() === month && d.getFullYear() === year)
                        stats.newThisMonth++;
                }
            }
        });

        stats.activeRate = Math.round((stats.activeCount / stats.total) * 100);
        stats.newRate = Math.round((stats.newThisMonth / stats.total) * 100);

        return stats;
    },

    /* ============================================================
       LINE CHART — FIXED SPARKLINE BEHAVIOR
    ============================================================ */
    drawLineChart(stats) {
        const ctx = document.getElementById("suppliersLineChart").getContext("2d");

        const labels = Object.keys(stats.sparkCounts).sort();
        const values = labels.map(k => stats.sparkCounts[k]);

        if (values.length === 1) {
            labels.push(labels[0]);
            values.push(values[0]);
        }

        const gradient = ctx.createLinearGradient(0, 0, 0, 200);
        gradient.addColorStop(0, "rgba(255,152,0,0.55)");
        gradient.addColorStop(1, "rgba(255,152,0,0)");

        (window.UIE && UIE.chart ? UIE.chart : (c,o)=>new Chart(c,o))(ctx, {
            type: "line",
            data: {
                labels,
                datasets: [{
                    data: values,
                    borderColor: "#ff9800",
                    backgroundColor: gradient,
                    borderWidth: 3,
                    tension: 0.55,
                    pointRadius: 0
                }]
            },
            options: {
                responsive: true,
                animation: { duration: 900, easing: "easeOutQuart" },
                plugins: { legend: { display: false }, tooltip: { enabled: false } },
                scales: { x: { display: false }, y: { display: false } }
            }
        });
    },

    /* RADIAL CHART */
    drawRadial(id, value, color) {
        const ctx = document.getElementById(id).getContext("2d");
        (window.UIE && UIE.chart ? UIE.chart : (c,o)=>new Chart(c,o))(ctx, {
            type: "doughnut",
            data: {
                datasets: [{
                    data: [value, 100 - value],
                    backgroundColor: [color, "#333"],
                    borderWidth: 0
                }]
            },
            options: { cutout: "70%", plugins: { legend: { display: false } } }
        });
    },

    /* OVERVIEW HTML */
    getOverviewHTML(stats) {
        const list = Array.isArray(this.items) ? this.items : [];
        const rows = list.slice(0, 12).map(s => {
            const name = s.name || ("#" + s.id);
            const phone = s.phone || "—";
            const grade = (s.grade || "c").toUpperCase();
            const st = (s.status || "active");
            const badgeStyle = st === "active"
                ? "background:rgba(16,185,129,0.16);color:#6ee7b7;"
                : "background:rgba(148,163,184,0.16);color:#cbd5e1;";
            return `<tr>
                <td><strong>${name}</strong></td>
                <td>${phone}</td>
                <td><span class="dna-badge" style="background:rgba(99,102,241,0.16);color:#a5b4fc;">فئة ${grade}</span></td>
                <td><span class="dna-badge" style="${badgeStyle}">${st === "active" ? "نشط" : st}</span></td>
                <td><button type="button" class="dna-qa-btn supplier-view-button" data-supplier-id="${s.id}" style="padding:4px 10px;font-size:12px;">عرض</button></td>
            </tr>`;
        }).join("");

        return `
        <div class="dna-panel" style="margin-bottom:14px;">
            <div class="dna-panel-head">
                <h3>ملخص تشغيلي سريع للموردين</h3>
                <span class="dna-chip">نشط ${stats.activeRate}% • جدد ${stats.newRate}%</span>
            </div>
            <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:10px;margin-bottom:14px;">
                <div class="dna-exec-kpi" style="--kpi-accent:#22d3ee;padding:11px 13px;"><div class="dna-exec-kpi-lbl">الإجمالي</div><div class="dna-exec-kpi-val" style="font-size:20px;">${stats.total}</div></div>
                <div class="dna-exec-kpi" style="--kpi-accent:#10b981;padding:11px 13px;"><div class="dna-exec-kpi-lbl">نشط</div><div class="dna-exec-kpi-val" style="font-size:20px;">${stats.activeCount}</div></div>
                <div class="dna-exec-kpi" style="--kpi-accent:#f59e0b;padding:11px 13px;"><div class="dna-exec-kpi-lbl">موردون جدد</div><div class="dna-exec-kpi-val" style="font-size:20px;">${stats.newThisMonth}</div></div>
                <div class="dna-exec-kpi" style="--kpi-accent:#6366f1;padding:11px 13px;"><div class="dna-exec-kpi-lbl">نسبة النشط</div><div class="dna-exec-kpi-val" style="font-size:20px;">${stats.activeRate}%</div></div>
            </div>
            ${rows ? `<div class="table-wrapper"><table><thead><tr><th>المورد</th><th>الهاتف</th><th>التصنيف</th><th>الحالة</th><th>إجراء</th></tr></thead><tbody>${rows}</tbody></table></div>` : `<div style="text-align:center;color:#94a3b8;padding:14px;font-size:13px;">ابدأ بإضافة مورد جديد أو استخدم البحث أعلاه لعرض القائمة الكاملة.</div>`}
        </div>
        `;
    },

    /* RENDER OVERVIEW */
    renderOverview() {
        const stats = this.computeOverviewStats();
        this.overviewBox.innerHTML = this.getOverviewHTML(stats);
        this.overviewBox.querySelectorAll(".supplier-view-button").forEach(button => {
            button.addEventListener("click", () => {
                SupplierDetailsModal.open(Number(button.dataset.supplierId));
            });
        });

        requestAnimationFrame(() => {
            if (document.getElementById("suppliersLineChart")) this.drawLineChart(stats);
            if (document.getElementById("radialNewSup")) this.drawRadial("radialNewSup", stats.newRate, "#1e88e5");
            if (document.getElementById("radialActiveSup")) this.drawRadial("radialActiveSup", stats.activeRate, "#26c6da");
            if (document.getElementById("radialGrowthSup")) this.drawRadial("radialGrowthSup", stats.newRate, "#fb8c00");
        });
    },

    /* ============================================================
       RENDER LISTING — FIXED LOGIC
    ============================================================ */
    render() {
        if (window._archiveOpen) return;

        const q = (this.filters.search || "").trim();

        if (q === "" && !this._showAll) {

            this.showOverview();

            if (this.isLoading) {
                this.box.innerHTML = `
                    <div class="customers-empty-state">
                        <div class="spinner"></div>
                        <div>جاري تحميل البيانات…</div>
                    </div>
                `;
                return;
            }

            this.box.innerHTML = "";
            this.renderOverview();
            return;
        }

        this.hideOverview();

        if (this.isLoading) {
            this.box.innerHTML = `
                <div class="customers-empty-state">
                    <div class="spinner"></div>
                    <div>جاري تحميل النتائج…</div>
                </div>
            `;
            return;
        }

        if (!this.items.length) {
            this.box.innerHTML = `
                <div class="customers-empty-state">
                    <div style="font-size:32px; margin-bottom:8px;"><span class="uie-icon uie-icon-sm" data-icon="mail"></span></div>
                    <div style="font-weight:600; margin-bottom:4px;">لا توجد نتائج مطابقة</div>
                    <div style="font-size:13px; color:#aaa;">جرّب تعديل كلمات البحث</div>
                </div>
            `;
            return;
        }

        this.box.innerHTML = "";
        this.items.forEach(s => {
            const card = this.renderCard(s);
            this.box.appendChild(card);
        });
    },

/* ============================================================
        CARD — نسخة نهائية مع fallback كامل للبيسك + الديناميكي
    ============================================================ */
    renderCard(s) {
        const div = document.createElement("div");
        div.className = "smart-line supplier-row";
        div.dataset.id = s.id;

        const dyn = s.dynamic_fields || {};

        const name    = s.name              || dyn.supplier_name      || "مورد بدون اسم";
        const company = s.company           || dyn.legal_name         || "-";
        const phone   = s.phone             || dyn.contact_phone      || "-";

        div.innerHTML = `
            <div class="col-name">
                <span class="name-icon"><span class="uie-icon uie-icon-sm" data-icon="factory"></span></span>
                ${name}
            </div>

            <div class="col-type">
                <span class="type-label">${company}</span>
            </div>

            <div class="col-phone">
                <span class="phone-icon"><span class="uie-icon uie-icon-sm" data-icon="phone"></span></span>
                ${phone}
            </div>
        `;

        div.onclick = () => this.toggleDetails(div, s);

        return div;
    },

    /* ============================================================
        TOGGLE DETAILS — فتح/إغلاق صندوق التفاصيل
    ============================================================ */
    toggleDetails(card, s) {
        const existing = card.nextElementSibling;
        if (existing && existing.classList.contains("supplier-details-box")) {
            existing.remove();
            return;
        }
        const detailsBox = this.renderDetails(s);
        card.insertAdjacentElement("afterend", detailsBox);
    },

    /* ============================================================
        RENDER DETAILS — نسخة نهائية مع كل البيسك + fallback ديناميكي
    ============================================================ */
    renderDetails(s) {
        const box = document.createElement("div");
        box.className = "supplier-details-box";

        const dyn = s.dynamic_fields || {};
        let html = "";

        const addField = (label, value, icon) => {
            if (value && value !== "-" && value !== "") {
                html += `
                    <div class="detail-item">
                        <span class="detail-label">
                            <span class="detail-icon">${icon}</span>
                            ${label}
                        </span>
                        <span class="detail-value">${value}</span>
                    </div>
                `;
            }
        };

        const staticFields = {
            "اسم المورد":        s.name              || dyn.supplier_name,
            "الشركة":            s.company           || dyn.legal_name,
            "الهاتف":            s.phone             || dyn.contact_phone,
            "البريد الإلكتروني": s.email             || dyn.contact_email,
            "العنوان":           s.address           || dyn.address,
            "شخص التواصل":       s.contact_person    || dyn.contact_person,
            "هاتف شخص التواصل":  s.contact_phone     || dyn.contact_phone,
            "الرقم الضريبي":     s.tax_number        || dyn.tax_number,
            "السجل التجاري":     s.commercial_number || dyn.registration_number,
            "شروط الدفع":        s.payment_terms     || dyn.payment_terms,
            "مدة التوريد":       s.supply_time       || dyn.lead_time_days,
            "ملاحظات":           s.notes             || dyn.internal_notes,
            "تاريخ الإنشاء":     s.created_at,
            "آخر تعديل":         s.updated_at
        };

        html += `<div class="details-group-title">بيانات أساسية</div>`;
        Object.entries(staticFields).forEach(([label, value]) => {
            addField(label, value, "📌");
        });

        html += `
            <div class="details-icons" style="display:flex; gap:14px; margin-top:10px;">
                <span class="icon-btn view-btn pulse" style="color:#fff;"><span class="uie-icon uie-icon-sm" data-icon="search"></span> التفاصيل</span>
                <span class="icon-btn edit-btn" style="color:#fff;"><span class="uie-icon uie-icon-sm" data-icon="pencil"></span> تعديل</span>
                <span class="icon-btn delete-btn" style="color:#ff6b6b;"><span class="uie-icon uie-icon-sm" data-icon="trash"></span> حذف</span>
            </div>
        `;

        box.innerHTML = html;

        box.querySelector(".view-btn").onclick = e => {
            e.stopPropagation();
            SupplierDetailsModal.open(s.id);
        };
        box.querySelector(".edit-btn").onclick = e => {
            e.stopPropagation();
            SupplierEditModal.open(s.id);
        };
        box.querySelector(".delete-btn").onclick = e => {
            e.stopPropagation();
            SupplierDeleteModal.afterDelete = () => {
                suppliersListing.load();
                document.querySelectorAll(".supplier-details-box").forEach(e => e.remove());
            };
            SupplierDeleteModal.open(s.id, s.name);
        };

        return box;
    }

};

/* READY */
document.addEventListener("DOMContentLoaded", () => {
    if (window.suppliersListing) return;
    window.suppliersListing = suppliersListing;
    suppliersListing.init();

    // روابط عميقة (لوحة البحث السريع): ?open=<id> يفتح ملف المورد، ?new=1 يفتح الإنشاء
    const params = new URLSearchParams(window.location.search);
    const openId = Number(params.get("open"));
    if (openId) {
        setTimeout(() => { if (typeof SupplierDetailsModal !== "undefined") SupplierDetailsModal.open(openId); }, 200);
    } else if (params.get("new")) {
        setTimeout(() => window.SupplierAddModal && SupplierAddModal.open(), 200);
    }
});