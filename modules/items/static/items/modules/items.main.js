/* ============================================================
   ITEMS MAIN MODULE — FINAL EDITION (OK-BASED API)
============================================================ */
console.log("🔥 items.main.js LOADED");

/* ============================================================
   EVENT BUS — GLOBAL LIGHTWEIGHT EVENT SYSTEM
============================================================ */
window.EventBus = {
    emit(event, data) {
        document.dispatchEvent(new CustomEvent(event, { detail: data }));
    },
    on(event, handler) {
        document.addEventListener(event, e => handler(e.detail));
    }
};

/* ============================================================
   GLOBAL FILTER STATE
============================================================ */
let FILTER_TYPE = "any";
let FILTER_BEHAVIOR = "any";

/* ============================================================
   PAGINATION STATE
============================================================ */
let CURRENT_PAGE = 1;
let PAGE_SIZE = 100;
let HAS_NEXT = false;
let CURRENT_QUERY = "";
let MODE = "search"; // search | show_all
let SHOW_ALL_ACTIVE = false;

/* ============================================================
   LOAD PAGE (PAGINATED)
============================================================ */
async function loadPage(reset = false) {
    if (reset) {
        CURRENT_PAGE = 1;
        window.ItemsData = [];
        ItemsRender.render([]);
    }

    let data;

    if (MODE === "show_all") {
        data = await ItemsAPI.showAllPaginated(CURRENT_PAGE, PAGE_SIZE);
    } else {
        data = await ItemsAPI.searchPaginated(
            CURRENT_QUERY,
            FILTER_TYPE,
            FILTER_BEHAVIOR,
            "active",
            CURRENT_PAGE,
            PAGE_SIZE
        );
    }

    if (!data || !Array.isArray(data.items)) return;

    window.ItemsData = (window.ItemsData || []).concat(data.items || []);
    HAS_NEXT = !!data.has_next;

    ItemsRender.append(data.items || []);

    CURRENT_PAGE += 1;
}

/* ============================================================
   KPI — SAFE VERSION (NO ERRORS IN OTHER PAGES)
============================================================ */
async function loadKPIs() {
    const kpiBox = document.querySelector(".items-kpi-grid");
    if (!kpiBox) return; // الصفحة ليست صفحة العناصر الرئيسية

    const data = await ItemsAPI.kpi();
    if (!data || !(data.ok || data.status === "success")) return;

    const totalEl     = document.getElementById("kpi-total-items");
    const typesEl     = document.getElementById("kpi-types");
    const unitsEl     = document.getElementById("kpi-units");
    const behaviorsEl = document.getElementById("kpi-behaviors");

    if (totalEl)     totalEl.innerText     = data.total;
    if (typesEl)     typesEl.innerText     = data.types;
    if (unitsEl)     unitsEl.innerText     = data.units;
    if (behaviorsEl) behaviorsEl.innerText = data.behaviors;
}

/* ============================================================
   SMART SEARCH
============================================================ */
async function smartSearch() {
    const input = document.getElementById("item-search");
    const q = (input?.value || "").trim();
    const kpiBox = document.querySelector(".items-kpi-grid");

    CURRENT_QUERY = q;
    SHOW_ALL_ACTIVE = false;
    MODE = "search";
    HAS_NEXT = false;

    const showAllBtn = document.getElementById("btn-show-all");
    if (showAllBtn) showAllBtn.innerText = "👁️ عرض الكل";

    if (!q.length) {
        if (kpiBox) kpiBox.style.display = "grid";
        window.ItemsData = [];
        ItemsRender.render([]);
        return;
    }

    if (kpiBox) kpiBox.style.display = "none";
    await loadPage(true);
}

/* ============================================================
   FILTERS
============================================================ */
function setTypeFilter(btn) {
    FILTER_TYPE = btn.dataset.type || "any";
    document.querySelectorAll("#item-type-chips .chip").forEach(c => c.classList.remove("active"));
    btn.classList.add("active");
    smartSearch();
}

function setBehaviorFilter(btn) {
    FILTER_BEHAVIOR = btn.dataset.behavior || "any";
    document.querySelectorAll("#item-behavior-chips .chip").forEach(c => c.classList.remove("active"));
    btn.classList.add("active");
    smartSearch();
}

/* ============================================================
   SCROLL LOADING
============================================================ */
window.addEventListener("scroll", () => {
    if (!HAS_NEXT) return;

    const nearBottom =
        window.innerHeight + window.scrollY >= document.body.offsetHeight - 300;

    if (nearBottom) {
        loadPage(false);
    }
});

