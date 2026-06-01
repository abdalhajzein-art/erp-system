/* ============================================================
   MOVEMENTS SECTION ENGINE — INTELLIGENCE VERSION (FINAL CLEAN)
============================================================ */

let MOV_ITEMS = [];
let MOV_SELECTED = null;

/* ============================================================
   REAL MOVEMENT DICTIONARY + DIRECTION
============================================================ */

const MOV_DICT = {
    IN: "إدخال",
    OUT: "إخراج",

    TR_IN: "تحويل (دخول)",
    TR_OUT: "تحويل (خروج)",

    CC_IN: "جرد (زيادة)",
    CC_OUT: "جرد (نقص)",

    ADJ_IN: "تعديل (زيادة)",
    ADJ_OUT: "تعديل (نقص)",

    CORR_IN: "تصحيح (زيادة)",
    CORR_OUT: "تصحيح (نقص)",

    RSV: "حجز",
    URS: "فك حجز",
    COM: "تسليم محجوز",

    REV_IN: "عكس إدخال",
    REV_OUT: "عكس إخراج",
    REV_RSV: "عكس حجز",
    REV_URS: "عكس فك حجز",
    REV_COM: "عكس تسليم",
    REV_TR_IN: "عكس تحويل (دخول)",
    REV_TR_OUT: "عكس تحويل (خروج)",
    REV_CC_IN: "عكس جرد (زيادة)",
    REV_CC_OUT: "عكس جرد (نقص)",
};

function movementDirection(t) {
    if (!t) return "NONE";

    const IN_TYPES = [
        "IN", "TR_IN", "CC_IN", "ADJ_IN", "CORR_IN",
        "REV_OUT", "REV_TR_OUT", "REV_CC_OUT"
    ];

    const OUT_TYPES = [
        "OUT", "TR_OUT", "CC_OUT", "ADJ_OUT", "CORR_OUT",
        "REV_IN", "REV_TR_IN", "REV_CC_IN"
    ];

    if (IN_TYPES.includes(t)) return "IN";
    if (OUT_TYPES.includes(t)) return "OUT";
    return "NONE";
}

/* ============================================================
   LOAD WAREHOUSES FOR MOVEMENTS
============================================================ */
async function loadWarehousesForMovements() {
    const select = document.querySelector("#mov-warehouse");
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
        console.error("❌ فشل تحميل المستودعات للحركات", e);
    }
}

/* ============================================================
   ENTRY POINT
============================================================ */
function initMovementsSection() {
    console.log("🔥 initMovementsSection() started");

    loadWarehousesForMovements().then(() => {
        loadMovItemsForWarehouse();
    });

    document.querySelector("#mov-warehouse")
        ?.addEventListener("change", loadMovItemsForWarehouse);

    setupMovSmartSearch();

    document.querySelector("#mov-run")
        ?.addEventListener("click", runMovementsAnalysis);
}

/* ============================================================
   LOAD ITEMS FOR WAREHOUSE
============================================================ */
async function loadMovItemsForWarehouse() {
    const wid = document.querySelector("#mov-warehouse")?.value;
    if (!wid) return;

    const raw = await apiGet(`/api/intelligence/warehouse-items-aging?warehouse_id=${wid}`);

    if (!raw.ok) return uieToast.error("فشل تحميل الأصناف");

    MOV_ITEMS = raw.items || [];
}

/* ============================================================
   SMART SEARCH
============================================================ */
function setupMovSmartSearch() {

    const input = document.querySelector("#mov-item-search");
    const box = document.querySelector("#mov-item-results");

    if (!input || !box) return;

    input.addEventListener("input", () => {
        const q = input.value.trim().toLowerCase();

        if (!q) {
            box.classList.add("hidden");
            return;
        }

        const results = MOV_ITEMS.filter(i => {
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
            div.onclick = () => selectMovItem(i);
            box.appendChild(div);
        });

        box.classList.remove("hidden");
    });
}

