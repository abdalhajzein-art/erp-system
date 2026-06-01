/* ============================================================
   CORRECTIONS — Stock Corrections Intelligence
============================================================ */

let CORR_ITEMS = [];
let CORR_SELECTED = null;


async function corrLoadWarehouses(selector) {
    try {
        const res = await apiGet("/api/inventory/warehouses");

        if (!res.ok) {
            console.error("❌ فشل تحميل المستودعات");
            return false;
        }

        const select = document.querySelector(selector);
        if (!select) return false;

        select.innerHTML = "";

        res.items.forEach(w => {
            const opt = document.createElement("option");
            opt.value = w.id;
            opt.textContent = w.name;
            select.appendChild(opt);
        });

        return true;

    } catch (err) {
        console.error("❌ خطأ أثناء تحميل المستودعات:", err);
        return false;
    }
}

/* ============================================================
   ENTRY POINT
============================================================ */
function initCorrectionsSection() {
    console.log("🔥 initCorrectionsSection() started");

    WarehouseService.fillSelect("#corr-warehouse", "active").then(() => {
        loadCorrItemsForWarehouse();
    });

    document.querySelector("#corr-warehouse")
        ?.addEventListener("change", () => {
            resetCorrectionsState();
            loadCorrItemsForWarehouse();
        });

    setupCorrSmartSearch();

    document.querySelector("#corr-run")
        ?.addEventListener("click", () => {
            resetCorrectionsResults();
            runCorrectionsAnalysis();
        });
}

/* ============================================================
   RESET STATE
============================================================ */
function resetCorrectionsState() {
    CORR_SELECTED = null;

    document.querySelector("#corr-item-search").value = "";
    document.querySelector("#corr-item-results").classList.add("hidden");

    document.querySelector("#corr-ref-id").value = "";

    document.querySelector("#corr-results").classList.add("hidden");

    document.querySelector("#corr-total").textContent = "0";
    document.querySelector("#corr-in").textContent = "0";
    document.querySelector("#corr-out").textContent = "0";
    // document.querySelector("#corr-net").textContent = "0"; // معلّق

    document.querySelector("#corr-table-body").innerHTML = "";
}

/* ============================================================
   RESET RESULTS ONLY
============================================================ */
function resetCorrectionsResults() {
    document.querySelector("#corr-results").classList.add("hidden");

    document.querySelector("#corr-total").textContent = "0";
    document.querySelector("#corr-in").textContent = "0";
    document.querySelector("#corr-out").textContent = "0";
    // document.querySelector("#corr-net").textContent = "0"; // معلّق

    document.querySelector("#corr-table-body").innerHTML = "";
}

/* ============================================================
   LOAD ITEMS
============================================================ */
async function loadCorrItemsForWarehouse() {
    const wid = document.querySelector("#corr-warehouse")?.value;
    if (!wid) return;

    const raw = await apiGet(`/api/intelligence/warehouse-items?warehouse_id=${wid}`);

    if (!raw.ok) return uieToast.error("فشل تحميل الأصناف");

    CORR_ITEMS = raw.items || [];
}

/* ============================================================
   SMART SEARCH
============================================================ */
function setupCorrSmartSearch() {

    const input = document.querySelector("#corr-item-search");
    const box = document.querySelector("#corr-item-results");

    if (!input || !box) return;

    input.addEventListener("input", () => {
        const q = input.value.trim().toLowerCase();

        if (!q) {
            box.classList.add("hidden");
            return;
        }

        const results = CORR_ITEMS.filter(i => {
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
            div.onclick = () => selectCorrItem(i);
            box.appendChild(div);
        });

        box.classList.remove("hidden");
    });
}

/* ============================================================
   SELECT ITEM
============================================================ */
function selectCorrItem(item) {
    CORR_SELECTED = item;

    document.querySelector("#corr-item-search").value =
        `${item.code} — ${item.name}`;

    document.querySelector("#corr-item-results").classList.add("hidden");
}

/* ============================================================
   RUN ANALYSIS
============================================================ */
async function runCorrectionsAnalysis() {

    const wid = document.querySelector("#corr-warehouse").value;
    if (!wid)
        return uieToast.error("اختر مستودعاً");

    const item = CORR_SELECTED?.id ?? null;
    const refId = document.querySelector("#corr-ref-id")?.value.trim();
    const from = document.querySelector("#corr-date-from").value || "";
       const to = document.querySelector("#corr-date-to").value || "";

    let url = `/api/intelligence/corrections?warehouse_id=${wid}`;

    if (item !== null) url += `&item_id=${item}`;
    if (refId) url += `&reference_id=${refId}`;
    if (from) url += `&date_from=${from}`;
    if (to) url += `&date_to=${to}`;

    const raw = await apiGet(url);
    if (!raw.ok) return uieToast.error(raw.error);

    renderCorrectionsResults(raw.items, raw.kpis);
}

/* ============================================================
   RENDER RESULTS
============================================================ */
function renderCorrectionsResults(items, kpis) {

    document.querySelector("#corr-results").classList.remove("hidden");

    renderCorrectionsKPIs(kpis);
    renderCorrectionsTable(items);
}

/* ============================================================
   KPIs
============================================================ */
function renderCorrectionsKPIs(k) {

    console.log("API CORRECTIONS:", k);

    document.querySelector("#corr-opening").textContent =
        k.opening_stock ?? "—";

    document.querySelector("#corr-closing").textContent =
        k.closing_stock ?? "—";

    document.querySelector("#corr-total").textContent =
        k.total_corrections ?? 0;

    document.querySelector("#corr-in").textContent =
        k.total_corr_in ?? 0;

    document.querySelector("#corr-out").textContent =
        k.total_corr_out ?? 0;

    document.querySelector("#corr-volume").textContent =
        k.total_volume ?? 0;

    // 🔥 مخفي في الواجهة، لذلك معلّق
    // document.querySelector("#corr-net").textContent =
    //     k.net_change ?? 0;
}

/* ============================================================
   TABLE
============================================================ */
function renderCorrectionsTable(items) {
    const tbody = document.querySelector("#corr-table-body");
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