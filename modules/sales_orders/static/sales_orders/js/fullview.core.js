/* ============================================================
   FULLVIEW — SALES ORDERS CORE ENGINE (SO ONLY)
   ENTERPRISE EDITION — 2026
============================================================ */

window.FullView = window.FullView || {};

(function () {

    /* ============================
       GLOBAL STATE
    ============================ */
    const state = {
        type: "so",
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
       GENERIC TABLE RENDERER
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
                    <tr>${headers.map(h => `<th>${h}</th>`).join("")}</tr>
                </thead>
                <tbody>
                    ${rows.map(r => `
                        <tr>${r.map(c => `<td>${c == null ? "-" : c}</td>`).join("")}</tr>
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
            state.role        = [];
            state.permissions = [];
            return;
        }

        // 🔥 roles الآن قائمة كاملة وليس دور واحد
        const roles = (data.user.roles || []).map(r => String(r).toLowerCase());

        state.role        = roles;                     // قائمة أدوار
        state.permissions = data.user.permissions || [];

    } catch (e) {
        console.error("Failed to load session info:", e);
        state.role        = [];
        state.permissions = [];
    }
    };

    /* ============================
       OPEN FULLVIEW (SO ONLY)
    ============================ */
    FullView.open = async function (type, id) {

        if (!id || id === "undefined") {
            console.warn("FullView.open called WITHOUT VALID ID:", type, id);
            return;
        }

        state.type = "so";

        try {
            await FullView.loadSession();

            state.id = id;
            

            const modal = document.getElementById("fullview-modal");
            if (modal) modal.classList.add("open");

            FullView._bindDOM();
            showLoading();

            await loadData(id);

            FullView._bindDOM();
            injectHeader();
            renderTabs();
            renderContent();

            if (typeof FullView.renderActions === "function") {
                FullView.renderActions();
            } else if (actionsContainer) {
                actionsContainer.innerHTML = "";
            }

            state.isOpen = true;

        } catch (e) {
            console.error(e);
            showError("تعذّر تحميل تفاصيل أمر البيع");
        }
    };

    /* ============================
       CLOSE
    ============================ */
    FullView.close = function () {
        const modal = document.getElementById("fullview-modal");
        if (modal) modal.classList.remove("open");
        state.isOpen = false;
    };

    /* ============================
       INVALIDATE CACHE
    ============================ */
    FullView.invalidate = function (_type, id) {
        delete state.cache[`so_${id}`];
    };

    /* ============================
       LOAD DATA (SO ONLY)
    ============================ */
    async function loadData(id) {

        const key = `so_${id}`;
        if (state.cache[key]) {
            state.data = state.cache[key];
            state.id = state.data.order?.id;
            return;
        }

        const url = `/api/sales-orders/${id}/full`;

        const res = await fetch(url);
        if (!res.ok) {
            throw new Error("load_failed");
        }

        const raw = await res.json();

        // 🔥 البيانات الآن كلها في ROOT — ما عاد في details
        state.data = {
            order:          raw.order,
            items:          raw.items,
            files:          raw.files,
            timeline:       raw.timeline,
            delivery:       raw.delivery,
            delivery_lines: raw.delivery_lines,

            return_headers: raw.return_headers,
            return_lines:   raw.return_lines,

            extra:          raw.extra,
            stats:          raw.stats,
            totals:         raw.totals,
            workflow:       raw.workflow,
        };

        // 🔥 أهم سطر — FullView.open يعتمد عليه
        state.id = state.data.order?.id;

        state.cache[key] = state.data;
    }

    /* ============================
       HEADER (SO ONLY)
    ============================ */
    function injectHeader() {

        const header = document.querySelector("#fullview-modal .fv-header");
        if (!header) return;

        const titleEl = header.querySelector(".fv-header-title");
        const subEl   = header.querySelector(".fv-header-subtitle");

        const d = state.data || {};
        const order = d.order || {};

        const title    = `أمر بيع #${order.id}`;
        const subtitle = `${order.customer?.name || "-"} — ${order.warehouse?.name || "-"}`;

        titleEl.textContent = title;
        subEl.textContent   = subtitle;
    }

    /* ============================
       TABS (SO ONLY)
    ============================ */
    function renderTabs() {

        FullView._bindDOM();
        if (!tabsContainer) return;

        const tabs = [
            { id: "overview",  label: "نظرة عامة" },
            { id: "review",    label: "مراجعة" },
            { id: "shipping",  label: "الشحن" },
            { id: "return",    label: "المرتجع" },
            { id: "activity",  label: "النشاط" },
            { id: "files",     label: "الملفات" },
            { id: "relations", label: "العلاقات" },
        ];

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
       CONTENT ROUTER (SO ONLY)
    ============================ */
    function renderContent() {

        FullView._bindDOM();
        if (!content) return;

        const tab = state.activeTab;

        const routes = {
            overview:   typeof renderOverview_so   === "function" ? renderOverview_so   : null,
            review:     typeof renderReview_so     === "function" ? renderReview_so     : null,
            shipping:   typeof renderShipping      === "function" ? renderShipping      : null,
            return:     typeof renderReturnTab_so  === "function" ? renderReturnTab_so  : null,
            activity:   typeof renderActivity_so   === "function" ? renderActivity_so   : null,
            files:      typeof renderFiles_so      === "function" ? renderFiles_so      : null,
            relations:  typeof renderRelations_so  === "function" ? renderRelations_so  : null,
        };

        if (typeof routes[tab] === "function") {
            routes[tab]();
        } else {
            content.innerHTML = `<div class="fv-error">لا يوجد محتوى لهذه التبويبة</div>`;
        }
    }

    /* ============================
       RETURN TAB LOADER (SO)
    ============================ */
    function renderReturnTab_so() {
        if (window.SOReturnRender) {
            window.SOReturnRender();
        } else {
            FullView.content.innerHTML = `<div class="fv-error">ملف مرتجع المبيعات غير محمّل</div>`;
        }
    }

    /* ============================
       REGISTER MODULE HANDLERS (SO ONLY)
    ============================ */

    FullView.register = function(type, handlers) {
        if (type !== "so") return;
        FullView.modules = FullView.modules || {};
        FullView.modules[type] = handlers;
    };

})();