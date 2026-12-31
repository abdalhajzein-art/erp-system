// ============================================================
// فتح مودال الذكاء + تحميل التابات + تحميل الأقسام
// ============================================================

window.openIntelligenceModal = async function (section = "overview") {

    const routes = {
        "overview": "/inventory-hub/intelligence/overview",
        "movements": "/inventory-hub/intelligence/movements",
        "forecast": "/inventory-hub/intelligence/forecast",
        "reorder_point": "/inventory-hub/intelligence/reorder-point",
        "safety_stock": "/inventory-hub/intelligence/safety-stock",
        "demand_planning": "/inventory-hub/intelligence/demand-planning",
        "aging": "/inventory-hub/intelligence/aging",
        "abc": "/inventory-hub/intelligence/abc",
        "reservations": "/inventory-hub/intelligence/reservations",
        "shipments": "/inventory-hub/intelligence/shipments",
        "receiving": "/inventory-hub/intelligence/receiving",
        "transfers": "/inventory-hub/intelligence/transfers",
        "adjustments": "/inventory-hub/intelligence/adjustments",
        "corrections": "/inventory-hub/intelligence/corrections",
        "cycle_count": "/inventory-hub/intelligence/cycle-count",
        "reversals": "/inventory-hub/intelligence/reversals",
        "audit": "/inventory-hub/intelligence/audit"
    };

    const html = await fetch(routes[section]).then(r => r.text());

    // تسميات عربية مرتبة حسب دورة عمل المخزن بدل المفاتيح الإنجليزية
    const TAB_LABELS = {
        overview:        "نظرة عامة",
        movements:       "حركات المخزون",
        forecast:        "التنبؤ بالطلب",
        reorder_point:   "نقطة إعادة الطلب",
        safety_stock:    "مخزون الأمان",
        demand_planning: "تخطيط الطلب",
        aging:           "أعمار المخزون",
        abc:             "تحليل ABC",
        reservations:    "الحجوزات",
        shipments:       "الشحنات",
        receiving:       "الاستلام",
        transfers:       "التحويلات",
        adjustments:     "التسويات",
        corrections:     "التصحيحات",
        cycle_count:     "الجرد الدوري",
        reversals:       "عكس الحركات",
        audit:           "سجل التدقيق"
    };
    const ORDER = ["overview","movements","receiving","shipments","transfers","reservations","adjustments","corrections","reversals","cycle_count","audit","abc","aging","forecast","reorder_point","safety_stock","demand_planning"];
    const tabs = ORDER.filter(k => routes[k]).map(key => `
        <button type="button" class="int-tab-btn ${key === section ? "active" : ""}" data-sec="${key}">
            ${TAB_LABELS[key] || key}
        </button>
    `).join("");

    const body = `
        <div class="int-tabs">${tabs}</div>
        <div id="intelligence-content">${html}</div>
    `;

    UIEModal.open({
        title: "ذكاء المخزون",
        size: "xl",
        body: body,
        closeOnBg: true,

        onOpen: () => {

            document.querySelectorAll(".int-tab-btn").forEach(btn => {
                btn.addEventListener("click", async () => {

                    const sec = btn.getAttribute("data-sec");

                    document.querySelectorAll(".int-tab-btn").forEach(b => b.classList.remove("active"));
                    btn.classList.add("active");

                    const newHtml = await fetch(routes[sec]).then(r => r.text());
                    document.getElementById("intelligence-content").innerHTML = newHtml;

                    loadSectionJS(sec, () => {
                        requestAnimationFrame(() => runSectionInit(sec));
                    });
                });
            });

            loadSectionJS(section, () => {
                requestAnimationFrame(() => runSectionInit(section));
            });
        }
    });
};


// ============================================================
// دوال API مشتركة
// ============================================================

async function apiGet(url) {
    try {
        const res = await fetch(url, {
            method: "GET",
            headers: { "Content-Type": "application/json" }
        });
        return await res.json();
    } catch (err) {
        console.error("❌ API GET Error:", err);
        return { ok: false, error: "Network error" };
    }
}

async function apiPost(url, body) {
    try {
        const res = await fetch(url, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(body)
        });
        return await res.json();
    } catch (err) {
        console.error("❌ API POST Error:", err);
        return { ok: false, error: "Network error" };
    }
}


