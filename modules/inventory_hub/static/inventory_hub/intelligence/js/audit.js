/* ============================================================
   AUDIT — Inventory Audit & Anomaly Detection
============================================================ */

let AUDIT_ITEMS = [];
let AUDIT_SELECTED = null;

/* ============================================================
   ENTRY POINT
============================================================ */
function initAuditSection() {
    console.log("🔥 initAuditSection() started");

    // تحميل المستودعات
    WarehouseService.fillSelect("#audit-warehouse", "active").then(() => {
        loadAuditItemsForWarehouse();
    });

    // عند تغيير المستودع → إعادة تحميل الأصناف
    document.querySelector("#audit-warehouse")
        ?.addEventListener("change", () => {
            resetAuditState();
            loadAuditItemsForWarehouse();
        });

    // Smart Search
    setupAuditSmartSearch();

    // زر التشغيل
    document.querySelector("#audit-run")
        ?.addEventListener("click", () => {
            resetAuditResults();
            runAuditAnalysis();
        });
}

/* ============================================================
   RESET STATE
============================================================ */
function resetAuditState() {
    AUDIT_SELECTED = null;

    document.querySelector("#audit-item-search").value = "";
    document.querySelector("#audit-item-results").classList.add("hidden");

    document.querySelector("#audit-results").classList.add("hidden");

    document.querySelector("#audit-total").textContent = "0";
    document.querySelector("#audit-matched").textContent = "0";
    document.querySelector("#audit-mismatched").textContent = "0";
    document.querySelector("#audit-accuracy").textContent = "0%";
    document.querySelector("#audit-over").textContent = "0";
    document.querySelector("#audit-short").textContent = "0";
    document.querySelector("#audit-net").textContent = "0";

    document.querySelector("#audit-table-body").innerHTML = "";
    document.querySelector("#audit-insights").innerHTML = "";
}

/* ============================================================
   RESET RESULTS ONLY
============================================================ */
function resetAuditResults() {
    document.querySelector("#audit-results").classList.add("hidden");

    document.querySelector("#audit-total").textContent = "0";
    document.querySelector("#audit-matched").textContent = "0";
    document.querySelector("#audit-mismatched").textContent = "0";
    document.querySelector("#audit-accuracy").textContent = "0%";
    document.querySelector("#audit-over").textContent = "0";
    document.querySelector("#audit-short").textContent = "0";
    document.querySelector("#audit-net").textContent = "0";

    document.querySelector("#audit-table-body").innerHTML = "";
    document.querySelector("#audit-insights").innerHTML = "";
}

/* ============================================================
   LOAD ITEMS FOR SELECTED WAREHOUSE
============================================================ */
async function loadAuditItemsForWarehouse() {
    const wid = document.querySelector("#audit-warehouse")?.value;
    if (!wid) return;

    const raw = await apiGet(`/api/intelligence/warehouse-items?warehouse_id=${wid}`);

    if (!raw.ok) return uieToast.error("فشل تحميل الأصناف");

    AUDIT_ITEMS = raw.items || [];
}

/* ============================================================
   SMART SEARCH
============================================================ */
function setupAuditSmartSearch() {

    const input = document.querySelector("#audit-item-search");
    const box = document.querySelector("#audit-item-results");

    if (!input || !box) return;

    input.addEventListener("input", () => {
        const q = input.value.trim().toLowerCase();

        if (!q) {
            box.classList.add("hidden");
            return;
        }

        const results = AUDIT_ITEMS.filter(i => {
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
            div.onclick = () => selectAuditItem(i);
            box.appendChild(div);
        });

        box.classList.remove("hidden");
    });
}

/* ============================================================
   SELECT ITEM
============================================================ */
function selectAuditItem(item) {
    AUDIT_SELECTED = item;

    document.querySelector("#audit-item-search").value =
        `${item.code} — ${item.name}`;

    document.querySelector("#audit-item-results").classList.add("hidden");
}

/* ============================================================
   RUN ANALYSIS
============================================================ */
async function runAuditAnalysis() {

    const wid = document.querySelector("#audit-warehouse").value;
    if (!wid)
        return uieToast.error("اختر مستودعاً");

    const item = AUDIT_SELECTED?.id ?? null;

    let url = `/api/intelligence/audit?warehouse_id=${wid}`;

    if (item !== null) url += `&item_id=${item}`;

    const raw = await apiGet(url);
    if (!raw.ok) return uieToast.error(raw.error);

    renderAuditResults(raw.items, raw.kpis, raw.insights);
}

/* ============================================================
   RENDER RESULTS
============================================================ */
function renderAuditResults(items, kpis, insights) {

    document.querySelector("#audit-results").classList.remove("hidden");

    renderAuditKPIs(kpis);
    renderAuditTable(items);
    renderAuditInsights(insights);
}

/* ============================================================
   KPIs
============================================================ */
function renderAuditKPIs(k) {
    document.querySelector("#audit-total").textContent = k.total_items || 0;
    document.querySelector("#audit-matched").textContent = k.matched_items || 0;
    document.querySelector("#audit-mismatched").textContent = k.mismatched_items || 0;
    document.querySelector("#audit-accuracy").textContent = `${k.accuracy || 0}%`;
    document.querySelector("#audit-over").textContent = k.total_over || 0;
    document.querySelector("#audit-short").textContent = k.total_short || 0;
    document.querySelector("#audit-net").textContent = k.net_variance || 0;
}

/* ============================================================
   TABLE
============================================================ */
function renderAuditTable(items) {
    const tbody = document.querySelector("#audit-table-body");
    tbody.innerHTML = "";

    items.forEach(r => {
        const tr = document.createElement("tr");
        tr.innerHTML = `
            <td>${r.item_id}</td>
            <td>${r.system_qty}</td>
            <td>${r.theoretical_qty}</td>
            <td>${r.difference}</td>
            <td>${r.status}</td>
        `;
        tbody.appendChild(tr);
    });
}

/* ============================================================
   INSIGHTS
============================================================ */
function renderAuditInsights(ins) {
    const box = document.querySelector("#audit-insights");
    box.innerHTML = "";

    const top = ins.top_mismatched_items || [];
    const anomalies = ins.anomalies || [];

    let html = "";

    html += `<h3 class="uie-card-title">أعلى الأصناف اختلافًا</h3>`;
    if (top.length === 0) {
        html += `<div class="uie-empty">لا يوجد اختلافات كبيرة</div>`;
    } else {
        top.forEach(i => {
            html += `
                <div class="uie-insight-item">
                    <strong>الصنف:</strong> ${i.item_id}
                    <br>
                    <strong>الفرق:</strong> ${i.difference}
                </div>
            `;
        });
    }

    html += `<h3 class="uie-card-title" style="margin-top:20px;">الشذوذ المكتشفة</h3>`;
    if (anomalies.length === 0) {
        html += `<div class="uie-empty">لا يوجد شذوذ</div>`;
    } else {
        anomalies.forEach(a => {
            html += `
                <div class="uie-insight-item">
                    <strong>النوع:</strong> ${a.type}
                    <br>
                    <strong>الصنف:</strong> ${a.item_id}
                    <br>
                    <strong>الكمية/الفرق:</strong> ${a.quantity || a.difference}
                </div>
            `;
        });
    }

    box.innerHTML = html;
}