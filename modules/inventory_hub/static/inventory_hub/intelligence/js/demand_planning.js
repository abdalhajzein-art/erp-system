/* ============================================================
   DEMAND PLANNING SECTION ENGINE — Advanced Intelligence
============================================================ */

let DP_ITEMS = [];
let DP_SELECTED = null;
let DP_CHART = null;

/* ============================================================
   LOAD WAREHOUSES (FIXED)
============================================================ */
async function loadWarehousesForDemandPlanning() {
    const select = document.querySelector("#dp-warehouse");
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
        console.error("❌ فشل تحميل المستودعات للـ Demand Planning", e);
    }
}

/* ============================================================
   ENTRY POINT
============================================================ */
function initDemandPlanningSection() {
    console.log("🔥 initDemandPlanningSection() started");

    loadWarehousesForDemandPlanning().then(() => {
        loadDpItemsForWarehouse();
    });

    document.querySelector("#dp-warehouse")
        ?.addEventListener("change", loadDpItemsForWarehouse);

    setupDpSmartSearch();

    document.querySelector("#dp-run")
        ?.addEventListener("click", runDemandPlanning);
}

/* ============================================================
   LOAD ITEMS FOR WAREHOUSE
============================================================ */
async function loadDpItemsForWarehouse() {
    const wid = document.querySelector("#dp-warehouse")?.value;
    if (!wid) return;

    const raw = await apiGet(`/api/intelligence/warehouse-items-aging?warehouse_id=${wid}`);

    if (!raw.ok) return uieToast.error("فشل تحميل الأصناف");

    DP_ITEMS = raw.items || [];
}

/* ============================================================
   SMART SEARCH
============================================================ */
function setupDpSmartSearch() {

    const input = document.querySelector("#dp-item-search");
    const box = document.querySelector("#dp-item-results");

    if (!input || !box) return;

    input.addEventListener("input", () => {
        const q = input.value.trim().toLowerCase();

        if (!q) {
            box.classList.add("hidden");
            return;
        }

        const results = DP_ITEMS.filter(i => {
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
            div.onclick = () => selectDpItem(i);
            box.appendChild(div);
        });

        box.classList.remove("hidden");
    });
}

/* ============================================================
   SELECT ITEM
============================================================ */
function selectDpItem(item) {
    DP_SELECTED = item;

    document.querySelector("#dp-item-search").value =
        `${item.code} — ${item.name}`;

    document.querySelector("#dp-item-results").classList.add("hidden");
}

/* ============================================================
   RUN DEMAND PLANNING
============================================================ */
async function runDemandPlanning() {

    if (!DP_SELECTED)
        return uieToast.error("اختر صنفاً أولاً");

    const wid = document.querySelector("#dp-warehouse").value;
    if (!wid)
        return uieToast.error("اختر مستودعاً");

    const period = document.querySelector("#dp-period").value || "30";

    // 🔥 API expects: item, warehouse, period
    const params = new URLSearchParams({
        item: DP_SELECTED.item_id || DP_SELECTED.id,
        warehouse: wid,
        period: period,
    });

    const url = `/api/intelligence/demand_planning?` + params.toString();

    console.log("🔍 FINAL DEMAND PLANNING URL:", url);

    const raw = await apiGet(url);
    if (!raw.ok) return uieToast.error(raw.error);

    const itemData = (raw.items && raw.items[0]) || null;
    if (!itemData) {
        return uieToast.error("لا توجد بيانات لتخطيط الطلب");
    }

    renderDemandPlanningResults(itemData, raw.kpis || {});
}

/* ============================================================
   RENDER RESULTS
============================================================ */
function renderDemandPlanningResults(row, kpis) {

    document.querySelector("#dp-results").classList.remove("hidden");

    renderDemandPlanningKPIs(row, kpis);
    renderDemandPlanningInsights(row);
    renderDemandPlanningTable(row);
    renderDemandPlanningChart(row);
}

/* ============================================================
   KPIs
============================================================ */
function renderDemandPlanningKPIs(row, kpis) {

    const forecast = kpis.forecast ?? row.forecast ?? 0;
    const available = kpis.available ?? row.available ?? 0;
    const reserved = kpis.reserved ?? row.reserved ?? 0;
    const safety = kpis.safety_stock ?? row.safety_stock ?? 0;
    const rop = kpis.rop ?? row.rop ?? 0;
    const gap = row.gap ?? 0;
    const suggested = row.suggested ?? 0;

    document.querySelector("#dp-forecast").textContent = forecast;
    document.querySelector("#dp-available").textContent = available;
    document.querySelector("#dp-reserved").textContent = reserved;
    document.querySelector("#dp-safety").textContent = safety;
    document.querySelector("#dp-rop").textContent = rop;
    document.querySelector("#dp-gap").textContent = gap;
    document.querySelector("#dp-suggested").textContent = suggested;
}

