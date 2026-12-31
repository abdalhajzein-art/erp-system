/* ============================================================
   RECEIVING SECTION ENGINE — Purchase Receipts Intelligence
   ULTRA PRO VERSION — Final Build
============================================================ */

let RC_ITEMS = [];
let RC_SELECTED = null;

/* ============================================================
   ENTRY POINT
============================================================ */
function initReceivingSection() {
    console.log("🔥 initReceivingSection() started");

    loadWarehouses("#rc-warehouse").then(() => {
        loadRcItemsForWarehouse();
    });

    loadSuppliers();
    loadPurchaseOrders();

    // عند تغيير المستودع → إعادة تحميل الأصناف
    document.querySelector("#rc-warehouse")
        ?.addEventListener("change", loadRcItemsForWarehouse);

    // عند تغيير المورد → إعادة تحميل أوامر الشراء الخاصة به
    document.querySelector("#rc-supplier")
        ?.addEventListener("change", loadPurchaseOrders);

    setupRcSmartSearch();

    document.querySelector("#rc-run")
        ?.addEventListener("click", runReceivingAnalysis);
}

/* ============================================================
   LOAD WAREHOUSES
============================================================ */
async function loadWarehouses(selector) {
    const el = document.querySelector(selector);
    if (!el) return;

    try {
        const res = await fetch("/api/inventory/warehouses");
        const data = await res.json();

        el.innerHTML = "";

        (data.items || [])
            .filter(w => !w.is_archived)
            .forEach(w => {
                const opt = document.createElement("option");
                opt.value = w.id;
                opt.textContent = w.name;
                el.appendChild(opt);
            });

    } catch (e) {
        console.error("❌ فشل تحميل المستودعات", e);
    }
}

/* ============================================================
   LOAD SUPPLIERS  (CORRECT PATH)
============================================================ */
async function loadSuppliers() {
    const el = document.querySelector("#rc-supplier");
    if (!el) return;

    try {
        const res = await apiGet("/suppliers/api/list");
        if (!res.ok) return;

        el.innerHTML = `<option value="">الكل</option>`;

        res.items.forEach(s => {
            const opt = document.createElement("option");
            opt.value = s.id;
            opt.textContent = s.name;
            el.appendChild(opt);
        });

    } catch (e) {
        console.error("❌ فشل تحميل الموردين", e);
    }
}

/* ============================================================
   LOAD PURCHASE ORDERS  (CORRECT PATH)
============================================================ */
async function loadPurchaseOrders() {
    const el = document.querySelector("#rc-po");
    if (!el) return;

    // نقرأ المورد المختار
    const supplier = document.querySelector("#rc-supplier")?.value || "";

    // نبدأ ببناء الرابط
    let url = "/api/purchase-orders";

    // إذا في مورد → نضيف الفلتر
    if (supplier) url += `?supplier=${supplier}`;

    try {
        const res = await apiGet(url);
        if (!res.ok) return;

        // إعادة ضبط القائمة
        el.innerHTML = `<option value="">الكل</option>`;

        // قائمة أوامر الشراء الحقيقية
        const list = res.items?.purchase_orders || [];

        list.forEach(po => {
            const opt = document.createElement("option");
            opt.value = po.id;
            opt.textContent = po.po_number || `PO-${po.id}`;
            el.appendChild(opt);
        });

    } catch (e) {
        console.error("❌ فشل تحميل أوامر الشراء", e);
    }
}

/* ============================================================
   LOAD ITEMS
============================================================ */
async function loadRcItemsForWarehouse() {
    const wid = document.querySelector("#rc-warehouse")?.value;
    if (!wid) return;

    const raw = await apiGet(`/api/intelligence/warehouse-items-aging?warehouse_id=${wid}`);

    if (!raw.ok) return uieToast.error("فشل تحميل الأصناف");

    RC_ITEMS = raw.items || [];
}

/* ============================================================
   SMART SEARCH
============================================================ */
function setupRcSmartSearch() {

    const input = document.querySelector("#rc-item-search");
    const box = document.querySelector("#rc-item-results");

    if (!input || !box) return;

    input.addEventListener("input", () => {
        const q = input.value.trim().toLowerCase();

        if (!q) {
            box.classList.add("hidden");
            return;
        }

        const results = RC_ITEMS.filter(i => {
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
            div.onclick = () => selectRcItem(i);
            box.appendChild(div);
        });

        box.classList.remove("hidden");
    });
}

/* ============================================================
   SELECT ITEM
============================================================ */
function selectRcItem(item) {
    RC_SELECTED = item;

    document.querySelector("#rc-item-search").value =
        `${item.code} — ${item.name}`;

    document.querySelector("#rc-item-results").classList.add("hidden");
}

