/* ============================================================
   SNAPSHOT TAB — FULL PREMIUM VERSION (ONE FILE)
   كل تبويب Snapshot + كل التشارتات + كل اللوجيك
============================================================ */

window.SnapshotTab = {

    charts: {
        sales: null,
        engagement: null,
        health: null,
        activity: null
    },

    /* ============================================================
       ENTRY POINT
    ============================================================ */
    render(customer, analytics, timeline, files) {
        const pane = document.querySelector('[data-pane="snapshot"]');
        if (!pane) return;

        pane.innerHTML = this.buildHTML(customer, analytics, timeline, files);

        // بعد بناء الـ HTML → نرسم التشارتات
        setTimeout(() => {
            this.destroyCharts();
            this.renderCharts(analytics);
        }, 50);
    },

    /* ============================================================
       BUILD SNAPSHOT HTML
    ============================================================ */
    buildHTML(c, a, timeline, files) {
        a = a || {};
        a.sales = a.sales || { orders_count: 0, total_sales: 0, avg_order: 0, last_order: null, last_30_total: 0, last_30_count: 0 };
        a.engagement = a.engagement || { timeline_count: 0, last_contact: null, last_30_contacts_count: 0 };
        const lastContact = (Array.isArray(timeline) && timeline[0]) ? timeline[0] : null;
        const lastOrder = a.sales.last_order || null;

        return `
        <div class="snapshot-full">

            <!-- ============================
                 PROFILE SUMMARY (FIRST)
            ============================= -->
            <div class="snapshot-card">
                <div class="section-title">معلومات سريعة</div>
                <ul class="snapshot-list">
                    <li><strong>الاسم:</strong> ${c.name}</li>
                    <li><strong>النوع:</strong> ${c.type || "-"}</li>
                    <li><strong>الوسوم:</strong> ${c.tags || "-"}</li>
                    <li><strong>تاريخ الإنشاء:</strong> ${c.created_at || "-"}</li>
                    <li><strong>آخر تعديل:</strong> ${c.updated_at || "-"}</li>
                </ul>
            </div>

            <!-- ============================
                 HERO ROW (Radials + KPIs)
            ============================= -->
            <div class="snapshot-hero">

                <!-- RADIAL CHARTS -->
                <div class="snapshot-radials">

                    <div class="radial-card">
                        <canvas id="radial-sales"></canvas>
                        <div class="radial-label">Sales Score</div>
                    </div>

                    <div class="radial-card">
                        <canvas id="radial-engagement"></canvas>
                        <div class="radial-label">Engagement</div>
                    </div>

                    <div class="radial-card">
                        <canvas id="radial-health"></canvas>
                        <div class="radial-label">Health</div>
                    </div>

                </div>

                <!-- KPIs -->
                <div class="snapshot-kpis">

                    <div class="kpi-box">
                        <div class="kpi-label">الدرجة</div>
                        <div class="kpi-value">${c.grade?.toUpperCase() || "-"}</div>
                    </div>

                    <div class="kpi-box">
                        <div class="kpi-label">الحالة</div>
                        <div class="kpi-value">${c.status || "-"}</div>
                    </div>

                    <div class="kpi-box">
                        <div class="kpi-label">آخر تواصل</div>
                        <div class="kpi-value">${lastContact ? lastContact.created_at : "-"}</div>
                    </div>

                    <div class="kpi-box">
                        <div class="kpi-label">آخر طلب</div>
                        <div class="kpi-value">${lastOrder ? lastOrder.date : "-"}</div>
                    </div>

                </div>

            </div>

            <!-- ============================
                 ACTIVITY LINE CHART
            ============================= -->
            <div class="snapshot-section">
                <div class="section-title">النشاط خلال آخر 30 يوم</div>
                <canvas id="activity-chart" height="110"></canvas>
            </div>

            <!-- ============================
                 RISKS & OPPORTUNITIES
            ============================= -->
            <div class="snapshot-grid">

                <div class="snapshot-card">
                    <div class="section-title">مؤشرات المخاطر</div>
                    <ul class="snapshot-list">
                        ${(a.risks || []).map(r => `<li><span class="uie-icon uie-icon-sm" data-icon="alert-triangle"></span> ${r}</li>`).join("") || "<div class='empty'>لا يوجد</div>"}
                    </ul>
                </div>

                <div class="snapshot-card">
                    <div class="section-title">فرص البيع</div>
                    <ul class="snapshot-list">
                        ${(a.opportunities || []).map(o => `<li><span class="uie-icon uie-icon-sm" data-icon="zap"></span> ${o}</li>`).join("") || "<div class='empty'>لا يوجد</div>"}
                    </ul>
                </div>

            </div>

        </div>
        `;
    },

    /* ============================================================
       CHARTS
    ============================================================ */
    renderCharts(a) {
        this.renderRadial("radial-sales", a.scores.sales_score, "#4CAF50");
        this.renderRadial("radial-engagement", a.scores.engagement_score, "#2196F3");
        this.renderRadial("radial-health", a.scores.health_score, "#FF9800");

        this.renderActivityChart(a.activity || []);
    },

    destroyCharts() {
        Object.keys(this.charts).forEach(key => {
            if (this.charts[key]) {
                this.charts[key].destroy();
                this.charts[key] = null;
            }
        });
    },

    /* ============================================================
       RADIAL CHART
    ============================================================ */
    renderRadial(id, value, color) {
        const ctx = document.getElementById(id);
        if (!ctx) return;

        this.charts[id] = new Chart(ctx, {
            type: "doughnut",
            data: {
                datasets: [{
                    data: [value, 100 - value],
                    backgroundColor: [color, "rgba(0,0,0,0.1)"],
                    borderWidth: 0
                }]
            },
            options: {
                cutout: "70%",
                plugins: {
                    tooltip: { enabled: false },
                    legend: { display: false }
                }
            }
        });
    },

    /* ============================================================
       ACTIVITY LINE CHART
    ============================================================ */
    renderActivityChart(data) {
        const ctx = document.getElementById("activity-chart");
        if (!ctx) return;

        const labels = data.map(d => d.date);
        const sales = data.map(d => d.sales);
        const contacts = data.map(d => d.contacts);

        this.charts.activity = new Chart(ctx, {
            type: "line",
            data: {
                labels,
                datasets: [
                    {
                        label: "مبيعات",
                        data: sales,
                        borderColor: "#4CAF50",
                        tension: 0.3
                    },
                    {
                        label: "تواصل",
                        data: contacts,
                        borderColor: "#2196F3",
                        tension: 0.3
                    }
                ]
            },
            options: {
                plugins: { legend: { display: true } },
                scales: {
                    y: { beginAtZero: true }
                }
            }
        });
    }

};