/* ============================================================
   SELECT ITEM
============================================================ */
function selectMovItem(item) {
    MOV_SELECTED = item;

    document.querySelector("#mov-item-search").value =
        `${item.code} — ${item.name}`;

    document.querySelector("#mov-item-results").classList.add("hidden");
}

/* ============================================================
   RUN MOVEMENTS ANALYSIS
============================================================ */
async function runMovementsAnalysis() {

    if (!MOV_SELECTED)
        return uieToast.error("اختر صنفاً أولاً");

    const wid = document.querySelector("#mov-warehouse").value;
    if (!wid)
        return uieToast.error("اختر مستودعاً");

    const from = document.querySelector("#mov-date-from").value || "";
    const to = document.querySelector("#mov-date-to").value || "";
    const type = document.querySelector("#mov-type").value || "";

    const itemId = MOV_SELECTED.item_id || MOV_SELECTED.id;

    if (!itemId) {
        console.error("❌ MOV_SELECTED بدون item_id أو id:", MOV_SELECTED);
        return uieToast.error("لا يمكن تحديد رقم الصنف.");
    }

    const params = new URLSearchParams({
        item_id: itemId,
        warehouse_id: wid,
        movement_type: type,
        date_from: from,
        date_to: to,
    });

    const url = `/api/intelligence/movements?` + params.toString();

    console.log("🔍 FINAL URL:", url);

    const raw = await apiGet(url);
    if (!raw.ok) return uieToast.error(raw.error || "فشل جلب الحركات");

    renderMovementsResults(raw.items || []);
}

/* ============================================================
   RENDER RESULTS + INTELLIGENCE
============================================================ */
function renderMovementsResults(list) {

    document.querySelector("#mov-results").classList.remove("hidden");

    /* ============================
       BASIC KPIs
    ============================= */
    let totalIn = 0;
    let totalOut = 0;
    let lastMovement = "-";

    if (list.length > 0) {
        lastMovement = list[0].created_at || "-";
    }

    const typeCounts = {};
    let totalQtyAbs = 0;

    list.forEach(m => {
        const q = Math.abs(m.quantity || 0);
        totalQtyAbs += q;

        const t = m.movement_type || "-";
        typeCounts[t] = (typeCounts[t] || 0) + 1;

        const dir = movementDirection(t);
        if (dir === "IN") totalIn += q;
        if (dir === "OUT") totalOut += q;
    });

    document.querySelector("#mov-total-in").textContent = totalIn;
    document.querySelector("#mov-total-out").textContent = totalOut;
    document.querySelector("#mov-net").textContent = totalIn - totalOut;
    document.querySelector("#mov-count").textContent = list.length;
    document.querySelector("#mov-last").textContent = lastMovement;

    /* ============================
       DOMINANT TYPE + ACTIVITY LEVEL
    ============================= */
    let dominantType = "-";
    let dominantCount = 0;

    Object.entries(typeCounts).forEach(([t, c]) => {
        if (c > dominantCount) {
            dominantCount = c;
            dominantType = t;
        }
    });

    const dominantLabel = dominantType === "-" ? "-" : translateMovType(dominantType);
    document.querySelector("#mov-dominant-type").textContent = dominantLabel;

    const activityLevel = classifyActivityLevel(list);
    document.querySelector("#mov-activity-level").textContent = activityLevel;

    /* ============================
       INTELLIGENCE INSIGHTS
    ============================= */
    const activityInsight = buildActivityInsight(list, totalIn, totalOut, activityLevel, dominantLabel);
    const anomaliesInsight = buildAnomaliesInsight(list, totalQtyAbs);

    document.querySelector("#mov-insight-activity").textContent = activityInsight;
    document.querySelector("#mov-insight-anomalies").textContent = anomaliesInsight;

    /* ============================
       TIMELINE
    ============================= */
    const timeline = document.querySelector("#mov-timeline");
    timeline.innerHTML = "";

    if (list.length === 0) {
        timeline.innerHTML = "<p>لا يوجد حركات ضمن الفترة المحددة.</p>";
    }

    const recent = list.slice(0, 10);

    recent.forEach(m => {
        const div = document.createElement("div");
        div.className = `timeline-item ${m.movement_type?.toLowerCase() || ""}`;

        div.innerHTML = `
            <div><strong>${translateMovType(m.movement_type)}</strong> — ${Math.abs(m.quantity || 0)}</div>
            <div class="uie-list-sub">${m.created_at || "-"}</div>
            <div class="uie-list-sub">${m.reference_type || ""} ${m.reference_id || ""}</div>
        `;

        timeline.appendChild(div);
    });

    /* ============================
       TABLE (بدون زر عكس)
    ============================= */
    const tbody = document.querySelector("#mov-table-body");
    tbody.innerHTML = "";

    list.forEach(m => {
        const tr = document.createElement("tr");

        tr.innerHTML = `
            <td>${m.created_at || "-"}</td>
            <td>${translateMovType(m.movement_type)}</td>
            <td>${Math.abs(m.quantity || 0)}</td>
            <td>${m.warehouse_name || "-"}</td>
            <td>${m.user_name || "-"}</td>
            <td>${(m.reference_type || "-") + " " + (m.reference_id || "")}</td>
        `;

        tbody.appendChild(tr);
    });
}