/* ============================================================
   EVENT WIRING — ONLY FOR MAIN PAGE
============================================================ */
function initEvents() {

    /* ACTIONS من الـ RENDER (view/edit/archive via item:action) */
    document.addEventListener("item:action", async e => {
        const { id, action } = e.detail || {};
        if (!id || !action) return;

        if (action === "view") {
            ItemsFullView.open(id);
            return;
        }

        if (action === "edit") {
            ItemsModal.openEdit(id);
            return;
        }

        if (action === "archive") {
            const res = await ItemsAPI.archive(id);
            if (!res || !res.ok) {
                (window.UIE && window.UIE.notify ? window.UIE.notify.info("حدث خطأ أثناء الأرشفة") : console.info("حدث خطأ أثناء الأرشفة"));
                return;
            }

            EventBus.emit("items:changed");

            if (SHOW_ALL_ACTIVE && MODE === "show_all") {
                await loadPage(true);
            } else {
                await smartSearch();
            }

            return;
        }
    });

    /* EVENTS المباشرة من details box */
    document.addEventListener("item:archive", async e => {
        const id = e.detail;
        if (!id) return;

        const res = await ItemsAPI.archive(id);
        if (!res || !res.ok) {
            (window.UIE && window.UIE.notify ? window.UIE.notify.info("حدث خطأ أثناء الأرشفة") : console.info("حدث خطأ أثناء الأرشفة"));
            return;
        }

        EventBus.emit("items:changed");
        await smartSearch();
    });

    document.addEventListener("item:restore", async e => {
        const id = e.detail;
        if (!id) return;

        const res = await ItemsAPI.restore(id);
        if (!res || !res.ok) {
            (window.UIE && window.UIE.notify ? window.UIE.notify.info("حدث خطأ أثناء الاستعادة") : console.info("حدث خطأ أثناء الاستعادة"));
            return;
        }

        EventBus.emit("items:changed");
        await smartSearch();
    });

    document.addEventListener("item:recycle", async e => {
        const id = e.detail;
        if (!id) return;

        const res = await ItemsAPI.recycle(id);
        if (!res || !res.ok) {
            (window.UIE && window.UIE.notify ? window.UIE.notify.info("حدث خطأ أثناء النقل إلى السلة") : console.info("حدث خطأ أثناء النقل إلى السلة"));
            return;
        }

        EventBus.emit("items:changed");
        await smartSearch();
    });

    document.addEventListener("item:purge", async e => {
        const id = e.detail;
        if (!id) return;

        if (!(window.UIE && window.UIE.confirm ? await window.UIE.confirm({ message: "هل أنت متأكد من الحذف النهائي لهذا الصنف؟", danger: true }) : window.confirm("هل أنت متأكد من الحذف النهائي لهذا الصنف؟"))) return;

        const res = await ItemsAPI.purge(id);
        if (!res || !res.ok) {
            (window.UIE && window.UIE.notify ? window.UIE.notify.info("حدث خطأ أثناء الحذف النهائي") : console.info("حدث خطأ أثناء الحذف النهائي"));
            return;
        }

        EventBus.emit("items:changed");
        await smartSearch();
    });

    /* SEARCH INPUT */
    const searchInput = document.getElementById("item-search");
    if (searchInput) {
        searchInput.oninput = ItemsUtils.debounce(() => smartSearch(), 250);
    }

    /* FILTER BUTTONS */
    document.querySelectorAll("#item-type-chips .chip").forEach(btn => {
        btn.onclick = () => setTypeFilter(btn);
    });

    document.querySelectorAll("#item-behavior-chips .chip").forEach(btn => {
        btn.onclick = () => setBehaviorFilter(btn);
    });

    /* ADD ITEM */
    const addBtn = document.getElementById("btn-add-item");
    if (addBtn) addBtn.onclick = () => ItemsModal.openNew();

    /* NAVIGATION */
    const archiveBtn = document.getElementById("btn-archive");
    if (archiveBtn) archiveBtn.onclick = () => window.location.href = "/items/archive";

    const recycleBtn = document.getElementById("btn-recycle");
    if (recycleBtn) recycleBtn.onclick = () => window.location.href = "/items/recycle";

    const reportBtn = document.getElementById("btn-report");
    if (reportBtn) reportBtn.onclick = () => ItemsReportModal.open();

    /* ============================================================
       ARCHIVE ALL — BULK ARCHIVE
    ============================================================ */
    const archiveAllBtn = document.getElementById("btn-archive-all");
    if (archiveAllBtn) {
        archiveAllBtn.onclick = async () => {

            const noQuery = !CURRENT_QUERY.length;
            const noFilters = FILTER_TYPE === "any" && FILTER_BEHAVIOR === "any";
            const notShowAll = MODE !== "show_all";

            if (noQuery && noFilters && notShowAll) {
                (window.UIE && window.UIE.notify ? window.UIE.notify.info("⚠️ الرجاء تحديد العناصر أولًا (بحث – فلاتر – عرض الكل)") : console.info("⚠️ الرجاء تحديد العناصر أولًا (بحث – فلاتر – عرض الكل)"));
                return;
            }

            if (!(window.UIE && window.UIE.confirm ? await window.UIE.confirm({ message: "هل أنت متأكد من أرشفة كل العناصر المطابقة؟", danger: true }) : window.confirm("هل أنت متأكد من أرشفة كل العناصر المطابقة؟"))) return;

            archiveAllBtn.disabled = true;
            archiveAllBtn.innerText = "⏳ جارٍ الأرشفة...";

            const payload = {
                mode: MODE,
                query: CURRENT_QUERY,
                filter_type: FILTER_TYPE,
                filter_behavior: FILTER_BEHAVIOR
            };

            const res = await ItemsAPI.archiveBulk(payload);

            archiveAllBtn.disabled = false;
            archiveAllBtn.innerText = "🗄️ أرشفة الكل";

            if (!res || !res.ok) {
                (window.UIE && window.UIE.notify ? window.UIE.notify.info("حدث خطأ أثناء الأرشفة") : console.info("حدث خطأ أثناء الأرشفة"));
                return;
            }

            SHOW_ALL_ACTIVE = false;
            MODE = "search";
            CURRENT_QUERY = "";
            window.ItemsData = [];
            ItemsRender.render([]);

            EventBus.emit("items:changed");

            (window.UIE && window.UIE.notify ? window.UIE.notify.info(`✔️ تم أرشفة ${res.count} عنصر بنجاح`) : console.info(`✔️ تم أرشفة ${res.count} عنصر بنجاح`));
        };
    }

    /* ============================================================
       SHOW ALL
    ============================================================ */
    const showAllBtn = document.getElementById("btn-show-all");
    if (showAllBtn) {
        showAllBtn.onclick = async () => {

            const kpiBox = document.querySelector(".items-kpi-grid");

            if (SHOW_ALL_ACTIVE) {
                SHOW_ALL_ACTIVE = false;
                MODE = "search";
                HAS_NEXT = false;
                CURRENT_QUERY = "";
                CURRENT_PAGE = 1;

                if (kpiBox) kpiBox.style.display = "grid";

                window.ItemsData = [];
                ItemsRender.render([]);

                showAllBtn.innerText = "👁️ عرض الكل";
                return;
            }

            SHOW_ALL_ACTIVE = true;
            MODE = "show_all";
            CURRENT_QUERY = "";
            CURRENT_PAGE = 1;

            if (kpiBox) kpiBox.style.display = "none";

            window.ItemsData = [];
            ItemsRender.render([]);

            const data = await ItemsAPI.showAllPaginated(1, PAGE_SIZE);
            if (!data || !(data.ok || data.status === "success")) return;

            window.ItemsData = data.items || [];
            HAS_NEXT = !!data.has_next;

            ItemsRender.append(data.items || []);

            CURRENT_PAGE = 2;

            showAllBtn.innerText = "🙈 إخفاء الكل";
        };
    }
}

