/* ============================================================
   LOAD WAREHOUSES FOR ABC
============================================================ */

async function loadWarehousesForABC() {
    const select = document.querySelector("#abc-warehouse");
    if (!select) return;

    try {
        // فقط المستودعات النشطة
        const items = (await WarehouseService.getAll())
            .filter(w => !w.is_archived);

        select.innerHTML = "";

        items.forEach(w => {
            const opt = document.createElement("option");
            opt.value = w.id;
            opt.textContent = w.name;
            select.appendChild(opt);
        });

    } catch (e) {
        console.error("❌ فشل تحميل المستودعات للـ ABC", e);
    }
}

/* ============================================================
   ABC — ENTRY POINT
============================================================ */

async function initABCSection() {

    // تحميل المستودعات داخل القائمة
    await loadWarehousesForABC();

    // زر التحليل
    document.querySelector("#abc-load").addEventListener("click", async () => {
        const warehouseId = document.querySelector("#abc-warehouse").value;
        if (!warehouseId) return (window.UIE && window.UIE.notify ? window.UIE.notify.info("اختر مستودعاً أولاً") : console.info("اختر مستودعاً أولاً"));

        await runABCAnalysis(warehouseId);
    });
}

/* ============================================================
   RUN ABC ANALYSIS
============================================================ */

async function runABCAnalysis(warehouseId) {
    document.getElementById("abc-loader").classList.remove("hidden");
    document.getElementById("abc-content").classList.add("hidden");

    // 1) جلب الأصناف من المستودع
    const raw = await apiGet(`/api/intelligence/warehouse-items?warehouse_id=${warehouseId}`);
    if (!raw.ok) return (window.UIE && window.UIE.notify ? window.UIE.notify.info(raw.error) : console.info(raw.error));

    // 🔥 فلترة الأصناف (مهم جداً)
    const items = raw.items.filter(i => !i.is_archived);

    // 2) إرسال البيانات عبر POST
    const abc = await apiPost("/api/intelligence/abc", {
        warehouse_id: warehouseId,
        items: items
    });

    if (!abc.ok) return (window.UIE && window.UIE.notify ? window.UIE.notify.info(abc.error) : console.info(abc.error));

    const classified = abc.items;

    // 3) عرض النتائج
    renderABCSummary(classified);
    renderABCInsights(classified);
    renderABCCharts(classified);
    renderABCMiniTable(classified);
    renderABCTable(classified);

    document.getElementById("abc-loader").classList.add("hidden");
    document.getElementById("abc-content").classList.remove("hidden");
}

/* ============================================================
   SUMMARY
============================================================ */

function renderABCSummary(items) {
    const countA = items.filter(i => i.class === "A").length;
    const countB = items.filter(i => i.class === "B").length;
    const countC = items.filter(i => i.class === "C").length;

    const totalItems = items.length;
    const totalValue = items.reduce((s, i) => s + (i.annual_value || 0), 0);

    const valueA = items.filter(i => i.class === "A").reduce((s, i) => s + (i.annual_value || 0), 0);
    const valueB = items.filter(i => i.class === "B").reduce((s, i) => s + (i.annual_value || 0), 0);
    const valueC = items.filter(i => i.class === "C").reduce((s, i) => s + (i.annual_value || 0), 0);

    const deadCount = items.filter(i => (i.annual_usage || 0) === 0).length;

    const safeDiv = (num, den) => den === 0 ? 0 : (num / den) * 100;

    document.querySelector("#abc-a-count").textContent = countA;
    document.querySelector("#abc-b-count").textContent = countB;
    document.querySelector("#abc-c-count").textContent = countC;

    document.querySelector("#abc-a-value").textContent = valueA.toLocaleString();
    document.querySelector("#abc-b-value").textContent = valueB.toLocaleString();
    document.querySelector("#abc-c-value").textContent = valueC.toLocaleString();

    document.querySelector("#abc-a-percent").textContent = safeDiv(valueA, totalValue).toFixed(1) + "%";
    document.querySelector("#abc-b-percent").textContent = safeDiv(valueB, totalValue).toFixed(1) + "%";
    document.querySelector("#abc-c-percent").textContent = safeDiv(valueC, totalValue).toFixed(1) + "%";

    document.querySelector("#abc-total-value").textContent = totalValue.toLocaleString();
    document.querySelector("#abc-total-items").textContent = totalItems;
    document.querySelector("#abc-dead-count").textContent = deadCount;
}

/* ============================================================
   INSIGHTS
============================================================ */

