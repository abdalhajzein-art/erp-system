/* ============================================================
   CUSTOMER LISTING — CLEAN VERSION (After Removing Dynamic Fields)
============================================================ */

window._archiveOpen = false;

/* ============================================================
   CONSTANTS
============================================================ */

const StatusLabels = {
    active: "نشط",
    inactive: "غير نشط",
    pending: "قيد الانتظار",
    blocked: "محظور",
    deleted: "محذوف"
};

const FieldIcons = {
    type: "👤",
    phone: "📞",
    email: "✉️",
    address: "📍",
    status: "⚡",
    tags: "🏷️"
};

/* ============================================================
   RADIAL NUMBER PLUGIN
============================================================ */

Chart.register({
    id: "radialText",
    afterDraw(chart) {
        if (chart.config.type !== "doughnut") return;

        const { ctx, chartArea: { width, height } } = chart;
        const dataset = chart.data.datasets[0];
        const value = dataset.data[0];

        ctx.save();
        ctx.font = "600 18px Cairo, sans-serif";
        ctx.fillStyle = "rgba(255,255,255,0.88)";
        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        ctx.fillText(Math.round(value) + "%", width / 2, height / 2);
        ctx.restore();
    }
});

/* ============================================================
   LISTING OBJECT
============================================================ */