/* ============================================================
   INTELLIGENCE HELPERS
============================================================ */
function classifyActivityLevel(list) {
    const count = list.length;

    if (count === 0) return "لا يوجد حركة";
    if (count <= 5) return "حركة هادئة";
    if (count <= 20) return "حركة طبيعية";
    if (count <= 50) return "حركة نشطة";
    return "حركة عالية جداً";
}

function buildActivityInsight(list, totalIn, totalOut, activityLevel, dominantLabel) {
    if (list.length === 0) {
        return "لا توجد أي حركات ضمن الفترة المحددة، الصنف يبدو خاملاً في هذه الفترة.";
    }

    const net = totalIn - totalOut;
    const direction =
        net > 0 ? "الرصيد يميل للزيادة" :
        net < 0 ? "الرصيد يميل للانخفاض" :
        "الرصيد مستقر تقريباً";

    return `
        مستوى النشاط الحالي: ${activityLevel}.
        نوع الحركة المسيطر: ${dominantLabel || "غير محدد"}.
        إجمالي الإدخالات: ${totalIn}، إجمالي الإخراجات: ${totalOut}.
        ${direction}.
    `.trim();
}

function buildAnomaliesInsight(list, totalQtyAbs) {
    if (list.length === 0) {
        return "لا يمكن رصد شذوذ بدون أي حركات مسجلة.";
    }

    const avgQty = totalQtyAbs / list.length || 0;
    let bigMoves = 0;
    let noRef = 0;

    list.forEach(m => {
        const q = Math.abs(m.quantity || 0);
        if (avgQty > 0 && q >= avgQty * 3) bigMoves++;
        if (!m.reference_type) noRef++;
    });

    if (bigMoves === 0 && noRef === 0) {
        return "لم يتم رصد حركات غير اعتيادية، النمط يبدو منطقياً ومتسقاً مع الاستخدام الطبيعي.";
    }

    let parts = [];
    if (bigMoves > 0) {
        parts.push(`تم رصد ${bigMoves} حركة بكميات أكبر من المعتاد بشكل واضح.`);
    }
    if (noRef > 0) {
        parts.push(`يوجد ${noRef} حركة بدون مرجع واضح، يُفضّل مراجعتها.`);
    }

    return parts.join(" ");
}

/* ============================================================
   HELPERS
============================================================ */
function translateMovType(t) {
    if (!t) return "-";
    return MOV_DICT[t] || t;
}