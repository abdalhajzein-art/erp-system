/* ============================================================
   SHIPMENTS SECTION — Intelligence (READ-ONLY VERSION)
============================================================ */

let SHP_ITEMS = [];
let SHP_SELECTED = null;

/* ============================================================
   LOAD WAREHOUSES (FIXED)
============================================================ */
async function loadWarehousesForShipments() {
    const select = document.querySelector("#shp-warehouse");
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
        console.error("❌ فشل تحميل المستودعات للـ Shipments", e);
    }
}

/* ============================================================
   ENTRY POINT
============================================================ */
function initShipmentsSection() {
    console.log("🔥 initShipmentsSection() started");

    loadWarehousesForShipments().then(() => {
        loadShipmentItemsForWarehouse();
    });

    document.querySelector("#shp-warehouse")
        ?.addEventListener("change", loadShipmentItemsForWarehouse);

    setupShipmentSmartSearch();

    document.querySelector("#shp-run")
        ?.addEventListener("click", runShipmentsAnalysis);
}

/* ============================================================
   LOAD ITEMS
============================================================ */
async function loadShipmentItemsForWarehouse() {
    const wid = document.querySelector("#shp-warehouse")?.value;
    if (!wid) return;

    const raw = await apiGet(`/api/intelligence/warehouse-items-aging?warehouse_id=${wid}`);

    if (!raw || !raw.ok) {
        uieToast.error("فشل تحميل الأصناف");
        SHP_ITEMS = [];
        return;
    }

    SHP_ITEMS = raw.items || [];
}

/* ============================================================
   SMART SEARCH
============================================================ */
function setupShipmentSmartSearch() {

    const input = document.querySelector("#shp-item-search");
    const box = document.querySelector("#shp-item-results");

    if (!input || !box) return;

    input.addEventListener("input", () => {
        const q = input.value.trim().toLowerCase();

        if (!q) {
            box.classList.add("hidden");
            return;
        }

        const results = SHP_ITEMS.filter(i => {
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
            div.onclick = () => selectShipmentItem(i);
            box.appendChild(div);
        });

        box.classList.remove("hidden");
    });
}

/* ============================================================
   SELECT ITEM
============================================================ */
function selectShipmentItem(item) {
    SHP_SELECTED = item;

    document.querySelector("#shp-item-search").value =
        `${item.code} — ${item.name}`;

    document.querySelector("#shp-item-results").classList.add("hidden");
}

/* ============================================================
   RUN SHIPMENTS ANALYSIS
============================================================ */
async function runShipmentsAnalysis() {

    const wid = document.querySelector("#shp-warehouse").value;
    if (!wid) return uieToast.error("اختر مستودعاً");

    const params = new URLSearchParams();

    const itemId = SHP_SELECTED?.item_id || SHP_SELECTED?.id;
    if (itemId) params.append("item_id", itemId);

    params.append("warehouse_id", wid);

    const orderId = document.querySelector("#shp-order-id").value;
    const dateFrom = document.querySelector("#shp-date-from").value;
    const dateTo = document.querySelector("#shp-date-to").value;

    if (orderId) params.append("order_id", orderId);
    if (dateFrom) params.append("date_from", dateFrom);
    if (dateTo) params.append("date_to", dateTo);

    const res = await apiGet(`/api/intelligence/shipments?${params.toString()}`);

    if (!res.ok) {
        uieToast.error(res.error || "حدث خطأ");
        return;
    }

    renderShipmentsResults(res);
    renderShpInsights(res);
    renderShpWhatIf(res);
}

/* ============================================================
   RENDER RESULTS
============================================================ */
function renderShipmentsResults(data) {

    const results = document.getElementById("shp-results");
    const tableBody = document.getElementById("shp-table-body");

    document.getElementById("shp-total-count").textContent = data.kpis.total_shipments;
    document.getElementById("shp-total-qty").textContent = data.kpis.total_qty;

    tableBody.innerHTML = "";
    data.items.forEach(shp => {
        const tr = document.createElement("tr");
        tr.dataset.id = shp.shipment_id;

        tr.innerHTML = `
            <td>${shp.shipment_id}</td>
            <td>${shp.order_id || "-"}</td>
            <td>${shp.item_name}</td>
            <td>${shp.warehouse_name}</td>
            <td>${shp.quantity}</td>
            <td>${shp.date}</td>
            <td>${shp.note}</td>
        `;

        tableBody.appendChild(tr);
    });

    results.classList.remove("hidden");
}