/* ============================================================
   RUN RECEIVING ANALYSIS
============================================================ */
async function runReceivingAnalysis() {

    const wid = document.querySelector("#rc-warehouse").value;
    if (!wid)
        return uieToast.error("اختر مستودعاً");

    const item = RC_SELECTED ? RC_SELECTED.item_id : "";
    const supplier = document.querySelector("#rc-supplier")?.value || "";
    const po = document.querySelector("#rc-po")?.value || "";
    const from = document.querySelector("#rc-date-from").value || "";
    const to = document.querySelector("#rc-date-to").value || "";

    let url = `/api/intelligence/receiving?warehouse_id=${wid}`;

    if (item) url += `&item_id=${item}`;
    if (supplier) url += `&supplier_id=${supplier}`;
    if (po) url += `&po_id=${po}`;
    if (from) url += `&date_from=${from}`;
    if (to) url += `&date_to=${to}`;

    const raw = await apiGet(url);
    if (!raw.ok) return uieToast.error(raw.error);

    renderReceivingResults(raw.items, raw.kpis);
}

/* ============================================================
   RENDER RESULTS
============================================================ */
function renderReceivingResults(items, kpis) {

    document.querySelector("#rc-results").classList.remove("hidden");

    renderReceivingKPIs(kpis);
    renderReceivingTable(items);
    renderRcInsights(items, kpis);
    renderRcWhatIf(kpis);
    renderRcUltraAnalytics(items, kpis);   // ULTRA PRO
}

/* ============================================================
   KPIs
============================================================ */
function renderReceivingKPIs(k) {
    document.querySelector("#rc-total-receipts").textContent = k.total_receipts || 0;
    document.querySelector("#rc-total-qty").textContent = k.total_qty || 0;
}

/* ============================================================
   TABLE
============================================================ */
function renderReceivingTable(items) {
    const tbody = document.querySelector("#rc-table-body");
    tbody.innerHTML = "";

    items.forEach(r => {
        const tr = document.createElement("tr");
        tr.innerHTML = `
            <td>${r.date}</td>
            <td>${r.item_name}</td>
            <td>${r.warehouse_name}</td>
            <td>${r.supplier_name}</td>
            <td>${r.po_id || "-"}</td>
            <td>${r.quantity}</td>
            <td>${r.note}</td>
        `;
        tbody.appendChild(tr);
    });
}

/* ============================================================
   INSIGHTS — التحليلات الذكية PRO
============================================================ */
function renderRcInsights(items, kpis) {
    const box = document.querySelector("#rc-insights");
    if (!box) return;

    box.innerHTML = "";

    const count = kpis.total_receipts;
    const qty = kpis.total_qty;

    if (count === 0) {
        box.innerHTML = `
            <div class="insight-card insight-neutral">
                لا توجد عمليات استلام ضمن الفترة المحددة.
            </div>
        `;
        return;
    }

    const quantities = items.map(r => r.quantity);
    const maxQty = Math.max(...quantities);
    const minQty = Math.min(...quantities);
    const avgQty = Math.round(qty / count);

    const suppliers = {};
    items.forEach(r => {
        suppliers[r.supplier_name] = (suppliers[r.supplier_name] || 0) + r.quantity;
    });

    const topSupplier = Object.entries(suppliers).sort((a,b) => b[1] - a[1])[0];

    box.innerHTML += `
        <div class="insight-card insight-positive">
            تم استلام <b>${qty}</b> وحدة عبر <b>${count}</b> عمليات استلام.
        </div>
    `;

    box.innerHTML += `
        <div class="insight-card insight-neutral">
            أعلى كمية استلام: <b>${maxQty}</b> — أقل كمية: <b>${minQty}</b> — المتوسط: <b>${avgQty}</b>.
        </div>
    `;

    if (topSupplier) {
        box.innerHTML += `
            <div class="insight-card insight-positive">
                المورد الأكثر توريداً: <b>${topSupplier[0]}</b> بإجمالي <b>${topSupplier[1]}</b> وحدة.
            </div>
        `;
    }

    if (qty > 100) {
        box.innerHTML += `
            <div class="insight-card insight-warning">
                الكميات المستلمة مرتفعة وقد تؤثر على التخزين أو التدفق النقدي.
            </div>
        `;
    }
}

/* ============================================================
   WHAT-IF SIMULATION — النسخة PRO
============================================================ */
function renderRcWhatIf(kpis) {
    const box = document.querySelector("#rc-whatif");
    if (!box) return;

    box.innerHTML = "";

    const qty = kpis.total_qty;

    const scenarios = [
        { label: "زيادة الاستلام 10%", factor: 1.10 },
        { label: "زيادة الاستلام 20%", factor: 1.20 },
        { label: "انخفاض الاستلام 10%", factor: 0.90 },
        { label: "انخفاض الاستلام 20%", factor: 0.80 }
    ];

    scenarios.forEach(s => {
        const newQty = Math.round(qty * s.factor);

        box.innerHTML += `
            <div class="insight-card insight-neutral">
                <b>${s.label}</b> → كمية مستلمة ≈ <b>${newQty}</b>
            </div>
        `;
    });

    box.innerHTML += `
        <div class="insight-card insight-warning">
            زيادة الاستلام قد ترفع الضغط على المخزون إذا لم يكن هناك دوران كافٍ.
        </div>
    `;

    box.innerHTML += `
        <div class="insight-card insight-warning">
            انخفاض الاستلام قد يؤثر على توفر الأصناف في الفترات القادمة.
        </div>
    `;
}

