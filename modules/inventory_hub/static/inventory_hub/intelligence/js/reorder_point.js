/* ============================================================
   REORDER POINT (ROP) — Intelligence Engine (READ-ONLY VERSION)
============================================================ */

let ROP_ITEMS = [];
let ROP_SELECTED = null;
let ROP_CHART = null;

/* ============================================================
   LOAD WAREHOUSES (FIXED)
============================================================ */
async function loadWarehousesForReorderPoint() {
    const select = document.querySelector("#rop-warehouse");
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
        console.error("❌ فشل تحميل المستودعات للـ ROP", e);
    }
}

/* ============================================================
   ENTRY POINT
============================================================ */
function initReorderPointSection() {
    console.log("🔥 initReorderPointSection() started");

    loadWarehousesForReorderPoint().then(() => {
        loadRopItemsForWarehouse();
    });

    document.querySelector("#rop-warehouse")
        ?.addEventListener("change", loadRopItemsForWarehouse);

    setupRopSmartSearch();

    document.querySelector("#rop-run")
        ?.addEventListener("click", runReorderPointAnalysis);
}

/* ============================================================
   LOAD ITEMS FOR WAREHOUSE
============================================================ */
async function loadRopItemsForWarehouse() {
    const wid = document.querySelector("#rop-warehouse")?.value;
    if (!wid) return;

    const raw = await apiGet(`/api/intelligence/warehouse-items-aging?warehouse_id=${wid}`);

    if (!raw.ok) return uieToast.error("فشل تحميل الأصناف");

    ROP_ITEMS = raw.items || [];
}

/* ============================================================
   SMART SEARCH
============================================================ */
function setupRopSmartSearch() {

    const input = document.querySelector("#rop-item-search");
    const box = document.querySelector("#rop-item-results");

    if (!input || !box) return;

    input.addEventListener("input", () => {
        const q = input.value.trim().toLowerCase();

        if (!q) {
            box.classList.add("hidden");
            return;
        }

        const results = ROP_ITEMS.filter(i => {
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
            div.onclick = () => selectRopItem(i);
            box.appendChild(div);
        });

        box.classList.remove("hidden");
    });
}

/* ============================================================
   SELECT ITEM
============================================================ */
function selectRopItem(item) {
    ROP_SELECTED = item;

    document.querySelector("#rop-item-search").value =
        `${item.code} — ${item.name}`;

    document.querySelector("#rop-item-results").classList.add("hidden");
}

/* ============================================================
   RUN ROP ANALYSIS
============================================================ */
async function runReorderPointAnalysis() {

    if (!ROP_SELECTED)
        return uieToast.error("اختر صنفاً أولاً");

    const wid = document.querySelector("#rop-warehouse").value;
    if (!wid)
        return uieToast.error("اختر مستودعاً");

    const days = document.querySelector("#rop-days").value || "60";
    const lead = document.querySelector("#rop-lead-time").value || "7";

    const itemId = ROP_SELECTED.item_id || ROP_SELECTED.id;

    const params = new URLSearchParams({
        item_id: itemId,
        warehouse_id: wid,
        days: days,
        lead_time: lead,
    });

    const url = `/api/intelligence/reorder_point?` + params.toString();

    console.log("🔍 FINAL ROP URL:", url);

    const raw = await apiGet(url);
    if (!raw.ok) return uieToast.error(raw.error);

    const row = (raw.items && raw.items[0]) || null;
    if (!row) return uieToast.error("لا توجد بيانات لحساب ROP");

    renderReorderPointResults(row);
}

/* ============================================================
   RENDER RESULTS
============================================================ */
function renderReorderPointResults(row) {

    document.querySelector("#rop-results").classList.remove("hidden");

    renderRopKPIs(row);
    renderRopInsights(row);
    renderRopWhatIf(row);
    renderRopTable(row);
    renderRopChart(row);
}

/* ============================================================
   KPIs
============================================================ */
function renderRopKPIs(row) {

    document.querySelector("#rop-daily").textContent = row.daily_usage ?? 0;
    document.querySelector("#rop-lead").textContent = row.lead_time ?? 0;
    document.querySelector("#rop-safety").textContent = row.safety_stock ?? 0;
    document.querySelector("#rop-value").textContent = row.rop ?? 0;
}

