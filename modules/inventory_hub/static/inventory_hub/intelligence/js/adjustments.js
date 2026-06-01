/* ============================================================
   ADJUSTMENTS — Stock Adjustments Intelligence
============================================================ */

let ADJ_ITEMS = [];
let ADJ_SELECTED = null;

/* ============================================================
   ENTRY POINT
============================================================ */
function initAdjustmentsSection() {
    console.log("🔥 initAdjustmentsSection() started");

    loadWarehouses("#adj-warehouse").then(() => {
        loadAdjItemsForWarehouse();
    });

    document.querySelector("#adj-warehouse")
        ?.addEventListener("change", () => {
            resetAdjustmentsState();
            loadAdjItemsForWarehouse();
        });

    setupAdjSmartSearch();

    document.querySelector("#adj-run")
        ?.addEventListener("click", () => {
            resetAdjustmentsResults();
            runAdjustmentsAnalysis();
        });
}

/* ============================================================
   RESET STATE
============================================================ */
function resetAdjustmentsState() {
    ADJ_SELECTED = null;

    document.querySelector("#adj-item-search").value = "";
    document.querySelector("#adj-item-results").classList.add("hidden");

    document.querySelector("#adj-ref-id").value = "";

    document.querySelector("#adj-results").classList.add("hidden");

    document.querySelector("#adj-total").textContent = "0";
    document.querySelector("#adj-in").textContent = "0";
    document.querySelector("#adj-out").textContent = "0";
    document.querySelector("#adj-net").textContent = "0";

    document.querySelector("#adj-table-body").innerHTML = "";
}

/* ============================================================
   RESET RESULTS ONLY
============================================================ */
function resetAdjustmentsResults() {
    document.querySelector("#adj-results").classList.add("hidden");

    document.querySelector("#adj-total").textContent = "0";
    document.querySelector("#adj-in").textContent = "0";
    document.querySelector("#adj-out").textContent = "0";
    document.querySelector("#adj-net").textContent = "0";

    document.querySelector("#adj-table-body").innerHTML = "";
}

/* ============================================================
   LOAD ITEMS
============================================================ */
async function loadAdjItemsForWarehouse() {
    const wid = document.querySelector("#adj-warehouse")?.value;
    if (!wid) return;

    const raw = await apiGet(`/api/intelligence/warehouse-items?warehouse_id=${wid}`);

    if (!raw.ok) return uieToast.error("فشل تحميل الأصناف");

    ADJ_ITEMS = raw.items || [];
}

/* ============================================================
   SMART SEARCH
============================================================ */
function setupAdjSmartSearch() {

    const input = document.querySelector("#adj-item-search");
    const box = document.querySelector("#adj-item-results");

    if (!input || !box) return;

    input.addEventListener("input", () => {
        const q = input.value.trim().toLowerCase();

        if (!q) {
            box.classList.add("hidden");
            return;
        }

        const results = ADJ_ITEMS.filter(i => {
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
            div.onclick = () => selectAdjItem(i);
            box.appendChild(div);
        });

        box.classList.remove("hidden");
    });
}

/* ============================================================
   LOAD WAREHOUSES
============================================================ */
async function loadWarehouses(selector) {
    const el = document.querySelector(selector);
    if (!el) return;

    const items = await WarehouseService.getAll();

    el.innerHTML = "";

    items.forEach(w => {
        const opt = document.createElement("option");
        opt.value = w.id;
        opt.textContent = w.name;
        el.appendChild(opt);
    });
}

/* ============================================================
   SELECT ITEM
============================================================ */
function selectAdjItem(item) {
    ADJ_SELECTED = item;

    document.querySelector("#adj-item-search").value =
        `${item.code} — ${item.name}`;

    document.querySelector("#adj-item-results").classList.add("hidden");
}

/* ============================================================
   RUN ANALYSIS
============================================================ */
async function runAdjustmentsAnalysis() {

    const wid = document.querySelector("#adj-warehouse").value;
    if (!wid)
        return uieToast.error("اختر مستودعاً");

    const item = ADJ_SELECTED?.id ?? null;
    const refId = document.querySelector("#adj-ref-id")?.value.trim();    
    const from = document.querySelector("#adj-date-from").value || "";
    const to = document.querySelector("#adj-date-to").value || "";

    let url = `/api/intelligence/adjustments?warehouse_id=${wid}`;

    if (item !== null) url += `&item_id=${item}`;
    if (refId) url += `&reference_id=${refId}`;
    if (from) url += `&date_from=${from}`;
    if (to) url += `&date_to=${to}`;

    const raw = await apiGet(url);
    if (!raw.ok) return uieToast.error(raw.error);

    renderAdjustmentsResults(raw.items, raw.kpis);
}

/* ============================================================
   RENDER RESULTS
============================================================ */
function renderAdjustmentsResults(items, kpis) {

    document.querySelector("#adj-results").classList.remove("hidden");

    renderAdjustmentsKPIs(kpis);
    renderAdjustmentsTable(items);
}

/* ============================================================
   KPIs
============================================================ */
function renderAdjustmentsKPIs(k) {
    document.querySelector("#adj-total").textContent = k.total_adjustments || 0;
    document.querySelector("#adj-in").textContent = k.total_adj_in || 0;
    document.querySelector("#adj-out").textContent = k.total_adj_out || 0;
    document.querySelector("#adj-net").textContent = k.net_adjustment || 0;
}

/* ============================================================
   TABLE
============================================================ */
function renderAdjustmentsTable(items) {
    const tbody = document.querySelector("#adj-table-body");
    tbody.innerHTML = "";

    items.forEach(r => {
        const tr = document.createElement("tr");
        tr.innerHTML = `
            <td>${r.date}</td>
            <td>${r.item_name}</td>
            <td>${r.warehouse_name}</td>
            <td>${r.movement_type}</td>
            <td>${r.quantity}</td>
            <td>${r.reference_type}</td>
            <td>${r.reference_id}</td>
            <td>${r.note}</td>
        `;
        tbody.appendChild(tr);
    });
}