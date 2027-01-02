/* ============================================================
   REVERSALS — Stock Reversal Intelligence
============================================================ */

let REV_ITEMS = [];
let REV_SELECTED = null;
let REV_PENDING = null;

/* ============================================================
   ENTRY POINT
============================================================ */
function initReversalsSection() {
    console.log("🔥 initReversalsSection() started");

    // تحميل المستودعات
    WarehouseService.fillSelect("#rev-warehouse", "active").then(() => {
        loadReversalItemsForWarehouse();
    });

    // عند تغيير المستودع → إعادة تحميل الأصناف
    document.querySelector("#rev-warehouse")
        ?.addEventListener("change", () => {
            resetReversalState();
            loadReversalItemsForWarehouse();
        });

    // Smart Search
    setupReversalSmartSearch();

    // زر التشغيل
    document.querySelector("#rev-run")
        ?.addEventListener("click", () => {
            resetReversalResults();
            runReversalAnalysis();
        });

    // إغلاق panel (يبقى موجود لو احتجته لاحقًا)
    document.querySelector("#rev-apply-cancel")
        ?.addEventListener("click", () => {
            document.querySelector("#rev-apply-panel").classList.add("hidden");
            REV_PENDING = null;
        });

    // فتح المودال (غير مستخدم حاليًا، بس نتركه)
    document.querySelector("#rev-apply-confirm")
        ?.addEventListener("click", openReversalInModal);
}

/* ============================================================
   RESET STATE
============================================================ */
function resetReversalState() {
    REV_SELECTED = null;

    document.querySelector("#rev-item-search").value = "";
    document.querySelector("#rev-item-results").classList.add("hidden");

    document.querySelector("#rev-results").classList.add("hidden");

    document.querySelector("#rev-total").textContent = "0";
    document.querySelector("#rev-reversible").textContent = "0";
    document.querySelector("#rev-reversed").textContent = "0";
    document.querySelector("#rev-net").textContent = "0";

    document.querySelector("#rev-table-body").innerHTML = "";
    document.querySelector("#rev-insights").innerHTML = "";
}

/* ============================================================
   RESET RESULTS ONLY
============================================================ */
function resetReversalResults() {
    document.querySelector("#rev-results").classList.add("hidden");

    document.querySelector("#rev-total").textContent = "0";
    document.querySelector("#rev-reversible").textContent = "0";
    document.querySelector("#rev-reversed").textContent = "0";
    document.querySelector("#rev-net").textContent = "0";

    document.querySelector("#rev-table-body").innerHTML = "";
    document.querySelector("#rev-insights").innerHTML = "";
}

/* ============================================================
   LOAD ITEMS FOR SELECTED WAREHOUSE
============================================================ */
async function loadReversalItemsForWarehouse() {
    const wid = document.querySelector("#rev-warehouse")?.value;
    if (!wid) return;

    const raw = await apiGet(`/api/intelligence/warehouse-items?warehouse_id=${wid}`);

    if (!raw.ok) return uieToast.error("فشل تحميل الأصناف");

    REV_ITEMS = raw.items || [];
}

/* ============================================================
   SMART SEARCH
============================================================ */
function setupReversalSmartSearch() {

    const input = document.querySelector("#rev-item-search");
    const box = document.querySelector("#rev-item-results");

    if (!input || !box) return;

    input.addEventListener("input", () => {
        const q = input.value.trim().toLowerCase();

        if (!q) {
            box.classList.add("hidden");
            return;
        }

        const results = REV_ITEMS.filter(i => {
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
            div.onclick = () => selectReversalItem(i);
            box.appendChild(div);
        });

        box.classList.remove("hidden");
    });
}

/* ============================================================
   SELECT ITEM
============================================================ */
function selectReversalItem(item) {
    REV_SELECTED = item;

    document.querySelector("#rev-item-search").value =
        `${item.code} — ${item.name}`;

    document.querySelector("#rev-item-results").classList.add("hidden");
}

/* ============================================================
   RUN ANALYSIS
============================================================ */
async function runReversalAnalysis() {

    const wid = document.querySelector("#rev-warehouse").value;
    if (!wid)
        return uieToast.error("اختر مستودعاً");

    const item = REV_SELECTED?.id ?? null;
    const mid = document.querySelector("#rev-movement-id").value.trim();
    const from = document.querySelector("#rev-date-from").value || "";
    const to = document.querySelector("#rev-date-to").value || "";

    let url = `/api/intelligence/reversals?warehouse_id=${wid}`;

    if (item !== null) url += `&item_id=${item}`;
    if (mid) url += `&movement_id=${mid}`;
    if (from) url += `&date_from=${from}`;
    if (to) url += `&date_to=${to}`;

    const raw = await apiGet(url);
    if (!raw.ok) return uieToast.error(raw.error);

    renderReversalResults(raw.items, raw.kpis, raw.insights);
}

