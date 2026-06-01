/* ============================================================
   FULLVIEW — PURCHASE MODULE (MULTI‑ENTITY EDITION)
   Supports: po, supplier, item, warehouse
============================================================ */

window.FullView = window.FullView || {};

(function () {

    /* ============================
       STATE
    ============================ */
    const state = {
        type: null,
        id: null,
        data: null,
        activeTab: "overview",
        isOpen: false,
        cache: {},
        role: null,
        permissions: [],
    };

    FullView.state = state;

    /* ============================
       DOM REFERENCES
    ============================ */
    let content          = null;
    let tabsContainer    = null;
    let actionsContainer = null;

    FullView._bindDOM = function () {
        content          = document.querySelector("#fullview-panel .fv-tab-content");
        tabsContainer    = document.querySelector("#fullview-modal .fv-tabs");
        actionsContainer = document.querySelector("#fullview-modal #fv-actions");
        FullView.content = content;
    };

    /* ============================
       HELPERS
    ============================ */
    function showLoading() {
        if (!content) return;
        content.innerHTML = `
            <div class="fv-loading">
                <div class="fv-spinner"></div>
                جاري التحميل...
            </div>
        `;
    }

    function showError(msg) {
        if (!content) return;
        content.innerHTML = `
            <div class="fv-error">${msg || "حدث خطأ غير متوقع"}</div>
        `;
    }

    /* ============================
       GENERIC TABLE RENDERER (NEW)
    ============================ */
    FullView.renderTable = function(headers, rows) {

        if (!headers || !headers.length) {
            return `<div class="fv-empty">لا توجد بيانات</div>`;
        }

        if (!rows || !rows.length) {
            return `
                <table class="fv-table">
                    <thead>
                        <tr>${headers.map(h => `<th>${h}</th>`).join("")}</tr>
                    </thead>
                    <tbody>
                        <tr><td colspan="${headers.length}" class="fv-empty">لا توجد بيانات</td></tr>
                    </tbody>
                </table>
            `;
        }

        return `
            <table class="fv-table">
                <thead>
                    <tr>
                        ${headers.map(h => `<th>${h}</th>`).join("")}
                    </tr>
                </thead>
                <tbody>
                    ${rows.map(r => `
                        <tr>
                            ${r.map(c => `<td>${c == null ? "-" : c}</td>`).join("")}
                        </tr>
                    `).join("")}
                </tbody>
            </table>
        `;
    };

    /* ============================
       LOAD SESSION (RBAC)
    ============================ */
    FullView.loadSession = async function () {
        try {
            const res  = await fetch("/session/api/info");
            const data = await res.json();

            if (!data || !data.user) {
                console.warn("Session API returned invalid data:", data);
                state.role        = null;
                state.permissions = [];
                return;
            }

            const roles = data.user.roles || [];
            state.role        = roles.length ? String(roles[0]).toLowerCase() : null;
            state.permissions = data.user.permissions || [];

            console.log("RBAC Loaded:", {
                role: state.role,
                permissions: state.permissions
            });

        } catch (e) {
            console.error("Failed to load session info:", e);
            state.role        = null;
            state.permissions = [];
        }
    };

    /* ============================
       OPEN FULLVIEW — MULTI ENTITY
    ============================ */
    FullView.open = async function (type, id) {

        if (!id || id === "undefined") {
            console.warn("FullView.open called WITHOUT VALID ID:", type, id);
            return;
        }

        try {
            // RBAC أولاً
            await FullView.loadSession();

            state.type = type;
            state.id   = id;

            const modal = document.getElementById("fullview-modal");
            modal.classList.add("open");

            FullView._bindDOM();
            showLoading();

            await loadData(type, id);

            FullView._bindDOM();
            injectHeader();
            renderTabs();
            renderContent();

            // Actions فقط للـ PO
            if (type === "po" && typeof FullView.renderActions === "function") {
                FullView.renderActions();
            } else if (actionsContainer) {
                actionsContainer.innerHTML = "";
            }

            state.isOpen = true;

        } catch (e) {
            console.error(e);
            showError("حدث خطأ أثناء تحميل البيانات");
        }
    };

    /* ============================
       CLOSE
    ============================ */
    FullView.close = function () {
        document.getElementById("fullview-modal").classList.remove("open");
        state.isOpen = false;
    };

    /* ============================
       INVALIDATE CACHE
    ============================ */
    FullView.invalidate = function (type, id) {
        delete state.cache[`${type}_${id}`];
    };

    /* ============================
       LOAD DATA — MULTI ENTITY
    ============================ */
    async function loadData(type, id) {

        const key = `${type}_${id}`;
        if (state.cache[key]) {
            state.data = state.cache[key];
            return;
        }

        const url = {
            po:        `/api/purchase-orders/${id}/full`,
            supplier:  `/api/suppliers/${id}/full`,
            item:      `/items/api/full/${id}`,
            warehouse: `/api/warehouses/${id}/full`,
        }[type];

        if (!url) throw new Error("Invalid FullView type");

        const res = await fetch(url);
        const raw = await res.json();

        if (!raw.ok) throw new Error(raw.error || "load_failed");

        state.cache[key] = raw;
        state.data       = raw;

        // >>> NEW: MERGE RETURN DATA INTO STATE
        state.data.return_lines   = raw.return_lines   || [];
        state.data.return_headers = raw.return_headers || [];
    }

    /* ============================
       HEADER — MULTI ENTITY
    ============================ */
    function injectHeader() {

        const header = document.querySelector("#fullview-modal .fv-header");
        if (!header) return;

        const titleEl = header.querySelector(".fv-header-title");
        const subEl   = header.querySelector(".fv-header-subtitle");

        const t = state.type;
        const d = state.data || {};

        const map = {
            po: () => [
                `أمر شراء #${d.order?.po_number || d.order?.id}`,
                `${d.order?.supplier?.name || "-"} — ${d.order?.warehouse?.name || "-"}`
            ],

            supplier: () => [
                d.overview?.name,
                d.overview?.company || d.overview?.phone || ""
            ],

            item: () => [
                d.overview?.name,
                d.overview?.code || ""
            ],

            warehouse: () => [
                d.overview?.name,
                d.overview?.location || ""
            ],
        };

        const [title, subtitle] = map[t]?.() || ["—", ""];

        titleEl.textContent = title;
        subEl.textContent   = subtitle;
    }

    /* ============================
       TABS — MULTI ENTITY
    ============================ */
    function renderTabs() {

        FullView._bindDOM();
        if (!tabsContainer) return;

        const t = state.type;

        const tabs = {
            po: [
                { id: "overview",  label: "نظرة عامة" },
                { id: "review",    label: "مراجعة" },
                { id: "receiving", label: "الاستلام" },
                { id: "activity",  label: "النشاط" },
                { id: "files",     label: "الملفات" },
                { id: "relations", label: "العلاقات" },
                { id: "return",    label: "المرتجعات" },
            ],

            supplier: [
                { id: "overview",  label: "نظرة عامة" },
                { id: "relations", label: "العلاقات" },
                { id: "analytics", label: "تحليلات" },
                { id: "timeline",  label: "السجل الزمني" },
            ],

            item: [
                { id: "overview",  label: "نظرة عامة" },
                { id: "relations", label: "العلاقات" },
                { id: "analytics", label: "تحليلات" },
                { id: "files",     label: "الملفات" },
                { id: "timeline",  label: "السجل الزمني" },
            ],

            warehouse: [
                { id: "overview",  label: "نظرة عامة" },
                { id: "relations", label: "العلاقات" },
                { id: "analytics", label: "تحليلات" },
                { id: "timeline",  label: "السجل الزمني" },
            ],
        }[t];

        tabsContainer.innerHTML = tabs.map(tab => `
            <div class="fv-tab ${state.activeTab === tab.id ? "active" : ""}"
                 data-tab="${tab.id}">
                ${tab.label}
            </div>
        `).join("");

        tabsContainer.querySelectorAll(".fv-tab").forEach(el => {
            el.addEventListener("click", () => {
                state.activeTab = el.dataset.tab;
                renderTabs();
                renderContent();
            });
        });
    }

    /* ============================
       CONTENT ROUTER — MULTI ENTITY
    ============================ */
    function renderContent() {

        FullView._bindDOM();
        if (!content) return;

        const t   = state.type;
        const tab = state.activeTab;

        const routes = {

            overview: {
                po:        renderOverview,
                supplier:  renderOverview_supplier,
                item:      renderOverview_item,
                warehouse: renderOverview_warehouse,
            }[t],

            relations: {
                po:        renderRelations,
                supplier:  renderRelations_supplier,
                item:      renderRelations_item,
                warehouse: renderRelations_warehouse,
            }[t],

            analytics: {
                supplier:  renderAnalytics_supplier,
                item:      renderAnalytics_item,
                warehouse: renderAnalytics_warehouse,
            }[t],

            timeline: {
                supplier:  renderTimeline_supplier,
                item:      renderTimeline_item,
                warehouse: renderTimeline_warehouse,
            }[t],

            review:    t === "po" ? renderReviewTab : null,
            receiving: t === "po" ? renderReceiving : null,
            activity:  t === "po" ? renderActivity  : null,
            files:     t === "po" ? renderFiles     : (t === "item" ? renderFiles_item : null),

            return:    t === "po" ? renderReturnTab : null,
        };

        if (typeof routes[tab] === "function") {
            routes[tab]();
        } else {
            content.innerHTML = `<div class="fv-error">لا يوجد محتوى لهذه التبويبة</div>`;
        }
    }

    /* ============================
       >>> NEW: RETURN TAB LOADER
    ============================ */
    function renderReturnTab() {
        if (window.POReturnRender) {
            window.POReturnRender();
        } else {
            FullView.content.innerHTML = `<div class="fv-error">ملف المرتجع غير محمّل</div>`;
        }
    }

})();