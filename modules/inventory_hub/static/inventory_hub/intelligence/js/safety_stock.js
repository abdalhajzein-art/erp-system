/* ============================================================
   SAFETY STOCK SECTION ENGINE — Advanced Intelligence
   READ-ONLY VERSION (No Execution)
============================================================ */

let SS_ITEMS = [];
let SS_SELECTED = null;
let SS_CHART = null;

/* ============================================================
   LOAD WAREHOUSES (FIXED)
============================================================ */
async function loadWarehousesForSafetyStock() {
    const select = document.querySelector("#ss-warehouse");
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
        console.error("❌ فشل تحميل المستودعات للـ Safety Stock", e);
    }
}

/* ============================================================
   ENTRY POINT
============================================================ */
function initSafetyStockSection() {
    console.log("🔥 initSafetyStockSection() started");

    loadWarehousesForSafetyStock().then(() => {
        loadSsItemsForWarehouse();
    });

    document.querySelector("#ss-warehouse")
        ?.addEventListener("change", loadSsItemsForWarehouse);

    setupSsSmartSearch();

    document.querySelector("#ss-run")
        ?.addEventListener("click", runSafetyStockAnalysis);
}

/* ============================================================
   LOAD ITEMS FOR WAREHOUSE
============================================================ */
async function loadSsItemsForWarehouse() {
    const wid = document.querySelector("#ss-warehouse")?.value;
    if (!wid) return;

    const raw = await apiGet(`/api/intelligence/warehouse-items-aging?warehouse_id=${wid}`);

    if (!raw.ok) return uieToast.error("فشل تحميل الأصناف");

    SS_ITEMS = raw.items || [];
}

/* ============================================================
   SMART SEARCH
============================================================ */
function setupSsSmartSearch() {

    const input = document.querySelector("#ss-item-search");
    const box = document.querySelector("#ss-item-results");

    if (!input || !box) return;

    input.addEventListener("input", () => {
        const q = input.value.trim().toLowerCase();

        if (!q) {
            box.classList.add("hidden");
            return;
        }

        const results = SS_ITEMS.filter(i => {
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
            div.onclick = () => selectSsItem(i);
            box.appendChild(div);
        });

        box.classList.remove("hidden");
    });
}

/* ============================================================
   SELECT ITEM
============================================================ */
function selectSsItem(item) {
    SS_SELECTED = item;

    document.querySelector("#ss-item-search").value =
        `${item.code} — ${item.name}`;

    document.querySelector("#ss-item-results").classList.add("hidden");
}

/* ============================================================
   RUN SAFETY STOCK
============================================================ */
async function runSafetyStockAnalysis() {

    if (!SS_SELECTED)
        return uieToast.error("اختر صنفاً أولاً");

    const wid = document.querySelector("#ss-warehouse").value;
    if (!wid)
        return uieToast.error("اختر مستودعاً");

    const days = document.querySelector("#ss-days").value || "60";
    const lead = document.querySelector("#ss-lead-time").value || "7";
    const service = document.querySelector("#ss-service-level").value || "1.65";

    const itemId = SS_SELECTED.item_id || SS_SELECTED.id;

    const params = new URLSearchParams({
        item_id: itemId,
        warehouse_id: wid,
        days: days,
        lead_time: lead,
        service_level: service,
    });

    const url = `/api/intelligence/safety_stock?` + params.toString();

    console.log("🔍 FINAL SAFETY STOCK URL:", url);

    const raw = await apiGet(url);
    if (!raw.ok) return uieToast.error(raw.error);

    const row = (raw.items && raw.items[0]) || null;
    if (!row) return uieToast.error("لا توجد بيانات لحساب مخزون الأمان");

    renderSafetyStockResults(row);
}

/* ============================================================
   RENDER RESULTS
============================================================ */
function renderSafetyStockResults(row) {

    document.querySelector("#ss-results").classList.remove("hidden");

    renderSafetyStockKPIs(row);
    renderSafetyStockInsights(row);
    renderSafetyStockWhatIf(row);
    renderSafetyStockTable(row);
    renderSafetyStockChart(row);
}

/* ============================================================
   KPIs
============================================================ */
function renderSafetyStockKPIs(row) {

    document.querySelector("#ss-std").textContent = row.std_daily_usage ?? 0;
    document.querySelector("#ss-lead").textContent = row.lead_time ?? 0;
    document.querySelector("#ss-service").textContent = row.service_level ?? 0;
    document.querySelector("#ss-value").textContent = row.safety_stock ?? 0;
}

