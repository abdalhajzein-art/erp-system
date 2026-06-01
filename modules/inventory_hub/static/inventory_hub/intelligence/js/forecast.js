/* ============================================================
   FORECAST SECTION ENGINE — Advanced Intelligence
============================================================ */

let FC_ITEMS = [];
let FC_SELECTED = null;
let FC_CHART = null;

/* ============================================================
   LOAD WAREHOUSES (FIXED)
============================================================ */
async function loadWarehousesForForecast() {
    const select = document.querySelector("#fc-warehouse");
    if (!select) return;

    try {
        const res = await fetch("/api/inventory/warehouses");
        const data = await res.json();

        select.innerHTML = "";

        (data.items || [])
            .filter(w => !w.is_archived)
            .forEach(w => {
                const opt = document.createElement("option");
                opt.value = w.id;
                opt.textContent = w.name;
                select.appendChild(opt);
            });

    } catch (e) {
        console.error("❌ فشل تحميل المستودعات للـ Forecast", e);
    }
}

/* ============================================================
   ENTRY POINT
============================================================ */
function initForecastSection() {
    console.log("🔥 initForecastSection() started");

    loadWarehousesForForecast().then(() => {
        loadFcItemsForWarehouse();
    });

    document.querySelector("#fc-warehouse")
        ?.addEventListener("change", loadFcItemsForWarehouse);

    setupFcSmartSearch();

    document.querySelector("#fc-run")
        ?.addEventListener("click", runForecastAnalysis);
}

/* ============================================================
   LOAD ITEMS
============================================================ */
async function loadFcItemsForWarehouse() {
    const wid = document.querySelector("#fc-warehouse")?.value;
    if (!wid) return;

    const raw = await apiGet(`/api/intelligence/warehouse-items-aging?warehouse_id=${wid}`);

    if (!raw.ok) return uieToast.error("فشل تحميل الأصناف");

    FC_ITEMS = raw.items || [];
}

/* ============================================================
   SMART SEARCH
============================================================ */
function setupFcSmartSearch() {

    const input = document.querySelector("#fc-item-search");
    const box = document.querySelector("#fc-item-results");

    if (!input || !box) return;

    input.addEventListener("input", () => {
        const q = input.value.trim().toLowerCase();

        if (!q) {
            box.classList.add("hidden");
            return;
        }

        const results = FC_ITEMS.filter(i => {
            const name = (i.name || "").toLowerCase();
            const code = (i.code || "").toLowerCase();
            return name.includes(q) || code.includes(q);
        });

        box.innerHTML = "";

        if (results.length === 0) {
            box.innerHTML = `<div class="smart-item">لا يوجد نتائج</div>`;
        }

        results.forEach(i => {
            const div = document.createElement("div");
            div.className = "smart-item";
            div.textContent = `${i.code} — ${i.name}`;
            div.onclick = () => selectFcItem(i);
            box.appendChild(div);
        });

        box.classList.remove("hidden");
    });
}

/* ============================================================
   SELECT ITEM
============================================================ */
function selectFcItem(item) {
    FC_SELECTED = item;

    document.querySelector("#fc-item-search").value =
        `${item.code} — ${item.name}`;

    document.querySelector("#fc-item-results").classList.add("hidden");
}

/* ============================================================
   RUN FORECAST
============================================================ */
async function runForecastAnalysis() {

    if (!FC_SELECTED)
        return uieToast.error("اختر صنفاً أولاً");

    const wid = document.querySelector("#fc-warehouse").value;
    if (!wid)
        return uieToast.error("اختر مستودعاً");

    const from = document.querySelector("#fc-date-from").value || "";
    const to = document.querySelector("#fc-date-to").value || "";
    const horizon = document.querySelector("#fc-horizon").value || "30";

    // دعم item_id أو id
    const itemId = FC_SELECTED.item_id || FC_SELECTED.id;

    const params = new URLSearchParams({
        item_id: itemId,
        warehouse_id: wid,
        date_from: from,
        date_to: to,
        horizon: horizon,
    });

    const url = `/api/intelligence/forecast?` + params.toString();

    console.log("🔍 FINAL FORECAST URL:", url);

    const raw = await apiGet(url);
    if (!raw.ok) return uieToast.error(raw.error);

    renderForecastResults(raw.items);
}

