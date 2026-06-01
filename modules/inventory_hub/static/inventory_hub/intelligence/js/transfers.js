console.log("🔥 transfers.js LOADED");
/* ============================================================
   TRANSFERS — Warehouse-to-Warehouse Intelligence
============================================================ */

let TR_ITEMS = [];
let TR_SELECTED = null;

/* ============================================================
   ENTRY POINT
============================================================ */
async function initTransfersSection() {
    console.log("🔥 initTransfersSection() started");

    await loadWarehouses("#tr-from-warehouse");
    await loadWarehouses("#tr-to-warehouse");

    await loadTrItemsForWarehouse();

    const fromWhSelect = document.querySelector("#tr-from-warehouse");
    if (fromWhSelect) {
        fromWhSelect.addEventListener("change", loadTrItemsForWarehouse);
    }

    const toWhSelect = document.querySelector("#tr-to-warehouse");
    if (toWhSelect) {
        toWhSelect.addEventListener("change", loadTrItemsForWarehouse);
    }

    setupTrSmartSearch();

    const runBtn = document.querySelector("#tr-run");
    if (runBtn) {
        runBtn.addEventListener("click", runTransfersAnalysis);
    }
}

/* ============================================================
   LOAD WAREHOUSES (Dropdown)
   تستخدم API الرسمي: /api/inventory/warehouses
============================================================ */
async function loadWarehouses(selector) {
    const el = document.querySelector(selector);
    if (!el) return;

    try {
        const res = await apiGet("/api/warehouses/dropdown");
        if (!res.ok) {
            console.error("❌ فشل تحميل المستودعات من /api/inventory/warehouses");
            return;
        }

        el.innerHTML = "";

        res.items.forEach(w => {
            const opt = document.createElement("option");
            opt.value = w.id;
            opt.textContent = w.name;
            el.appendChild(opt);
        });

        console.log(`✅ تم تحميل ${res.items.length} مستودع إلى`, selector);

    } catch (e) {
        console.error("❌ فشل تحميل المستودعات", e);
    }
}

/* ============================================================
   LOAD ITEMS FOR FROM-WAREHOUSE
============================================================ */
async function loadTrItemsForWarehouse() {
    console.log("🔥 loadTrItemsForWarehouse CALLED");

    const fromWhEl = document.querySelector("#tr-from-warehouse");
    const toWhEl   = document.querySelector("#tr-to-warehouse");

    const fromWh = fromWhEl ? fromWhEl.value : null;
    const toWh   = toWhEl ? toWhEl.value : null;

    console.log("fromWh =", fromWh, "toWh =", toWh);

    TR_SELECTED = null;
    const input = document.querySelector("#tr-item-search");
    if (input) input.value = "";

    if (!fromWh) {
        console.log("ℹ️ لا يوجد مستودع محدد، تفريغ TR_ITEMS");
        TR_ITEMS = [];
        return;
    }

    const url = `/api/intelligence/transfer-items?from_wh=${fromWh}&to_wh=${toWh}`;
    console.log("📡 طلب أصناف التحويل عبر:", url);

    const raw = await apiGet(url);

    if (!raw.ok) {
        uieToast.error("فشل تحميل أصناف التحويل");
        console.error("❌ فشل تحميل أصناف التحويل:", raw);
        TR_ITEMS = [];
        return;
    }

    TR_ITEMS = raw.items || [];
    console.log("✅ TR_ITEMS loaded:", TR_ITEMS);
}

/* ============================================================
   SMART SEARCH
============================================================ */
function setupTrSmartSearch() {
    const input = document.querySelector("#tr-item-search");
    const box = document.querySelector("#tr-item-results");

    if (!input || !box) {
        console.warn("⚠️ حقل البحث أو صندوق النتائج غير موجودين في DOM");
        return;
    }

    input.addEventListener("input", () => {
        const q = input.value.trim().toLowerCase();
        console.log("🔍 smart search query =", q, "TR_ITEMS length =", TR_ITEMS.length);

        if (!q) {
            box.classList.add("hidden");
            return;
        }

        const results = TR_ITEMS.filter(i => {
            const name = (i.name || "").toLowerCase();
            const code = (i.code || "").toLowerCase();
            return name.includes(q) || code.includes(q);
        });

        box.innerHTML = "";

        if (results.length === 0) {
            box.innerHTML = `<div class="smart-item">لا يوجد نتائج</div>`;
        } else {
            results.forEach(i => {
                const div = document.createElement("div");
                div.className = "smart-item";
                div.textContent = `${i.code} — ${i.name}`;
                div.onclick = () => selectTrItem(i);
                box.appendChild(div);
            });
        }

        box.classList.remove("hidden");
    });
}

/* ============================================================
   SELECT ITEM
============================================================ */
function selectTrItem(item) {
    TR_SELECTED = item;

    const input = document.querySelector("#tr-item-search");
    const box = document.querySelector("#tr-item-results");

    if (input) {
        input.value = `${item.code} — ${item.name}`;
    }
    if (box) {
        box.classList.add("hidden");
    }
}