/* ============================================================
   RENDER RESULTS
============================================================ */
function renderReversalResults(items, kpis, insights) {

    document.querySelector("#rev-results").classList.remove("hidden");

    renderReversalKPIs(kpis);
    renderReversalTable(items);
    renderReversalInsights(insights);
}

/* ============================================================
   KPIs
============================================================ */
function renderReversalKPIs(k) {
    document.querySelector("#rev-total").textContent = k.total_movements || 0;
    document.querySelector("#rev-reversible").textContent = k.reversible_count || 0;
    document.querySelector("#rev-reversed").textContent = k.reversed_count || 0;
    document.querySelector("#rev-net").textContent = k.net_reversal || 0;
}


/* ============================================================
   ORIGINAL MOVEMENT VISUAL CELL
============================================================ */
function buildOriginalCell(r) {
    if (!r.original_movement_type) {
        return `<span class="text-muted">—</span>`;
    }

    const originalQty = r.original_quantity;
    const originalType = r.original_movement_type;
    const originalDate = r.original_date || "—";
    const match = Math.abs(originalQty) === Math.abs(r.quantity);

    const tooltip = `
النوع الأصلي: ${originalType}
الكمية الأصلية: ${originalQty}
التاريخ: ${originalDate}
مطابق للعكس: ${match ? "✔" : "✖"}
    `.trim();

    return `
        <span class="rev-original-ref" title="${tooltip}">
            ${r.reference_id}
            <span class="rev-info-icon">ℹ️</span>
        </span>
    `;
}


/* ============================================================
   TABLE
============================================================ */
function renderReversalTable(items) {
    const tbody = document.querySelector("#rev-table-body");
    tbody.innerHTML = "";

    items.forEach(r => {
        const tr = document.createElement("tr");

        tr.innerHTML = `
            <td>${r.date}</td>
            <td>${r.item_name || r.item_id}</td>
            <td>${r.warehouse_name || r.warehouse_id}</td>
            <td>${r.movement_type}</td>
            <td>${r.quantity}</td>

            <!-- ⭐ الخلية الجديدة للأصل -->
            <td class="rev-original-cell">
                ${buildOriginalCell(r)}
            </td>

            <td>${r.status || ""}</td>
            <td class="rev-action" style="text-align:center;">
                <span class="mv-locked" title="هذه حركة عكس، لا يمكن عكسها"><span class="uie-icon uie-icon-sm" data-icon="lock"></span></span>
            </td>
        `;

        tbody.appendChild(tr);
    });
}

/* ============================================================
   OPEN PANEL (يبقى احتياطيًا لو احتجته لاحقًا)
============================================================ */
function openReversalPanel(payload) {
    REV_PENDING = payload;

    document.querySelector("#rev-apply-id").textContent = payload.movement_id;
    document.querySelector("#rev-apply-type").textContent = payload.movement_type;
    document.querySelector("#rev-apply-qty").textContent = payload.quantity;

    document.querySelector("#rev-apply-panel").classList.remove("hidden");
}

/* ============================================================
   OPEN OPERATION MODAL (غير مستخدم حاليًا)
============================================================ */
function openReversalInModal() {
    if (!REV_PENDING) return;

    openInventoryOperationModal("reversal", {
        movement_id: REV_PENDING.movement_id,
        movement_type: REV_PENDING.movement_type,
        quantity: REV_PENDING.quantity,
        item_id: REV_PENDING.item_id,
        warehouse_id: REV_PENDING.warehouse_id
    });

    document.querySelector("#rev-apply-panel").classList.add("hidden");
    REV_PENDING = null;
}

/* ============================================================
   INSIGHTS
============================================================ */
function renderReversalInsights(ins) {
    const box = document.querySelector("#rev-insights");
    box.innerHTML = "";

    const anomalies = ins.anomalies || [];
    const top = ins.top_reversed || [];

    let html = "";

    html += `<h3 class="uie-card-title">أعلى الحركات عكسًا</h3>`;
    if (top.length === 0) {
        html += `<div class="uie-empty">لا يوجد حركات بارزة</div>`;
    } else {
        top.forEach(i => {
            html += `
                <div class="uie-insight-item">
                    <strong>الحركة:</strong> ${i.movement_id}
                    <br>
                    <strong>الكمية:</strong> ${i.quantity}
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
                    <strong>الحركة:</strong> ${a.movement_id}
                    <br>
                    <strong>الكمية:</strong> ${a.quantity}
                </div>
            `;
        });
    }

    box.innerHTML = html;
}