/* ============================================================
   ULTRA PRO — Advanced Analytics Layer
============================================================ */
function renderRcUltraAnalytics(items, kpis) {
    const box = document.querySelector("#rc-ultra");
    if (!box) return;

    box.innerHTML = "";

    if (!items || items.length === 0) {
        box.innerHTML = `
            <div class="insight-card insight-neutral">
                لا توجد بيانات كافية لعرض تحليلات متقدمة.
            </div>
        `;
        return;
    }

    // ============================
    // 1) توزيع الاستلام حسب الأيام
    // ============================
    const byDay = {};
    items.forEach(r => {
        const day = (r.date || "").split(" ")[0];
        if (!day) return;
        byDay[day] = (byDay[day] || 0) + r.quantity;
    });

    const daysSorted = Object.entries(byDay).sort((a, b) => a[0].localeCompare(b[0]));

    // ============================
    // 2) Trend Line
    // ============================
    let trendText = "";
    if (daysSorted.length >= 2) {
        const first = daysSorted[0];
        const last = daysSorted[daysSorted.length - 1];

        if (last[1] > first[1]) {
            trendText = `هناك اتجاه تصاعدي في كميات الاستلام بين ${first[0]} و ${last[0]}.`;
        } else if (last[1] < first[1]) {
            trendText = `هناك انخفاض في كميات الاستلام بين ${first[0]} و ${last[0]}.`;
        } else {
            trendText = `كميات الاستلام مستقرة تقريباً بين ${first[0]} و ${last[0]}.`;
        }
    }

    // ============================
    // 3) Top Suppliers
    // ============================
    const suppliersMap = {};
    items.forEach(r => {
        const name = r.supplier_name || "-";
        suppliersMap[name] = (suppliersMap[name] || 0) + r.quantity;
    });

    const topSuppliers = Object.entries(suppliersMap)
        .sort((a, b) => b[1] - a[1])
        .slice(0, 3);

    // ============================
    // 4) Lead Time (if available)
    // ============================
    let leadTimes = [];
    items.forEach(r => {
        if (!r.po_date || !r.date) return;
        const poDate = new Date(r.po_date);
        const rcDate = new Date(r.date);
        const diffMs = rcDate - poDate;
        if (diffMs > 0) {
            const days = diffMs / (1000 * 60 * 60 * 24);
            leadTimes.push(days);
        }
    });

    let leadTimeText = "";
    if (leadTimes.length > 0) {
        const avgLead = Math.round(
            leadTimes.reduce((a, b) => a + b, 0) / leadTimes.length
        );
        leadTimeText = `متوسط زمن التوريد التقديري حوالي ${avgLead} يوم.`;
    }

    // ============================
    // BUILD CARDS
    // ============================

    // توزيع حسب الأيام
    if (daysSorted.length > 0) {
        const list = daysSorted.map(d => `<li>${d[0]} → ${d[1]} وحدة</li>`).join("");
        box.innerHTML += `
            <div class="insight-card insight-neutral">
                <div class="insight-title">توزيع الاستلام حسب الأيام</div>
                <ul class="insight-list">
                    ${list}
                </ul>
            </div>
        `;
    }

    // Trend Line
    if (trendText) {
        box.innerHTML += `
            <div class="insight-card insight-positive">
                ${trendText}
            </div>
        `;
    }

    // Top Suppliers
    if (topSuppliers.length > 0) {
        const list = topSuppliers
            .map(s => `<li>${s[0]} → ${s[1]} وحدة</li>`)
            .join("");

        box.innerHTML += `
            <div class="insight-card insight-positive">
                <div class="insight-title">أفضل الموردين حسب الكمية المستلمة</div>
                <ul class="insight-list">
                    ${list}
                </ul>
            </div>
        `;
    }

    // Lead Time
    if (leadTimeText) {
        box.innerHTML += `
            <div class="insight-card insight-neutral">
                ${leadTimeText}
            </div>
        `;
    }

    // Hint for charts
    box.innerHTML += `
        <div class="insight-card insight-neutral">
            يمكن ربط هذه البيانات مع Chart.js أو ECharts لعرض مخططات زمنية وتوزيعات مرئية.
        </div>
    `;
}