/* ============================================================
   INSIGHTS
============================================================ */
function renderSafetyStockInsights(row) {
    const box = document.querySelector("#ss-insights");
    box.innerHTML = "";

    const std = row.std_daily_usage ?? 0;
    const lead = row.lead_time ?? 0;
    const service = row.service_level ?? 0;

    if (std === 0) {
        box.innerHTML += `
            <div class="insight-card insight-positive">
                لا يوجد تذبذب في الطلب — مخزون الأمان سيكون منخفضاً.
            </div>
        `;
    } else if (std < 5) {
        box.innerHTML += `
            <div class="insight-card insight-neutral">
                التذبذب منخفض (${std}) — مخزون الأمان مستقر.
            </div>
        `;
    } else {
        box.innerHTML += `
            <div class="insight-card insight-negative">
                التذبذب مرتفع (${std}) — يفضل مراقبة الطلب.
            </div>
        `;
    }

    if (lead <= 3) {
        box.innerHTML += `
            <div class="insight-card insight-positive">
                مدة التوريد قصيرة (${lead} أيام).
            </div>
        `;
    } else if (lead <= 7) {
        box.innerHTML += `
            <div class="insight-card insight-neutral">
                مدة التوريد متوسطة (${lead} أيام).
            </div>
        `;
    } else {
        box.innerHTML += `
            <div class="insight-card insight-negative">
                مدة التوريد طويلة (${lead} أيام).
            </div>
        `;
    }

    if (service >= 2.33) {
        box.innerHTML += `
            <div class="insight-card insight-positive">
                مستوى الخدمة مرتفع جداً (99%).
            </div>
        `;
    } else if (service >= 1.65) {
        box.innerHTML += `
            <div class="insight-card insight-neutral">
                مستوى الخدمة قياسي (95%).
            </div>
        `;
    } else {
        box.innerHTML += `
            <div class="insight-card insight-negative">
                مستوى الخدمة منخفض (90%).
            </div>
        `;
    }
}

/* ============================================================
   WHAT-IF SIMULATION
============================================================ */
function renderSafetyStockWhatIf(row) {
    const box = document.querySelector("#ss-whatif");
    box.innerHTML = "";

    const std = row.std_daily_usage ?? 0;
    const lead = row.lead_time ?? 0;

    const scenarios = [
        { label: "Service 90%", z: 1.28 },
        { label: "Service 95%", z: 1.65 },
        { label: "Service 99%", z: 2.33 }
    ];

    scenarios.forEach(s => {
        const ss = Math.round(std * Math.sqrt(lead) * s.z);

        box.innerHTML += `
            <div class="insight-card insight-neutral">
                عند مستوى خدمة <b>${s.label}</b> سيكون مخزون الأمان ≈ <b>${ss}</b>
            </div>
        `;
    });
}

/* ============================================================
   TABLE
============================================================ */
function renderSafetyStockTable(row) {
    const tbody = document.querySelector("#ss-table-body");
    tbody.innerHTML = "";

    const tr = document.createElement("tr");
    tr.innerHTML = `
        <td>${row.item_id}</td>
        <td>${row.warehouse_id}</td>
        <td>${row.std_daily_usage}</td>
        <td>${row.lead_time}</td>
        <td>${row.service_level}</td>
        <td>${row.safety_stock}</td>
    `;
    tbody.appendChild(tr);
}

/* ============================================================
   CHART
============================================================ */
function renderSafetyStockChart(row) {

    const ctx = document.getElementById("ss-chart");
    if (!ctx) return;

    if (SS_CHART) SS_CHART.destroy();

    const std = row.std_daily_usage ?? 0;
    const lead = row.lead_time ?? 0;
    const service = row.service_level ?? 0;
    const ss = row.safety_stock ?? 0;

    SS_CHART = new Chart(ctx, {
        type: "bar",
        data: {
            labels: [
                "الانحراف اليومي",
                "مدة التوريد",
                "مستوى الخدمة",
                "مخزون الأمان"
            ],
            datasets: [
                {
                    label: "القيم",
                    data: [std, lead, service, ss],
                    backgroundColor: [
                        "#4fc3f7",
                        "#ffca28",
                        "#ab47bc",
                        "#66bb6a"
                    ]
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