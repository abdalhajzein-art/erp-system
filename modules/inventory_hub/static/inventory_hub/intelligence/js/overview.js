/* ============================================================
   OVERVIEW — ENTRY POINT
============================================================ */

async function initOverviewSection() {
    console.log("🔥 initOverviewSection() started");

    // تحميل قائمة المستودعات أول مرة فقط
    await loadWarehousesForOverview();

    // تحميل البيانات
    loadOverviewData();
}

/* ============================================================
   LOAD WAREHOUSES INTO DROPDOWN
============================================================ */

async function loadWarehousesForOverview() {
    const select = document.querySelector("#ov-warehouse-select");
    if (!select) return;

    // إذا القائمة مليانة مسبقًا → لا تعيد تعبئتها
    if (select.options.length > 0) return;

    try {
        const items = (await WarehouseService.getAll()).filter(w => !w.is_archived); // 🔥 نفس الخدمة الرسمية

        select.innerHTML = "";

        (items || []).forEach(w => {
            const opt = document.createElement("option");
            opt.value = w.id;
            opt.textContent = w.name;
            select.appendChild(opt);
        });

        // عند تغيير المستودع → إعادة تحميل الـ Overview
        select.addEventListener("change", () => {
            loadOverviewData();
        });

    } catch (e) {
        console.error("❌ فشل تحميل المستودعات", e);
    }
}

/* ============================================================
   LOAD DATA
============================================================ */

async function loadOverviewData() {

    const loader = document.querySelector("#ov-loader");
    const content = document.querySelector("#ov-content");

    if (loader) loader.classList.remove("hidden");
    if (content) content.classList.add("hidden");

    // المستودع المختار
    const wh = document.querySelector("#ov-warehouse-select")?.value || 1;

    // جلب البيانات
    const res = await apiGet(`/api/intelligence/overview?warehouse_id=${wh}`);

    if (!res || !res.ok) {
        console.error("❌ فشل تحميل بيانات الذكاء");
        if (loader) loader.classList.add("hidden");
        if (content) content.classList.remove("hidden");
        return;
    }

    // عرض البيانات
    renderOverviewKPIs(res.kpis || {}, res.abc || {});
    renderOverviewABC(res.abc || {});
    renderOverviewAging(res.aging || {});
    renderOverviewMovement(res.movement || {});
    renderOverviewSafety(res.safety || {});
    renderOverviewForecast(res.forecast || {});

    renderOverviewTopItems(res.top_items || {});
    renderOverviewInsights(res.insights || {});
    renderOverviewTrends(res.trends || {});

    if (loader) loader.classList.add("hidden");
    if (content) content.classList.remove("hidden");
}

/* ============================================================
   1) KPIs
============================================================ */

function renderOverviewKPIs(k, abc) {
    setText("#kpi-total-value", k.total_value ?? 0);
    setText("#kpi-total-items", k.total_items ?? 0);

    setText("#kpi-a-percent", (abc.a_percent ?? 0) + "%");
    setText("#kpi-b-percent", (abc.b_percent ?? 0) + "%");
    setText("#kpi-c-percent", (abc.c_percent ?? 0) + "%");

    setText("#kpi-safety-issues", k.safety_issues ?? 0);
}

/* ============================================================
   2) ABC Snapshot
============================================================ */

let ovABCPie = null;

function renderOverviewABC(abc) {

    if (ovABCPie) ovABCPie.destroy();

    const ctx = document.querySelector("#ov-abc-chart");
    if (!ctx) return;

    ovABCPie = new Chart(ctx, {
        type: "doughnut",
        data: {
            labels: ["A", "B", "C"],
            datasets: [{
                data: [
                    abc.countA ?? 0,
                    abc.countB ?? 0,
                    abc.countC ?? 0
                ],
                backgroundColor: ["#6A8EAE", "#88C0A8", "#E0A96D"],
                borderWidth: 0
            }]
        },
        options: {
            cutout: "65%",
            plugins: { legend: { display: false } }
        }
    });
}

/* ============================================================
   3) Aging Snapshot
============================================================ */

let ovAgingBar = null;