/* ============================================================
   RENDER RESULTS
============================================================ */
function renderForecastResults(data) {

    document.querySelector("#fc-results").classList.remove("hidden");

    const historical = data.historical || [];
    const forecast = data.forecast || [];
    const stats = data.stats || {};
    const insights = data.insights || [];

    renderForecastKPIs(stats);
    renderForecastInsights(insights);
    renderForecastTable(historical, forecast);
    renderForecastChart(historical, forecast);
}

/* ============================================================
   KPIs
============================================================ */
function renderForecastKPIs(s) {
    document.querySelector("#fc-avg").textContent = s.avg || 0;
    document.querySelector("#fc-std").textContent = s.std || 0;
    document.querySelector("#fc-cv").textContent = (s.cv || 0) + "%";
    document.querySelector("#fc-trend").textContent = s.trend || "-";
    document.querySelector("#fc-seasonality").textContent = s.seasonality || "-";
}

/* ============================================================
   INSIGHTS
============================================================ */
function renderForecastInsights(list) {
    const box = document.querySelector("#fc-insights");
    box.innerHTML = "";

    if (!list.length) {
        box.innerHTML = `<div class="insight-card insight-neutral">لا توجد تحليلات</div>`;
        return;
    }

    list.forEach(t => {
        const div = document.createElement("div");
        div.className = "insight-card insight-neutral";
        div.textContent = t;
        box.appendChild(div);
    });
}

/* ============================================================
   TABLE
============================================================ */
function renderForecastTable(historical, forecast) {
    const tbody = document.querySelector("#fc-table-body");
    tbody.innerHTML = "";

    historical.forEach(h => {
        const tr = document.createElement("tr");
        tr.innerHTML = `
            <td>${h.date}</td>
            <td>${h.qty}</td>
            <td>-</td>
            <td>-</td>
            <td>-</td>
        `;
        tbody.appendChild(tr);
    });

    forecast.forEach(f => {
        const tr = document.createElement("tr");
        tr.innerHTML = `
            <td>${f.date}</td>
            <td>-</td>
            <td>${f.forecast}</td>
            <td>${f.upper}</td>
            <td>${f.lower}</td>
        `;
        tbody.appendChild(tr);
    });
}

/* ============================================================
   CHART
============================================================ */
function renderForecastChart(historical, forecast) {

    const ctx = document.getElementById("fc-chart");

    if (FC_CHART) FC_CHART.destroy();

    const labels = [
        ...historical.map(h => h.date),
        ...forecast.map(f => f.date)
    ];

    const actualData = [
        ...historical.map(h => h.qty),
        ...forecast.map(_ => null)
    ];

    const forecastData = [
        ...historical.map(_ => null),
        ...forecast.map(f => f.forecast)
    ];

    const upperData = [
        ...historical.map(_ => null),
        ...forecast.map(f => f.upper)
    ];

    const lowerData = [
        ...historical.map(_ => null),
        ...forecast.map(f => f.lower)
    ];

    FC_CHART = new Chart(ctx, {
        type: "line",
        data: {
            labels,
            datasets: [
                {
                    label: "Actual",
                    data: actualData,
                    borderColor: "#4fc3f7",
                    tension: 0.3
                },
                {
                    label: "Forecast",
                    data: forecastData,
                    borderColor: "#ffca28",
                    borderDash: [5, 5],
                    tension: 0.3
                },
                {
                    label: "Upper Bound",
                    data: upperData,
                    borderColor: "#66bb6a",
                    borderDash: [3, 3],
                    tension: 0.3
                },
                {
                    label: "Lower Bound",
                    data: lowerData,
                    borderColor: "#ef5350",
                    borderDash: [3, 3],
                    tension: 0.3
                }
            ]
        },
        options: {
            responsive: true,
            plugins: {
                legend: { labels: { color: "#fff" } }
            },
            scales: {
                x: { ticks: { color: "#ccc" } },
                y: { ticks: { color: "#ccc" } }
            }
        }
    });
}