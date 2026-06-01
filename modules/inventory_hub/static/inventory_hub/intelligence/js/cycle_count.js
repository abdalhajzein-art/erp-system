/* ============================================================
   CYCLE COUNT — Inventory Accuracy Intelligence
============================================================ */

let CC_ITEMS = [];
let CC_SELECTED = null;

/* ============================================================
   ENTRY POINT
============================================================ */
function initCycleCountSection() {
    console.log("🔥 initCycleCountSection() started");

    // 1) تحميل المستودعات
    WarehouseService.fillSelect("#cc-warehouse", "active").then(() => {
        loadCcItemsForWarehouse();
    });

    // 2) عند تغيير المستودع
    document.querySelector("#cc-warehouse")
        ?.addEventListener("change", () => {
            resetCycleCountState();
            loadCcItemsForWarehouse();
        });

    // 3) Smart Search
    setupCcSmartSearch();

    // 4) زر التشغيل
    document.querySelector("#cc-run")
        ?.addEventListener("click", () => {
            resetCycleCountResults();
            runCycleCountAnalysis();
        });
}

/* ============================================================
   RESET STATE
============================================================ */
function resetCycleCountState() {
    CC_SELECTED = null;

    document.querySelector("#cc-item-search").value = "";
    document.querySelector("#cc-item-results").classList.add("hidden");

    document.querySelector("#cc-ref-id").value = "";

    document.querySelector("#cc-results").classList.add("hidden");

    document.querySelector("#cc-total").textContent = "0";
    document.querySelector("#cc-accuracy").textContent = "0%";
    document.querySelector("#cc-over").textContent = "0";
    document.querySelector("#cc-short").textContent = "0";
    document.querySelector("#cc-net").textContent = "0";

    document.querySelector("#cc-table-body").innerHTML = "";
}

/* ============================================================
   RESET RESULTS ONLY
============================================================ */
function resetCycleCountResults() {
    document.querySelector("#cc-results").classList.add("hidden");

    document.querySelector("#cc-total").textContent = "0";
    document.querySelector("#cc-accuracy").textContent = "0%";
    document.querySelector("#cc-over").textContent = "0";
    document.querySelector("#cc-short").textContent = "0";
    document.querySelector("#cc-net").textContent = "0";

    document.querySelector("#cc-table-body").innerHTML = "";
}

/* ============================================================
   LOAD ITEMS FOR SELECTED WAREHOUSE
============================================================ */
async function loadCcItemsForWarehouse() {
    const wid = document.querySelector("#cc-warehouse")?.value;
    if (!wid) return;

    const raw = await apiGet(`/api/intelligence/warehouse-items?warehouse_id=${wid}`);

    if (!raw.ok) return uieToast.error("فشل تحميل الأصناف");

    CC_ITEMS = raw.items || [];
}

/* ============================================================
   SMART SEARCH
============================================================ */
function setupCcSmartSearch() {

    const input = document.querySelector("#cc-item-search");
    const box = document.querySelector("#cc-item-results");

    if (!input || !box) return;

    input.addEventListener("input", () => {
        const q = input.value.trim().toLowerCase();

        if (!q) {
            box.classList.add("hidden");
            return;
        }

        const results = CC_ITEMS.filter(i => {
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
            div.onclick = () => selectCcItem(i);
            box.appendChild(div);
        });

        box.classList.remove("hidden");
    });
}

/* ============================================================
   SELECT ITEM
============================================================ */
function selectCcItem(item) {
    CC_SELECTED = item;

    document.querySelector("#cc-item-search").value =
        `${item.code} — ${item.name}`;

    document.querySelector("#cc-item-results").classList.add("hidden");
}

/* ============================================================
   RUN ANALYSIS
============================================================ */
async function runCycleCountAnalysis() {

    const wid = document.querySelector("#cc-warehouse").value;
    if (!wid)
        return uieToast.error("اختر مستودعاً");

    const item = CC_SELECTED?.id ?? null;
    const refId = document.querySelector("#cc-ref-id")?.value.trim();
    const from = document.querySelector("#cc-date-from").value || "";
    const to = document.querySelector("#cc-date-to").value || "";

    let url = `/api/intelligence/cycle_count?warehouse_id=${wid}`;

    if (item !== null) url += `&item_id=${item}`;
    if (refId) url += `&reference_id=${refId}`;
    if (from) url += `&date_from=${from}`;
    if (to) url += `&date_to=${to}`;

    const raw = await apiGet(url);
    if (!raw.ok) return uieToast.error(raw.error);

    renderCycleCountResults(raw.items, raw.kpis);
}

/* ============================================================
   RENDER RESULTS
============================================================ */
function renderCycleCountResults(items, kpis) {

    document.querySelector("#cc-results").classList.remove("hidden");

    renderCycleCountKPIs(kpis);
    renderCycleCountTable(items);
}

/* ============================================================
   KPIs
============================================================ */
function renderCycleCountKPIs(k) {
    document.querySelector("#cc-total").textContent = k.total_counted || 0;
    document.querySelector("#cc-accuracy").textContent = `${k.accuracy || 0}%`;
    document.querySelector("#cc-over").textContent = k.total_over || 0;
    document.querySelector("#cc-short").textContent = k.total_short || 0;
    document.querySelector("#cc-net").textContent = k.net_variance || 0;
}

/* ============================================================
   TABLE
============================================================ */
function renderCycleCountTable(items) {
    const tbody = document.querySelector("#cc-table-body");
    tbody.innerHTML = "";

    items.forEach(r => {
        const tr = document.createElement("tr");
        tr.innerHTML = `
            <td>${r.date}</td>
            <td>${r.item_name}</td>
            <td>${r.warehouse_name}</td>
            <td>${r.movement_type}</td>
            <td>${r.quantity}</td>
            <td>${r.variance}</td>
            <td>${r.reference_type}</td>
            <td>${r.reference_id}</td>
            <td>${r.note}</td>
        `;
        tbody.appendChild(tr);
    });
}