function renderABCInsights(items) {
    const totalItems = items.length || 1;
    const totalValue = items.reduce((s, i) => s + (i.annual_value || 0), 0) || 1;

    const countA = items.filter(i => i.class === "A").length;
    const countC = items.filter(i => i.class === "C").length;

    const valueA = items.filter(i => i.class === "A").reduce((s, i) => s + (i.annual_value || 0), 0);
    const valueC = items.filter(i => i.class === "C").reduce((s, i) => s + (i.annual_value || 0), 0);

    const deadCount = items.filter(i => (i.annual_usage || 0) === 0).length;
    const lowMovement = items.filter(i => (i.annual_usage || 0) > 0 && i.annual_usage <= 5).length;

    const pctAItems = (countA / totalItems) * 100;
    const pctAValue = (valueA / totalValue) * 100;

    const pctCItems = (countC / totalItems) * 100;
    const pctCValue = (valueC / totalValue) * 100;

    const valueInsight = `
        فئة A تمثل حوالي ${pctAItems.toFixed(1)}٪ من الأصناف،
        لكنها تستحوذ على ${pctAValue.toFixed(1)}٪ من قيمة المخزون.
        بينما فئة C تشكل ${pctCItems.toFixed(1)}٪ من الأصناف
        وتمثل فقط ${pctCValue.toFixed(1)}٪ من القيمة.
    `;

    const movementInsight = `
        يوجد ${deadCount} صنف بدون أي حركة خلال السنة الماضية،
        و ${lowMovement} صنف بحركة ضعيفة جداً.
        هذه الأصناف مرشحة للمراجعة أو التصريف.
    `;

    document.querySelector("#abc-insight-value").textContent = valueInsight.trim();
    document.querySelector("#abc-insight-movement").textContent = movementInsight.trim();
}

/* ============================================================
   CHARTS
============================================================ */

let abcPieChart = null;
let abcBarChart = null;
let abcOverviewPie = null;

function renderABCCharts(items) {
    const countA = items.filter(i => i.class === "A").length;
    const countB = items.filter(i => i.class === "B").length;
    const countC = items.filter(i => i.class === "C").length;

    if (abcOverviewPie) abcOverviewPie.destroy();
    if (abcPieChart) abcPieChart.destroy();
    if (abcBarChart) abcBarChart.destroy();

    const colors = {
        A: "#6A8EAE",
        B: "#88C0A8",
        C: "#E0A96D"
    };

    // OVERVIEW PIE
    abcOverviewPie = new Chart(document.querySelector("#abc-overview-pie"), {
        type: "doughnut",
        data: {
            labels: ["فئة A", "فئة B", "فئة C"],
            datasets: [{
                data: [countA, countB, countC],
                backgroundColor: [colors.A, colors.B, colors.C],
                borderWidth: 0
            }]
        },
        options: { cutout: "62%", plugins: { legend: { position: "right" } } }
    });

    // MAIN PIE
    abcPieChart = new Chart(document.querySelector("#abc-pie"), {
        type: "doughnut",
        data: {
            labels: ["فئة A", "فئة B", "فئة C"],
            datasets: [{
                data: [countA, countB, countC],
                backgroundColor: [colors.A, colors.B, colors.C],
                borderWidth: 0
            }]
        },
        options: { cutout: "62%", plugins: { legend: { position: "right" } } }
    });

    // BAR — Top 10
    const topItems = [...items]
        .sort((a, b) => b.annual_value - a.annual_value)
        .slice(0, 10);

    const ctx = document.querySelector("#abc-bar").getContext("2d");

    abcBarChart = new Chart(ctx, {
        type: "bar",
        data: {
            labels: topItems.map(i => i.name),
            datasets: [{
                label: "القيمة السنوية",
                data: topItems.map(i => i.annual_value),
                backgroundColor: "#7B6F9E",
                borderRadius: 8
            }]
        },
        options: {
            plugins: { legend: { labels: { color: "#fff" } } },
            scales: {
                x: { ticks: { color: "#ccc" } },
                y: { ticks: { color: "#ccc" } }
            }
        }
    });
}

/* ============================================================
   MINI TABLE
============================================================ */

function renderABCMiniTable(items) {
    const tbody = document.querySelector("#abc-mini-table-body");
    tbody.innerHTML = "";

    const top5 = [...items]
        .sort((a, b) => b.annual_value - a.annual_value)
        .slice(0, 5);

    top5.forEach(i => {
        const tr = document.createElement("tr");
        tr.innerHTML = `
            <td>${i.code}</td>
            <td>${i.name}</td>
            <td>${i.annual_value.toLocaleString()}</td>
        `;
        tbody.appendChild(tr);
    });
}

/* ============================================================
   FULL TABLE
============================================================ */

function renderABCTable(items) {
    const tbody = document.querySelector("#abc-table tbody");
    tbody.innerHTML = "";

    items.forEach(i => {
        const tr = document.createElement("tr");
        tr.classList.add(`abc-row-${i.class}`);

        tr.innerHTML = `
            <td>${i.code}</td>
            <td>${i.name}</td>
            <td>${i.unit_cost}</td>
            <td>${i.on_hand}</td>
            <td>${i.annual_usage}</td>
            <td>${i.annual_value}</td>
            <td>${i.class}</td>
            <td>${i.cumulative_percentage}%</td>
        `;

        tbody.appendChild(tr);
    });
}

/* ============================================================
   NAVIGATION
============================================================ */

document.querySelector(".abc-nav").addEventListener("click", (e) => {
    if (!e.target.classList.contains("nav-btn")) return;

    const view = e.target.dataset.view;

    document.querySelectorAll(".nav-btn").forEach(b => b.classList.remove("active"));
    e.target.classList.add("active");

    document.querySelectorAll(".abc-view").forEach(v => v.classList.add("hidden"));
    document.getElementById(`abc-view-${view}`).classList.remove("hidden");
});