// ============================================================
// تحميل سكربت قسم ذكاء (مع حماية من التكرار)
// ============================================================

function loadSectionJS(section, callback) {

    window.__loadedIntScripts = window.__loadedIntScripts || {};

    // 🔥 حماية من التحميل المكرر
    if (window.__loadedIntScripts[section]) {
        console.log(`⚡ سكربت ${section}.js محمّل مسبقًا`);
        if (callback) callback();
        return;
    }

    const scriptPath = `/static/inventory_hub/intelligence/js/${section}.js?v=${Date.now()}`;

    document.querySelectorAll(`script[data-int-sec="${section}"]`).forEach(s => s.remove());

    const s = document.createElement("script");
    s.src = scriptPath;
    s.dataset.intSec = section;

    s.onload = () => {
        console.log(`🔥 سكربت ${section}.js تم تحميله`);

        // تسجيل أنه تم تحميله
        window.__loadedIntScripts[section] = true;

        if (callback) callback();
    };

    s.onerror = () => {
        console.error(`❌ فشل تحميل سكربت ${section}.js`);
    };

    document.body.appendChild(s);
}


// ============================================================
// تحميل قائمة المستودعات (مشترك ذكاء + عمليات)
// ============================================================

async function loadWarehouses(selector) {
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


// ============================================================
// تشغيل init الصحيح لكل قسم ذكاء
// ============================================================

function runSectionInit(section) {

    console.log(`🚀 تشغيل init لقسم: ${section}`);

    switch (section) {

        case "overview":
            if (typeof initOverviewSection === "function") initOverviewSection();
            break;

        case "abc":
            if (typeof initABCSection === "function") initABCSection();
            break;

        case "movements":
            if (typeof initMovementsSection === "function") initMovementsSection();
            break;

        case "forecast":
            if (typeof initForecastSection === "function") initForecastSection();
            break;

        case "aging":
            if (typeof initAgingSection === "function") initAgingSection();
            break;

        case "demand_planning":
            if (typeof initDemandPlanningSection === "function") initDemandPlanningSection();
            break;

        case "safety_stock":
            if (typeof initSafetyStockSection === "function") initSafetyStockSection();
            break;

        case "reorder_point":
            if (typeof initReorderPointSection === "function") initReorderPointSection();
            break;

        case "reservations":
            if (typeof initReservationsSection === "function") initReservationsSection();
            break;

        case "shipments":
            if (typeof initShipmentsSection === "function") initShipmentsSection();
            break;

        case "receiving":
            if (typeof initReceivingSection === "function") initReceivingSection();
            break;

        case "adjustments":
            if (typeof initAdjustmentsSection === "function") initAdjustmentsSection();
            break;

        case "transfers":
            if (typeof initTransfersSection === "function") initTransfersSection();
            break;

        case "cycle_count":
            if (typeof initCycleCountSection === "function") initCycleCountSection();
            break;

        case "audit":
            if (typeof initAuditSection === "function") initAuditSection();
            break;

        case "corrections":
            if (typeof initCorrectionsSection === "function") initCorrectionsSection();
            break;

        case "reversals":
            loadSectionJS("corrections", () => {
                loadSectionJS("reversals", () => {
                    requestAnimationFrame(() => {
                        if (typeof initReversalsSection === "function") {
                            initReversalsSection();
                        }
                    });
                });
            });
            break;

        default:
            console.log(`ℹ️ لا يوجد init خاص لقسم: ${section}`);
    }
}


// ============================================================
// نقطة دخول موحّدة لمودالات العمليات التشغيلية
// ============================================================

window.openInventoryOperationModal = function (opKey) {
    if (typeof OperationModal === "object" && typeof OperationModal.open === "function") {
        OperationModal.open(opKey);
    } else {
        console.error("❌ OperationModal غير محمّل أو غير معرّف بعد");
    }
};

// ============================================================
// فتح قسم مباشرة من الرابط: /inventory-hub/?section=abc
// (يُستخدم عند إعادة التوجيه من الروابط المباشرة لأقسام الذكاء)
// ============================================================
document.addEventListener("DOMContentLoaded", () => {
    const sec = new URLSearchParams(location.search).get("section");
    if (sec && typeof window.openIntelligenceModal === "function") {
        try { window.openIntelligenceModal(sec); } catch (e) { /* متجاهل */ }
    }
});