/* ============================================================
   INIT PAGE — ONLY IF MAIN PAGE EXISTS
============================================================ */
function initPage() {
    if (!document.getElementById("items-list")) return; // حماية الصفحات الأخرى

    loadKPIs();
    initEvents();

    // روابط عميقة (لوحة البحث السريع واختصارات لوحة التحكم): ?open=<id> يفتح الصنف، ?new=1 يفتح الإنشاء
    const params = new URLSearchParams(window.location.search);
    const openId = Number(params.get("open"));
    if (openId) {
        setTimeout(() => window.ItemsModal && ItemsModal.openEdit(openId), 200);
    } else if (params.get("new")) {
        setTimeout(() => window.ItemsModal && ItemsModal.open(), 200);
    }
}

/* ============================================================
   REALTIME KPI + PAGE RE-INIT (BFCache)
============================================================ */
document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "visible") {
        loadKPIs();
    }
});

EventBus.on("items:changed", () => {
    loadKPIs();

    const list = document.getElementById("items-list");
    if (!list) return;

    if (MODE === "show_all") {
        loadPage(true);
    } else if (CURRENT_QUERY.length) {
        smartSearch();
    }
});

// 🔥 تحديث عند الرجوع أو إعادة إظهار الصفحة (Back/Forward + BFCache)
window.addEventListener("pageshow", () => {
    loadKPIs();

    const list = document.getElementById("items-list");
    if (!list) return;

    if (MODE === "show_all") {
        loadPage(true);
    } else if (CURRENT_QUERY.length) {
        smartSearch();
    }
});

/* ============================================================
   DOM READY
============================================================ */
document.addEventListener("DOMContentLoaded", initPage);