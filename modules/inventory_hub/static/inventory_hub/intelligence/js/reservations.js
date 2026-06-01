/* ============================================================
   RESERVATIONS — Intelligence Engine (READ-ONLY VERSION)
============================================================ */

let RES_ITEMS = [];
let RES_SELECTED = null;

/* ============================================================
   LOAD WAREHOUSES (FIXED)
============================================================ */
async function loadWarehousesForReservations() {
    const select = document.querySelector("#res-warehouse");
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
        console.error("❌ فشل تحميل المستودعات للـ Reservations", e);
    }
}

/* ============================================================
   ENTRY POINT
============================================================ */
function initReservationsSection() {
    console.log("🔥 initReservationsSection() started");

    loadWarehousesForReservations().then(() => {
        loadResItemsForWarehouse();
    });

    document.querySelector("#res-warehouse")
        ?.addEventListener("change", loadResItemsForWarehouse);

    setupResSmartSearch();

    document.querySelector("#res-run")
        ?.addEventListener("click", runReservationsAnalysis);
}

/* ============================================================
   LOAD ITEMS FOR WAREHOUSE
============================================================ */
async function loadResItemsForWarehouse() {
    const wid = document.querySelector("#res-warehouse")?.value;
    if (!wid) return;

    const raw = await apiGet(`/api/intelligence/warehouse-items-aging?warehouse_id=${wid}`);

    if (!raw || !raw.ok) {
        console.error("❌ فشل تحميل الأصناف");
        RES_ITEMS = [];
        return;
    }

    RES_ITEMS = raw.items || [];
}

/* ============================================================
   SMART SEARCH
============================================================ */
function setupResSmartSearch() {

    const input = document.querySelector("#res-item-search");
    const box = document.querySelector("#res-item-results");

    if (!input || !box) return;

    input.addEventListener("input", () => {
        const q = input.value.trim().toLowerCase();

        if (!q) {
            box.classList.add("hidden");
            return;
        }

        const results = RES_ITEMS.filter(i => {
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
            div.onclick = () => selectResItem(i);
            box.appendChild(div);
        });

        box.classList.remove("hidden");
    });
}

/* ============================================================
   SELECT ITEM
============================================================ */
function selectResItem(item) {
    RES_SELECTED = item;

    document.querySelector("#res-item-search").value =
        `${item.code} — ${item.name}`;

    document.querySelector("#res-item-results").classList.add("hidden");
}

/* ============================================================
   RUN RESERVATIONS ANALYSIS
============================================================ */
async function runReservationsAnalysis() {

    if (!RES_SELECTED) {
        console.error("❌ اختر صنفاً أولاً");
        return;
    }

    const wid = document.querySelector("#res-warehouse").value;
    if (!wid) {
        console.error("❌ اختر مستودعاً");
        return;
    }

    const status = document.querySelector("#res-status").value || "";

    const itemId = RES_SELECTED.item_id || RES_SELECTED.id;

    const url =
        `/api/intelligence/reservations?item_id=${itemId}` +
        `&warehouse_id=${wid}` +
        `&status=${status}`;

    const raw = await apiGet(url);

    if (!raw || !raw.ok) {
        console.error("❌", raw?.error || "فشل تحميل البيانات");
        return;
    }

    renderReservationsResults(raw);
}

/* ============================================================
   RENDER RESULTS
============================================================ */
function renderReservationsResults(raw) {

    document.querySelector("#res-results").classList.remove("hidden");

    renderResKPIs(raw.kpis || {});
    renderResInsights(raw || {});
    renderResWhatIf(raw || {});
    renderResTable(raw.items || []);
}

/* ============================================================
   KPIs
============================================================ */
function renderResKPIs(kpis) {

    document.querySelector("#res-total-count").textContent =
        kpis.total_reservations ?? 0;

    document.querySelector("#res-total-qty").textContent =
        kpis.total_reserved_qty ?? 0;
}

/* ============================================================
   INSIGHTS
============================================================ */
function renderResInsights(raw) {
    const box = document.querySelector("#res-insights");
    box.innerHTML = "";

    const count = raw.kpis?.total_reservations ?? 0;
    const qty = raw.kpis?.total_reserved_qty ?? 0;

    if (count === 0) {
        box.innerHTML += `
            <div class="insight-card insight-neutral">
                لا توجد حجوزات على هذا الصنف في هذا المستودع.
            </div>
        `;
        return;
    }

    if (qty > 0 && qty <= 10) {
        box.innerHTML += `
            <div class="insight-card insight-positive">
                الكمية المحجوزة منخفضة (${qty}) — لا يوجد ضغط على المخزون.
            </div>
        `;
    } else if (qty > 10 && qty <= 50) {
        box.innerHTML += `
            <div class="insight-card insight-neutral">
                الكمية المحجوزة متوسطة (${qty}) — يفضل مراقبة الطلبات.
            </div>
        `;
    } else {
        box.innerHTML += `
            <div class="insight-card insight-negative">
                الكمية المحجوزة مرتفعة (${qty}) — قد يؤثر ذلك على ROP و Safety Stock.
            </div>
        `;
    }
}

/* ============================================================
   WHAT-IF SIMULATION
============================================================ */
function renderResWhatIf(raw) {
    const box = document.querySelector("#res-whatif");
    box.innerHTML = "";

    const qty = raw.kpis?.total_reserved_qty ?? 0;

    const scenarios = [
        { label: "زيادة الحجوزات 10%", factor: 1.10 },
        { label: "زيادة الحجوزات 20%", factor: 1.20 },
        { label: "انخفاض الحجوزات 10%", factor: 0.90 },
        { label: "انخفاض الحجوزات 20%", factor: 0.80 }
    ];

    scenarios.forEach(s => {
        const newQty = Math.round(qty * s.factor);

        box.innerHTML += `
            <div class="insight-card insight-neutral">
                <b>${s.label}</b> → كمية محجوزة ≈ <b>${newQty}</b>
            </div>
        `;
    });
}

/* ============================================================
   TABLE
============================================================ */
function renderResTable(rows) {
    const tbody = document.querySelector("#res-table-body");
    tbody.innerHTML = "";

    (rows || []).forEach(r => {
        const tr = document.createElement("tr");
        tr.innerHTML = `
            <td>${r.order_id ?? "-"}</td>
            <td>${r.customer_name ?? "-"}</td>
            <td>${r.warehouse_name ?? "-"}</td>
            <td>${r.item_name ?? "-"}</td>
            <td>${r.reserved_qty ?? 0}</td>
            <td>${r.order_date ?? "-"}</td>
            <td>${r.status ?? "-"}</td>
        `;
        tbody.appendChild(tr);
    });
}