/* ============================================================
   RUN ANALYSIS
============================================================ */
async function runTransfersAnalysis() {

    const fromWh = document.querySelector("#tr-from-warehouse")?.value || "";
    const toWh = document.querySelector("#tr-to-warehouse")?.value || "";
    const item = TR_SELECTED ? (TR_SELECTED.item_id || TR_SELECTED.id) : "";
    const refId = document.querySelector("#tr-ref-id")?.value || "";
    const from = document.querySelector("#tr-date-from")?.value || "";
    const to = document.querySelector("#tr-date-to")?.value || "";

    let url = `/api/intelligence/transfers?`;

    if (item) url += `item_id=${item}&`;
    if (fromWh) url += `from_wh=${fromWh}&`;
    if (toWh) url += `to_wh=${toWh}&`;
    if (refId) url += `reference_id=${refId}&`;
    if (from) url += `date_from=${from}&`;
    if (to) url += `date_to=${to}&`;

    // 🔥 إصلاح الـ & الزايدة
    url = url.replace(/&$/, "");

    console.log("📡 تشغيل تحليل التحويلات عبر:", url);

    const raw = await apiGet(url);
    if (!raw.ok) {
        uieToast.error(raw.error || "فشل تشغيل تحليل التحويلات");
        console.error("❌ فشل تشغيل تحليل التحويلات:", raw);
        return;
    }

    renderTransfersResults(raw.items, raw.kpis, raw.what_if);
}

/* ============================================================
   RENDER RESULTS
============================================================ */
function renderTransfersResults(items, kpis, whatIf) {
    const resultsBox = document.querySelector("#tr-results");
    if (resultsBox) {
        resultsBox.classList.remove("hidden");
    }

    renderTransfersKPIs(kpis || {});
    renderTransfersInsights(items || [], kpis || {});
    renderTransfersWhatIf(whatIf || {});
    renderTransfersTable(items || []);
}

/* ============================================================
   KPIs
============================================================ */
function renderTransfersKPIs(k) {
    document.querySelector("#tr-total").textContent = k.total_transfers || 0;
    document.querySelector("#tr-sent").textContent = k.total_sent || 0;
    document.querySelector("#tr-received").textContent = k.total_received || 0;
    document.querySelector("#tr-net").textContent = k.net_flow || 0;
}

/* ============================================================
   INSIGHTS
============================================================ */
function renderTransfersInsights(items, k) {
    const box = document.querySelector("#tr-insights");
    if (!box) return;

    box.innerHTML = "";

    const total = k.total_transfers || 0;
    const sent = k.total_sent || 0;
    const received = k.total_received || 0;
    const net = k.net_flow || 0;

    const lines = [];

    lines.push(`تم تسجيل ${total} حركة تحويل بين المستودعات.`);

    if (sent > 0 || received > 0) {
        lines.push(`إجمالي الكمية المرسلة: ${sent}، وإجمالي الكمية المستلمة: ${received}.`);
    }

    if (net > 0) {
        lines.push(`صافي التدفق موجب (${net}) لصالح المستودعات المستلمة.`);
    } else if (net < 0) {
        lines.push(`صافي التدفق سالب (${net}) لصالح المستودعات المرسِلة.`);
    } else {
        lines.push(`صافي التدفق متعادل بين الإرسال والاستلام.`);
    }

    const byWarehouse = {};
    items.forEach(r => {
        const key = r.warehouse_name || "-";
        byWarehouse[key] = (byWarehouse[key] || 0) + r.quantity;
    });

    const topWh = Object.entries(byWarehouse)
        .sort((a, b) => b[1] - a[1])[0];

    if (topWh) {
        lines.push(`أكثر مستودع حركة في الفترة هو: ${topWh[0]} بكمية إجمالية ${topWh[1]}.`);
    }

    lines.forEach(t => {
        const div = document.createElement("div");
        div.className = "insight-line";
        div.textContent = t;
        box.appendChild(div);
    });
}

/* ============================================================
   WHAT-IF — النسخة الاحترافية
============================================================ */
function renderTransfersWhatIf(whatIf) {
    const box = document.querySelector("#tr-whatif");
    if (!box) return;

    box.innerHTML = "";

    // 🔥 عرض منسّق — بلوكات واضحة
    const scenarios = [
        {
            title: "زيادة 20%",
            data: whatIf.increase_20
        },
        {
            title: "انخفاض 10%",
            data: whatIf.decrease_10
        }
    ];

    scenarios.forEach(s => {
        if (!s.data) return;

        const block = document.createElement("div");
        block.className = "whatif-block";
        block.style.marginBottom = "14px";

        block.innerHTML = `
            <h4 style="margin: 0 0 6px 0;">${s.title}</h4>
            <ul style="margin: 0; padding-left: 18px;">
                <li>المرسل: ${s.data.sent}</li>
                <li>المستلم: ${s.data.received}</li>
                <li>صافي التدفق: ${s.data.net_flow}</li>
            </ul>
        `;

        box.appendChild(block);
    });
}

/* ============================================================
   TABLE
============================================================ */
function renderTransfersTable(items) {
    const tbody = document.querySelector("#tr-table-body");
    if (!tbody) return;

    tbody.innerHTML = "";

    items.forEach(r => {
        const tr = document.createElement("tr");
        tr.innerHTML = `
            <td>${r.date}</td>
            <td>${r.item_name}</td>
            <td>${r.warehouse_name}</td>
            <td>${r.movement_type}</td>
            <td>${r.quantity}</td>
            <td>${r.reference_id}</td>
            <td>${r.note}</td>
        `;
        tbody.appendChild(tr);
    });
}