/* ============================================================
   INSIGHTS
============================================================ */
function renderRopInsights(row) {
    const box = document.querySelector("#rop-insights");
    box.innerHTML = "";

    const daily = row.daily_usage ?? 0;
    const lead = row.lead_time ?? 0;
    const safety = row.safety_stock ?? 0;

    if (daily === 0) {
        box.innerHTML += `
            <div class="insight-card insight-negative">
                لا يوجد استهلاك فعلي — ROP سيكون منخفضاً جداً.
            </div>
        `;
    } else if (daily < 5) {
        box.innerHTML += `
            <div class="insight-card insight-neutral">
                الاستهلاك منخفض (${daily}) — ROP مستقر.
            </div>
        `;
    } else {
        box.innerHTML += `
            <div class="insight-card insight-negative">
                الاستهلاك مرتفع (${daily}) — يفضل مراقبة المخزون.
            </div>
        `;
    }

    if (lead <= 3) {
        box.innerHTML += `
            <div class="insight-card insight-positive">
                مدة التوريد قصيرة (${lead} أيام) — المخاطر منخفضة.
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
                مدة التوريد طويلة (${lead} أيام) — ROP يجب أن يكون أعلى.
            </div>
        `;
    }

    if (safety === 0) {
        box.innerHTML += `
            <div class="insight-card insight-negative">
                مخزون الأمان = 0 — أي تأخير قد يسبب نفاد المخزون.
            </div>
        `;
    } else {
        box.innerHTML += `
            <div class="insight-card insight-positive">
                مخزون الأمان يوفر حماية إضافية (${safety}).
            </div>
        `;
    }
}

/* ============================================================
   WHAT-IF SIMULATION
============================================================ */
function renderRopWhatIf(row) {
    const box = document.querySelector("#rop-whatif");
    box.innerHTML = "";

    const daily = row.daily_usage ?? 0;
    const lead = row.lead_time ?? 0;
    const safety = row.safety_stock ?? 0;

    const scenarios = [
        { label: "زيادة الاستهلاك 10%", factor: 1.10 },
        { label: "زيادة الاستهلاك 20%", factor: 1.20 },
        { label: "زيادة مدة التوريد يومين", lead: lead + 2 },
        { label: "زيادة مدة التوريد 5 أيام", lead: lead + 5 }
    ];

    scenarios.forEach(s => {
        const d = s.factor ? daily * s.factor : daily;
        const l = s.lead ?? lead;
        const rop = Math.round(d * l + safety);

        box.innerHTML += `
            <div class="insight-card insight-neutral">
                <b>${s.label}</b> → ROP ≈ <b>${rop}</b>
            </div>
        `;
    });
}

/* ============================================================
   TABLE
============================================================ */
function renderRopTable(row) {
    const tbody = document.querySelector("#rop-table-body");
    tbody.innerHTML = "";

    const tr = document.createElement("tr");
    tr.innerHTML = `
        <td>${row.item_id}</td>
        <td>${row.warehouse_id}</td>
        <td>${row.daily_usage}</td>
        <td>${row.lead_time}</td>
        <td>${row.safety_stock}</td>
        <td>${row.rop}</td>
    `;
    tbody.appendChild(tr);
}

/* ============================================================
   CHART
============================================================ */
function renderRopChart(row) {

    const ctx = document.getElementById("rop-chart");
    if (!ctx) return;

    if (ROP_CHART) ROP_CHART.destroy();

    const daily = row.daily_usage ?? 0;
    const lead = row.lead_time ?? 0;
    const safety = row.safety_stock ?? 0;
    const rop = row.rop ?? 0;

    ROP_CHART = new Chart(ctx, {
        type: "bar",
        data: {
            labels: [
                "الاستهلاك اليومي",
                "مدة التوريد",
                "مخزون الأمان",
                "ROP"
            ],
            datasets: [
                {
                    label: "القيم",
                    data: [daily, lead, safety, rop],
                    backgroundColor: [
                        "#4fc3f7",
                        "#ffca28",
                        "#66bb6a",
                        "#ab47bc"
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