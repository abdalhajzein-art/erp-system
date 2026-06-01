/* ============================================================
   AGING SECTION ENGINE — For Intelligence Hub Tabs
============================================================ */

let AGING_ITEMS = [];
let AGING_SELECTED = null;

/* ============================================================
   LOAD WAREHOUSES (FIXED)
============================================================ */
async function loadWarehousesForAging() {
    const select = document.querySelector("#aging-warehouse");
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
        console.error("❌ فشل تحميل المستودعات للـ Aging", e);
    }
}

/* ============================================================
   ENTRY POINT
============================================================ */
function initAgingSection() {
    console.log("🔥 initAgingSection() started");

    loadWarehousesForAging().then(() => {
        loadItemsForWarehouse();
    });

    document.querySelector("#aging-warehouse")
        ?.addEventListener("change", loadItemsForWarehouse);

    setupSmartSearch();

    document.querySelector("#aging-run")
        ?.addEventListener("click", runAgingAnalysis);
}

/* ============================================================
   LOAD ITEMS FOR WAREHOUSE
============================================================ */
async function loadItemsForWarehouse() {
    const wid = document.querySelector("#aging-warehouse")?.value;
    if (!wid) return;

    console.log("📦 تحميل أصناف المستودع:", wid);

    const raw = await apiGet(`/api/intelligence/warehouse-items-aging?warehouse_id=${wid}`);

    console.log("📥 رد API الأصناف:", raw);

    if (!raw.ok) {
        return uieToast.error("فشل تحميل الأصناف");
    }

    AGING_ITEMS = raw.items || [];
}

/* ============================================================
   SMART SEARCH
============================================================ */
function setupSmartSearch() {

    const input = document.querySelector("#aging-item-search");
    const box = document.querySelector("#aging-item-results");

    if (!input || !box) return;

    input.addEventListener("input", () => {
        const q = input.value.trim().toLowerCase();

        if (!q) {
            box.classList.add("hidden");
            return;
        }

        const results = AGING_ITEMS.filter(i => {
            const name = (i.name || "").toString().toLowerCase();
            const code = (i.code || "").toString().toLowerCase();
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
            div.onclick = () => selectItem(i);
            box.appendChild(div);
        });

        box.classList.remove("hidden");
    });
}

/* ============================================================
   SELECT ITEM
============================================================ */
function selectItem(item) {
    AGING_SELECTED = item;

    document.querySelector("#aging-item-search").value =
        `${item.code} — ${item.name}`;

    document.querySelector("#aging-item-results").classList.add("hidden");
}

/* ============================================================
   RUN AGING ANALYSIS
============================================================ */
async function runAgingAnalysis() {

    if (!AGING_SELECTED)
        return uieToast.error("اختر صنفاً أولاً");

    const wid = document.querySelector("#aging-warehouse").value;
    if (!wid)
        return uieToast.error("اختر مستودعاً");

    const itemId = AGING_SELECTED.item_id || AGING_SELECTED.id;

    const url =
        `/api/intelligence/aging?item_id=${itemId}` +
        `&warehouse_id=${wid}` +
        `&on_hand=${AGING_SELECTED.on_hand}` +
        `&unit_cost=${AGING_SELECTED.unit_cost}`;

    const raw = await apiGet(url);
    if (!raw.ok) return uieToast.error(raw.error);

    renderAgingResults(raw.item);
}

/* ============================================================
   RENDER RESULTS
============================================================ */
function renderAgingResults(i) {

    document.querySelector("#aging-results").classList.remove("hidden");

    document.querySelector("#aging-days").textContent = i.days_since_last_movement;
    document.querySelector("#aging-status").textContent = i.status;
    document.querySelector("#aging-dead-value").textContent = i.dead_value;

    const box = document.querySelector("#aging-movements");
    box.innerHTML = "";

    if (!i.movements || !i.movements.length) {
        box.innerHTML = "<p>لا يوجد حركات مسجلة</p>";
        return;
    }

    i.movements.forEach(m => {
        const div = document.createElement("div");
        div.className = "uie-list-row";
        div.innerHTML = `
            <div>${m.type === "IN" ? "إدخال" : "إخراج"} — ${m.qty}</div>
            <div class="uie-list-sub">${m.date}</div>
        `;
        box.appendChild(div);
    });
}