/* ============================================================
   INSIGHTS
============================================================ */
function renderDemandPlanningInsights(row) {
    const box = document.querySelector("#dp-insights");
    box.innerHTML = "";

    const forecast = row.forecast ?? 0;
    const available = row.available ?? 0;
    const reserved = row.reserved ?? 0;
    const safety = row.safety_stock ?? 0;
    const rop = row.rop ?? 0;
    const gap = row.gap ?? 0;
    const suggested = row.suggested ?? 0;

    const netAvailable = available - reserved;

    if (netAvailable <= rop) {
        box.innerHTML += `
            <div class="insight-card insight-negative">
                المخزون الصافي (${netAvailable}) عند أو أقل من نقطة إعادة الطلب (${rop}) — يفضل مراجعة الشراء فوراً.
            </div>
        `;
    } else {
        box.innerHTML += `
            <div class="insight-card insight-positive">
                المخزون الصافي (${netAvailable}) أعلى من نقطة إعادة الطلب (${rop}) — لا يوجد خطر فوري على توفر الصنف.
            </div>
        `;
    }

    if (suggested > 0) {
        box.innerHTML += `
            <div class="insight-card insight-neutral">
                هناك فجوة مقدارها ${gap} بين الطلب المتوقع + مخزون الأمان وبين المخزون المتاح — الكمية المقترحة للشراء هي ${suggested}.
            </div>
        `;
    } else {
        box.innerHTML += `
            <div class="insight-card insight-positive">
                لا توجد فجوة حالية بين الطلب المتوقع ومخزون الأمان والمخزون المتاح — لا حاجة لشراء إضافي في الفترة الحالية.
            </div>
        `;
    }

    if (forecast > netAvailable) {
        box.innerHTML += `
            <div class="insight-card insight-negative">
                الطلب المتوقع (${forecast}) أعلى من المخزون الصافي (${netAvailable}) — قد يحدث عجز إذا لم يتم التخطيط للشراء.
            </div>
        `;
    } else {
        box.innerHTML += `
            <div class="insight-card insight-neutral">
                المخزون الصافي (${netAvailable}) يغطي الطلب المتوقع (${forecast}) للفترة المحددة.
            </div>
        `;
    }
}

/* ============================================================
   TABLE
============================================================ */
function renderDemandPlanningTable(row) {
    const tbody = document.querySelector("#dp-table-body");
    tbody.innerHTML = "";

    const tr = document.createElement("tr");
    tr.innerHTML = `
        <td>${row.item_name}</td>
        <td>${row.warehouse_name}</td>
        <td>${row.forecast}</td>
        <td>${row.available}</td>
        <td>${row.reserved}</td>
        <td>${row.safety_stock}</td>
        <td>${row.rop}</td>
        <td>${row.gap}</td>
        <td>${row.suggested}</td>
    `;
    tbody.appendChild(tr);
}

/* ============================================================
   CHART
============================================================ */
function renderDemandPlanningChart(row) {

    const ctx = document.getElementById("dp-chart");
    if (!ctx) return;

    if (DP_CHART) DP_CHART.destroy();

    const forecast = row.forecast ?? 0;
    const available = row.available ?? 0;
    const reserved = row.reserved ?? 0;
    const safety = row.safety_stock ?? 0;
    const rop = row.rop ?? 0;
    const suggested = row.suggested ?? 0;
    const netAvailable = available - reserved;

    DP_CHART = new Chart(ctx, {
        type: "bar",
        data: {
            labels: [
                "الطلب المتوقع",
                "المتاح الصافي",
                "مخزون الأمان",
                "ROP",
                "المقترح للشراء"
            ],
            datasets: [
                {
                    label: "القيم",
                    data: [
                        forecast,
                        netAvailable,
                        safety,
                        rop,
                        suggested
                    ],
                    backgroundColor: [
                        "#ffca28",
                        "#4fc3f7",
                        "#66bb6a",
                        "#ab47bc",
                        "#ef5350"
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