/* ============================================================
   INSIGHTS — التحليلات الذكية PRO
============================================================ */
function renderShpInsights(data) {
    const box = document.querySelector("#shp-insights");
    if (!box) return;

    box.innerHTML = "";

    const rows = data.items || [];
    const count = data.kpis.total_shipments;
    const qty = data.kpis.total_qty;

    if (count === 0) {
        box.innerHTML = `
            <div class="insight-card insight-neutral">
                لا توجد شحنات ضمن الفترة المحددة.
            </div>
        `;
        return;
    }

    const quantities = rows.map(r => r.quantity);
    const maxQty = Math.max(...quantities);
    const minQty = Math.min(...quantities);
    const avgQty = Math.round(qty / count);

    const days = {};
    rows.forEach(r => {
        const d = r.date.split(" ")[0];
        days[d] = (days[d] || 0) + r.quantity;
    });

    const mostActiveDay = Object.entries(days).sort((a,b) => b[1] - a[1])[0];

    const customers = {};
    rows.forEach(r => {
        customers[r.customer_name] = (customers[r.customer_name] || 0) + r.quantity;
    });

    const topCustomer = Object.entries(customers).sort((a,b) => b[1] - a[1])[0];

    const orders = {};
    rows.forEach(r => {
        orders[r.order_id] = (orders[r.order_id] || 0) + r.quantity;
    });

    const topOrder = Object.entries(orders).sort((a,b) => b[1] - a[1])[0];

    const volatility = maxQty - minQty;

    const anomalies = rows.filter(r => r.quantity > avgQty * 1.8);

    box.innerHTML += `
        <div class="insight-card insight-positive">
            تم شحن <b>${qty}</b> وحدة عبر <b>${count}</b> شحنات.
        </div>
    `;

    box.innerHTML += `
        <div class="insight-card insight-neutral">
            أعلى كمية شحنة: <b>${maxQty}</b> — أقل كمية: <b>${minQty}</b> — المتوسط: <b>${avgQty}</b>.
        </div>
    `;

    if (mostActiveDay) {
        box.innerHTML += `
            <div class="insight-card insight-positive">
                أكثر يوم نشاطاً: <b>${mostActiveDay[0]}</b> بإجمالي <b>${mostActiveDay[1]}</b> وحدة.
            </div>
        `;
    }

    if (topCustomer) {
        box.innerHTML += `
            <div class="insight-card insight-neutral">
                العميل الأكثر شحناً: <b>${topCustomer[0]}</b> بإجمالي <b>${topCustomer[1]}</b> وحدة.
            </div>
        `;
    }

    if (topOrder) {
        box.innerHTML += `
            <div class="insight-card insight-neutral">
                الطلب الأكثر تأثيراً: <b>${topOrder[0]}</b> بإجمالي <b>${topOrder[1]}</b> وحدة.
            </div>
        `;
    }

    if (volatility > avgQty * 0.8) {
        box.innerHTML += `
            <div class="insight-card insight-negative">
                يوجد تذبذب كبير في كميات الشحنات (volatility = ${volatility}).  
                قد يشير ذلك إلى طلب غير مستقر.
            </div>
        `;
    }

    if (anomalies.length > 0) {
        box.innerHTML += `
            <div class="insight-card insight-warning">
                تم رصد <b>${anomalies.length}</b> شحنات غير اعتيادية (أعلى من المتوسط بشكل كبير).
            </div>
        `;
    }

    if (qty > 80) {
        box.innerHTML += `
            <div class="insight-card insight-negative">
                الكميات المشحونة مرتفعة وقد تؤثر على ROP و Safety Stock.
            </div>
        `;
    }
}

/* ============================================================
   WHAT-IF SIMULATION — النسخة PRO
============================================================ */
function renderShpWhatIf(data) {
    const box = document.querySelector("#shp-whatif");
    if (!box) return;

    box.innerHTML = "";

    const qty = data.kpis.total_qty;

    const scenarios = [
        { label: "زيادة الشحنات 10%", factor: 1.10 },
        { label: "زيادة الشحنات 20%", factor: 1.20 },
        { label: "انخفاض الشحنات 10%", factor: 0.90 },
        { label: "انخفاض الشحنات 20%", factor: 0.80 }
    ];

    scenarios.forEach(s => {
        const newQty = Math.round(qty * s.factor);

        box.innerHTML += `
            <div class="insight-card insight-neutral">
                <b>${s.label}</b> → كمية مشحونة ≈ <b>${newQty}</b>
            </div>
        `;
    });

    box.innerHTML += `
        <div class="insight-card insight-warning">
            زيادة الشحنات قد ترفع ROP إذا كان الاستهلاك أعلى من المتوقع.
        </div>
    `;

    box.innerHTML += `
        <div class="insight-card insight-warning">
            انخفاض الشحنات قد يقلل الحاجة إلى Safety Stock مؤقتاً.
        </div>
    `;
}

/* ============================================================
   ROW CLICK → OPEN DETAILS MODAL
============================================================ */
document.getElementById("shp-table-body")
    ?.addEventListener("click", (e) => {
        const tr = e.target.closest("tr");
        if (!tr) return;
        openShipmentModal(tr.dataset.id);
    });

/* ============================================================
   SHIPMENT DETAILS MODAL
============================================================ */
async function openShipmentModal(id) {

    const res = await apiGet(`/api/intelligence/shipments/${id}`);

    if (!res.ok) {
        uieToast.error("خطأ في جلب تفاصيل الشحنة");
        return;
    }

    const s = res.item;

    const modal = document.createElement("div");
    modal.className = "shipment-modal";

    modal.innerHTML = `
        <div class="shipment-modal-content">

            <h3>تفاصيل الشحنة</h3>

            <div class="row"><span class="label">رقم الشحنة:</span> <span class="value">${s.shipment_id}</span></div>
            <div class="row"><span class="label">رقم الطلب:</span> <span class="value">${s.order_id || "-"}</span></div>
            <div class="row"><span class="label">العميل:</span> <span class="value">${s.customer_name}</span></div>
            <div class="row"><span class="label">الصنف:</span> <span class="value">${s.item_name}</span></div>
            <div class="row"><span class="label">المستودع:</span> <span class="value">${s.warehouse_name}</span></div>
            <div class="row"><span class="label">الكمية:</span> <span class="value">${s.quantity}</span></div>
            <div class="row"><span class="label">التاريخ:</span> <span class="value">${s.date}</span></div>
            <div class="row"><span class="label">ملاحظات:</span> <span class="value">${s.note}</span></div>

            <button class="uie-btn shipment-modal-close">إغلاق</button>
        </div>
    `;

    modal.querySelector(".shipment-modal-close").onclick = () => modal.remove();

    document.body.appendChild(modal);
}