const listing = {

    items: [],
    isLoading: false,

    apiList: "/customers/api/list",
    apiProfile: "/customers/api/ui-profile",

    filters: {
        search: "",
        types: [],
        dynamic: {},
        advanced: {}
    },

    _showAll: false,
    searchTimer: null,

    uiProfile: [],
    typeLabels: {},

    /* ============================================================
       IS CUSTOMER COMPLETE
    ============================================================ */
    isCustomerComplete(c) {
        let score = 0;
        let total = 0;

        const fields = [
            c.name,
            c.type,
            c.status,
            c.phone
        ];

        fields.forEach(f => {
            total++;
            if (f && f !== "") score++;
        });

        return score / total;
    },

    /* ============================================================
       INIT
    ============================================================ */
    async init() {
        this.box = document.getElementById("customers_list");
        this.searchInput = document.getElementById("customer_search");

        if (!this.box || !this.searchInput) return;

        this.searchInput.placeholder = "اكتب للبحث عن عميل…";

        this.searchInput.addEventListener("input", () => {
            const value = this.searchInput.value.trim();
            this.filters.search = value;

            clearTimeout(this.searchTimer);
            this.searchTimer = setTimeout(() => this.load(), 300);
        });

        await this.loadUIProfile();
        this.load();
    },

    /* ============================================================
       LOAD UI PROFILE (Now Only Loads Type Labels)
    ============================================================ */
    async loadUIProfile() {
        try {
            const r = await fetch(this.apiProfile);
            const res = await r.json();

            this.typeLabels = res.customer_types || {
                individual: "فرد",
                company: "شركة",
                clinic: "عيادة",
                hospital: "مستشفى"
            };

        } catch (e) {
            console.error("UI Profile Load Error:", e);
            this.typeLabels = {};
        }
    },

    /* ============================================================
       LOAD RESULTS
    ============================================================ */
    load() {

        if (window._archiveOpen) return;

        let q = (this.filters.search || "").trim();

        if (q === "عرض الكل") {
            this._showAll = true;
            q = "";
        } else {
            this._showAll = false;
        }

        if (q === "" && !this._showAll) {

            this.isLoading = true;

            fetch(this.apiList)
                .then(r => r.json())
                .then(data => {
                    this.items = data.items || [];
                    this.isLoading = false;
                    this.renderOverview();
                })
                .catch(() => {
                    this.items = [];
                    this.isLoading = false;
                    this.renderOverview();
                });

            return;
        }

        const params = new URLSearchParams();

        if (!this._showAll) params.append("q", q);

        if (this.filters.types.length > 0) {
            params.append("types", this.filters.types.join(","));
        }

        const adv = this.filters.advanced || {};
        if (adv.date_from) params.append("date_from", adv.date_from);
        if (adv.date_to) params.append("date_to", adv.date_to);
        if (adv.status) params.append("status", adv.status);
        if (adv.tags) params.append("tags", adv.tags);
        if (adv.city) params.append("city", adv.city);
        if (adv.last_contact) params.append("last_contact", adv.last_contact);
        if (adv.has_files) params.append("has_files", adv.has_files);

        const url = `${this.apiList}?${params.toString()}`;

        this.isLoading = true;
        this.render();

        fetch(url)
            .then(r => r.json())
            .then(data => {
                this.items = data.items || [];
                this.isLoading = false;
                this.render();
            })
            .catch(() => {
                this.items = [];
                this.isLoading = false;
                this.render();
            });
    },

    /* ============================================================
       COMPUTE OVERVIEW STATS
    ============================================================ */
    computeOverviewStats() {
        const stats = {
            total: 0,
            active: 0,
            newThisMonth: 0,
            typeCounts: {},
            statusCounts: {},
            sparkDates: [],
            sparkCounts: {},
            completenessSum: 0
        };

        if (!this.items || !this.items.length) return stats;

        stats.total = this.items.length;

        const now = new Date();
        const month = now.getMonth();
        const year = now.getFullYear();

        this.items.forEach(c => {

            if (c.status === "active") stats.active++;

            const completeness = this.isCustomerComplete(c);
            stats.completenessSum += completeness;

            if (c.created_at) {

                let raw = c.created_at.trim();
                raw = raw.replace(" ", "T");

                if (/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/.test(raw)) {
                    raw = raw + ":00";
                }

                raw = raw + "Z";

                const d = new Date(raw);

                if (!isNaN(d.getTime())) {

                    const key = d.toISOString().slice(0, 13).replace("T", " ");

                    if (d.getMonth() === month && d.getFullYear() === year) {
                        stats.newThisMonth++;
                    }

                    stats.sparkDates.push(d);
                    stats.sparkCounts[key] = (stats.sparkCounts[key] || 0) + 1;
                }
            }

            stats.typeCounts[c.type] = (stats.typeCounts[c.type] || 0) + 1;
            stats.statusCounts[c.status] = (stats.statusCounts[c.status] || 0) + 1;
        });

        stats.completeness = (stats.completenessSum / stats.total) * 100;

        return stats;
    },

    /* ============================================================
       OVERVIEW HTML
    ============================================================ */
    getOverviewHTML(stats) {
        return `
        <div class="customers-overview">

            <div class="overview-card card-line">
                <div class="card-header">
                    <div class="card-title">نمو العملاء</div>
                    <div class="card-value">${stats.total}</div>
                </div>
                <canvas id="customersLineChart"></canvas>
            </div>

            <div class="overview-card card-radial">
                <div class="card-header">
                    <div class="card-title">نسبة العملاء النشطين</div>
                    <div class="card-value">${Math.round((stats.active / (stats.total||1))*100)}%</div>
                </div>
                <canvas id="radialActive"></canvas>
                <div class="radial-sub">
                    <div class="sub-a">${stats.active}</div>
                    <div class="sub-b">${stats.total}</div>
                </div>
            </div>

            <div class="overview-card card-radial">
                <div class="card-header">
                    <div class="card-title">معدل العملاء الجدد</div>
                    <div class="card-value">${Math.round((stats.newThisMonth / (stats.total||1))*100)}%</div>
                </div>
                <canvas id="radialNew"></canvas>
                <div class="radial-sub">
                    <div class="sub-a">${stats.newThisMonth}</div>
                    <div class="sub-b">${stats.total}</div>
                </div>
            </div>

            <div class="overview-card card-radial">
                <div class="card-header">
                    <div class="card-title">مؤشر إكمال الأهداف</div>
                    <div class="card-value">${Math.round(stats.completeness)}%</div>
                </div>
                <canvas id="radialOther"></canvas>
                <div class="radial-sub">
                    <div class="sub-a">${Math.round((stats.completeness / 100) * stats.total)}</div>
                    <div class="sub-b">${stats.total}</div>
                </div>
            </div>

        </div>
        `;
    },

    /* ============================================================
       RENDER OVERVIEW
    ============================================================ */
    renderOverview() {
        const stats = this.computeOverviewStats();
        this.box.innerHTML = this.getOverviewHTML(stats);

        requestAnimationFrame(() => {

            const canvas = document.getElementById("customersLineChart");
            if (!canvas) return;

            this.drawLineChart(stats);

            const total = stats.total || 1;

            this.drawRadial("radialActive", (stats.active / total) * 100, "#4fc3f7");
            this.drawRadial("radialNew", (stats.newThisMonth / total) * 100, "#ffb74d");
            this.drawRadial("radialOther", stats.completeness, "#e57373");

        });
    },

    /* ============================================================
       LINE CHART
    ============================================================ */
    drawLineChart(stats) {
        // لوحة جديدة عند كل رسم: أتلف النسخة السابقة أولاً وإلا رفض Chart.js إعادة استخدام اللوحة
        if (this._lineChart && typeof this._lineChart.destroy === "function") {
            try { this._lineChart.destroy(); } catch (e) { /* متجاهل */ }
        }
        const ctx = document.getElementById("customersLineChart").getContext("2d");

        const labels = Object.keys(stats.sparkCounts).sort();
        const values = labels.map(k => stats.sparkCounts[k]);

        const gradient = ctx.createLinearGradient(0, 0, 0, 200);
        gradient.addColorStop(0, "rgba(255,180,0,0.65)");
        gradient.addColorStop(1, "rgba(255,180,0,0)");

        this._lineChart = (window.UIE && UIE.chart ? UIE.chart : (c,o)=>new Chart(c,o))(ctx, {
            type: "line",
            data: {
                labels: labels,
                datasets: [{
                    data: values,
                    borderColor: "#ffb400",
                    backgroundColor: gradient,
                    borderWidth: 3,
                    tension: 0.45,
                    pointRadius: 0,
                    pointHoverRadius: 7,
                    pointHoverBackgroundColor: "#ffd35c",
                    pointHitRadius: 20
                }]
            },
            options: {
                responsive: true,
                animation: {
                    duration: 900,
                    easing: "easeOutQuart"
                },
                plugins: {
                    legend: { display: false },
                    tooltip: { enabled: false }
                },
                elements: {
                    line: {
                        borderJoinStyle: "round",
                        borderCapStyle: "round",
                        shadowBlur: 18,
                        shadowColor: "rgba(255,180,0,0.55)"
                    }
                },
                scales: {
                    x: { display: false },
                    y: { display: false }
                }
            }
        });
    },

    /* ============================================================
       RADIAL CHART
    ============================================================ */
    drawRadial(id, value, color) {
        this._radials = this._radials || {};
        if (this._radials[id] && typeof this._radials[id].destroy === "function") {
            try { this._radials[id].destroy(); } catch (e) { /* متجاهل */ }
        }
        const ctx = document.getElementById(id).getContext("2d");

        this._radials[id] = (window.UIE && UIE.chart ? UIE.chart : (c,o)=>new Chart(c,o))(ctx, {
            type: "doughnut",
            data: {
                datasets: [{
                    data: [value, 100 - value],
                    backgroundColor: [color, "#333"],
                    borderWidth: 0
                }]
            },
            options: {
                cutout: "70%",
                plugins: { legend: { display: false } }
            }
        });
    },

    /* ============================================================
       RENDER LISTING
    ============================================================ */
    render() {

        if (window._archiveOpen) return;
        if (!this.box) return;

        const q = (this.filters.search || "").trim();

        if (q === "" && !this._showAll) {
            if (this.isLoading) {
                this.box.innerHTML = `
                    <div class="customers-empty-state">
                        <div class="spinner"></div>
                        <div>جاري تحميل البيانات…</div>
                    </div>
                `;
                return;
            }

            this.renderOverview();
            return;
        }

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
                    <div style="font-size:32px; margin-bottom:8px;">📭</div>
                    <div style="font-weight:600; margin-bottom:4px;">لا توجد نتائج مطابقة</div>
                    <div style="font-size:13px; color:#aaa;">جرّب تعديل كلمات البحث أو الفلاتر</div>
                </div>
            `;
            return;
        }

        this.box.innerHTML = "";
        this.items.forEach(c => {
            const card = this.renderCard(c);
            this.box.appendChild(card);
        });
    },

    /* ============================================================
       CARD
    ============================================================ */
    renderCard(c) {
        const div = document.createElement("div");
        div.className = "smart-line customer-row";
        div.dataset.id = c.id;

        const typeLabel = this.typeLabels[c.type] || c.type;

        div.innerHTML = `
            <div class="col-name">
                <span class="name-icon">👤</span>
                <span>${c.name}</span>
            </div>

            <div class="col-type">
                <span class="type-label">${typeLabel}</span>
            </div>

            <div class="col-phone">
                <span class="phone-icon">📞</span>
                <span>${c.phone || "-"}</span>
            </div>
        `;

        div.onclick = () => this.toggleDetails(div, c);

        return div;
    },

    /* ============================================================
       DETAILS (CLEAN VERSION)
    ============================================================ */
    toggleDetails(card, c) {

        if (window._archiveOpen) return;

        const next = card.nextElementSibling;

        if (next && next.classList.contains("customer-details-box")) {
            next.remove();
            return;
        }

        document.querySelectorAll(".customer-details-box").forEach(e => e.remove());

        const details = this.renderDetails(c);
        card.insertAdjacentElement("afterend", details);
    },

    renderDetails(c) {
        const box = document.createElement("div");
        box.className = "customer-details-box";

        const typeLabel = this.typeLabels[c.type] || c.type;

        let html = "";

        const addField = (fname, label, value) => {
            if (value && value !== "-" && value !== "") {

                const icon = FieldIcons[fname]
                    ? `<span class="detail-icon">${FieldIcons[fname]}</span>`
                    : `<span class="detail-icon">📝</span>`;

                html += `
                    <div class="detail-item">
                        <span class="detail-label">
                            ${icon}
                            ${label}
                        </span>
                        <span class="detail-value">${value}</span>
                    </div>
                `;
            }
        };

        addField("type", "النوع", typeLabel);
        addField("phone", "الهاتف", c.phone);
        addField("email", "البريد الإلكتروني", c.email);
        addField("address", "العنوان", c.address);
        addField("status", "الحالة", StatusLabels[c.status] || c.status);
        addField("tags", "الوسوم", c.tags);

        if (html.trim() === "") {
            html = `<div class="empty-info">لا توجد معلومات إضافية</div>`;
        }

        html += `
            <div class="details-icons" style="display:flex; gap:14px; margin-top:10px;">
                <span class="icon-btn view-btn pulse" style="color:#fff;">🔍 التفاصيل</span>
                <span class="icon-btn edit-btn" style="color:#fff;">✏️ تعديل</span>
                <span class="icon-btn delete-btn" style="color:#ff6b6b;">🗑️ حذف</span>

                <!-- زر الخدمات الجديد -->
                <span class="icon-btn service-btn" style="color:#4fc3f7;">🛠️ خدمات</span>
            </div>
        `;

        box.innerHTML = html;

        box.querySelector(".view-btn").addEventListener("click", (e) => {
            e.stopPropagation();
            CustomerDetailsModal.open(c.id);
        });

        box.querySelector(".edit-btn").addEventListener("click", (e) => {
            e.stopPropagation();
            CustomerEditModal.openById(c.id);
        });

        box.querySelector(".delete-btn").addEventListener("click", (e) => {
            e.stopPropagation();

            UIEDeleteModal.afterDelete = () => {
                listing.load();
                document.querySelectorAll(".customer-details-box").forEach(e => e.remove());
            };

            UIEDeleteModal.open(c.id, c.name);
        });

        // زر الخدمات الجديد
        box.querySelector(".service-btn").addEventListener("click", (e) => {
            e.stopPropagation();
            ServiceModal.open(c.id);   // رح نعمله بعدين
        });

        return box;
    }

}; // END LISTING

/* ============================================================
   READY
============================================================ */
document.addEventListener("DOMContentLoaded", () => {
    if (window.listing) return;
    window.listing = listing;
    listing.init();
});