function renderOverviewAging(aging) {

    if (ovAgingBar) ovAgingBar.destroy();

    const ctx = document.querySelector("#ov-aging-chart");
    if (!ctx) return;

    ovAgingBar = new Chart(ctx, {
        type: "bar",
        data: {
            labels: ["0-30", "31-90", "91-180", "180+"],
            datasets: [{
                data: [
                    aging.bucket_0_30 ?? 0,
                    aging.bucket_31_90 ?? 0,
                    aging.bucket_91_180 ?? 0,
                    aging.bucket_181_plus ?? 0
                ],
                backgroundColor: "#7B6F9E",
                borderRadius: 6
            }]
        },
        options: {
            plugins: { legend: { display: false } },
            scales: {
                x: { ticks: { color: "#aaa" } },
                y: { ticks: { color: "#aaa" } }
            }
        }
    });
}

/* ============================================================
   4) Movement Snapshot
============================================================ */

let ovMovementLine = null;

function renderOverviewMovement(mv) {

    if (ovMovementLine) ovMovementLine.destroy();

    const ctx = document.querySelector("#ov-movement-chart");
    if (!ctx) return;

    ovMovementLine = new Chart(ctx, {
        type: "line",
        data: {
            labels: ["Dead", "Slow", "Fast"],
            datasets: [{
                data: [
                    mv.dead_stock ?? 0,
                    mv.slow_moving ?? 0,
                    mv.fast_moving ?? 0
                ],
                borderColor: "#88C0A8",
                backgroundColor: "#88C0A822",
                tension: 0.4,
                fill: true
            }]
        },
        options: {
            plugins: { legend: { display: false } },
            scales: {
                x: { ticks: { color: "#aaa" } },
                y: { ticks: { color: "#aaa" } }
            }
        }
    });
}

/* ============================================================
   5) Safety Snapshot
============================================================ */

function renderOverviewSafety(s) {
    setText("#ov-safety-below", s.below_safety ?? 0);
    setText("#ov-safety-critical", s.critical ?? 0);
}

/* ============================================================
   6) Forecast Snapshot
============================================================ */

function renderOverviewForecast(f) {
    setText("#ov-forecast-accuracy", (f.accuracy ?? 0) + "%");
    setText("#ov-forecast-error", (f.error ?? 0) + "%");
}

/* ============================================================
   7) Top Items
============================================================ */

function renderOverviewTopItems(top) {
    fillMiniTable("#ov-top-value", top.by_value || []);
    fillMiniTable("#ov-top-movement", top.by_movement || []);
    fillMiniTable("#ov-top-aging", top.by_aging || []);
}

function fillMiniTable(selector, items) {
    const tbody = document.querySelector(selector);
    if (!tbody) return;

    tbody.innerHTML = "";

    (items || []).forEach(i => {
        const tr = document.createElement("tr");
        tr.innerHTML = `
            <td>${i.code ?? "-"}</td>
            <td>${i.name ?? "-"}</td>
            <td>${i.value?.toLocaleString() ?? 0}</td>
        `;
        tbody.appendChild(tr);
    });
}

/* ============================================================
   8) Insights
============================================================ */

function renderOverviewInsights(ins) {
    setText("#ov-insight-value", ins.value_insight ?? "");
    setText("#ov-insight-movement", ins.movement_insight ?? "");
}

/* ============================================================
   9) Trends
============================================================ */

let ovTrendLine = null;

function renderOverviewTrends(t) {

    if (ovTrendLine) ovTrendLine.destroy();

    const ctx = document.querySelector("#ov-trend-chart");
    if (!ctx) return;

    ovTrendLine = new Chart(ctx, {
        type: "line",
        data: {
            labels: t.months || [],
            datasets: [{
                data: t.stock_values || [],
                borderColor: "#6A8EAE",
                backgroundColor: "#6A8EAE22",
                tension: 0.35,
                fill: true
            }]
        },
        options: {
            plugins: { legend: { display: false } },
            scales: {
                x: { ticks: { color: "#aaa" } },
                y: { ticks: { color: "#aaa" } }
            }
        }
    });
}

/* ============================================================
   HELPER
============================================================ */

function setText(sel, val) {
    const el = document.querySelector(sel);
    if (el) el.textContent = val ?? "";
}