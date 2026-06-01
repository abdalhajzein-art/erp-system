console.log("CORE JS LOADED — FIX ACTIVE");

// -----------------------------
//  HELPERS
// -----------------------------
function setSearchActive(status) {
    console.log(">>> Search UI Status:", status ? "Active" : "Inactive");
    const searchEl = document.getElementById("so_search");
    if (searchEl) {
        if (status) searchEl.classList.add("active");
        else searchEl.classList.remove("active");
    }
}

const arabicMonths = [
    "كانون الثاني", "شباط", "آذار", "نيسان", "أيار", "حزيران",
    "تموز", "آب", "أيلول", "تشرين الأول", "تشرين الثاني", "كانون الأول"
];

function formatArabicDate(dateStr) {
    if (!dateStr) return "-";
    const d = new Date(dateStr);
    if (isNaN(d.getTime())) return "-";
    return `${d.getDate()} ${arabicMonths[d.getMonth()]} ${d.getFullYear()}`;
}

// -----------------------------
//  MAIN LISTING ENGINE
// -----------------------------
const SOListing = {

    init() {
        console.log("SOListing: Initializing...");
        this.listEl = document.getElementById("so_list");
        this.searchEl = document.getElementById("so_search");

        this.currentOpen = null;
        this.debounceTimer = null;

        if (!this.listEl) {
            console.error("SOListing: #so_list not found!");
            return;
        }

        this.renderEmptyState();
        this.bindSearch();
        this.bindFilters();

        // 🔥 أهم سطر — بدونه ما في أي أحداث تشتغل
        this.orchestrate();

        console.log("SOListing: Ready and Listening.");
    },

    isMobile() {
        return window.innerWidth <= 700;
    },

    bindSearch() {
        if (!this.searchEl) return;

        this.searchEl.addEventListener("input", () => {
            clearTimeout(this.debounceTimer);
            const q = this.searchEl.value.trim();

            if (q.length === 0) {
                setSearchActive(false);

                document.querySelectorAll(".filter-panel select, .filter-panel input")
                    .forEach(el => el.value = "");

                if (window.closeAllFilterPanels) window.closeAllFilterPanels();

                this.listEl.innerHTML = "";
                this.renderEmptyState();
                return;
            }

            setSearchActive(true);

            this.debounceTimer = setTimeout(() => {
                console.log("SOListing: Triggering search for:", q);
                this.loadList();
            }, 300);
        });
    },

    bindFilters() {
        const filterInputs = document.querySelectorAll(".filter-panel select, .filter-panel input");
        filterInputs.forEach(el => {
            el.addEventListener("change", () => {
                setSearchActive(true);
                this.loadList();
            });
        });

        const filterButtons = document.querySelectorAll(".filter-panel-actions button");
        filterButtons.forEach(btn => {
            btn.addEventListener("click", () => {
                setSearchActive(true);
                this.loadList();
            });
        });
    },

    getFilters() {
        return {
            q: this.searchEl ? this.searchEl.value.trim() : "",
            customer: document.getElementById("filter_customer")?.value || "",
            warehouse: document.getElementById("filter_warehouse")?.value || "",
            status: document.getElementById("filter_status")?.value || "",
            date_from: document.getElementById("filter_date_from")?.value || "",
            date_to: document.getElementById("filter_date_to")?.value || "",
        };
    },

    async loadList() {
        const params = new URLSearchParams(this.getFilters());
        const targetUrl = `/sales-orders/api/sales-orders/search?${params.toString()}`;
        
        this.renderLoadingState();

        try {
            const res = await fetch(targetUrl);
            const data = await res.json();

            if (!data.ok) {
                this.renderErrorState("⚠️ خطأ في البيانات");
                return;
            }

            const raw = data.items;
            const safe = (raw && typeof raw === "object" && !Array.isArray(raw)) ? raw : {};

            const groups = {
                customers: safe.customers || [],
                sales_orders: safe.sales_orders || [],
                items: safe.items || [],
                warehouses: safe.warehouses || []
            };

            const hasResults =
                groups.customers.length +
                groups.sales_orders.length +
                groups.items.length +
                groups.warehouses.length;

            if (!hasResults) {
                this.renderNoResults();
                return;
            }

            if (this.renderList) {
                this.renderList(groups);
            }

            this.orchestrate();

        } catch (err) {
            console.error("SOListing: API Fetch Error:", err);
            this.renderErrorState("⚠️ لم يتم الاتصال بالخادم");
        }
    },

    // -----------------------------
    //  ORCHESTRATION
    // -----------------------------
    orchestrate() {
        if (this.attachGroupCardEvents) this.attachGroupCardEvents();
        if (this.attachRowEvents) this.attachRowEvents();
        if (this.attachActionButtons) this.attachActionButtons();
    },

    // -----------------------------
    //  ROW CLICK HANDLER — FULLVIEW
    // -----------------------------
    attachRowEvents() {

        if (this.rowEventsBound) return;
        this.rowEventsBound = true;

        document.addEventListener("click", (e) => {

            // تجاهل الضغط على أزرار الأكشن فقط
            if (e.target.closest(".so-action-btn")) return;

            const row = e.target.closest(".so-row");
            if (!row) return;

            const { type, id } = row.dataset;
            if (!type || !id) return;

            // 🔥 فتح FullView مباشرة
            FullView.open(type, id);
        });
    },

    // -----------------------------
    //  EMPTY / LOADING / ERROR STATES
    // -----------------------------
    renderEmptyState() {
        this.listEl.innerHTML = `
            <div class="uie-empty">
                <div class="uie-empty-icon">🧾</div>
                <div class="uie-empty-title">ابدأ بالبحث</div>
                <div class="uie-empty-text">اكتب اسم عميل، صنف، مستودع، أو رقم أمر بيع.</div>
            </div>
        `;
    },

    renderLoadingState() {
        this.listEl.innerHTML = `
            <div class="uie-loading">
                <div class="spinner"></div>
                <div class="uie-loading-text">جاري جلب النتائج...</div>
            </div>
        `;
    },

    renderErrorState(msg) {
        this.listEl.innerHTML = `<div class="uie-error-box">${msg}</div>`;
    },

    renderNoResults() {
        this.listEl.innerHTML = `
            <div class="uie-empty">
                <div class="uie-empty-icon">🔍</div>
                <div class="uie-empty-title">لا توجد نتائج</div>
                <div class="uie-empty-text">جرّب تعديل كلمات البحث أو الفلاتر.</div>
            </div>
        `;
    },

    // -----------------------------
    //  MAIN RENDERER
    // -----------------------------
    renderList(groups) {
        let html = "";

        if (groups.customers.length && this.renderCustomers) {
            html += this.renderCustomers(groups.customers);
        }

        if (groups.sales_orders.length && this.renderSalesOrders) {
            html += this.renderSalesOrders(groups.sales_orders);
        }

        if (groups.items.length) {
            html += this.renderItems(groups.items);
        }

        if (groups.warehouses.length && this.renderWarehouses) {
            html += this.renderWarehouses(groups.warehouses);
        }

        this.listEl.innerHTML = html;
    },

    // -----------------------------
    //  ITEMS GROUP RENDERER
    // -----------------------------
    renderItems(items) {
        if (!items.length) return "";

        let html = `
            <div class="group-block">
                <div class="group-title">📦 الأصناف (${items.length})</div>
                <div class="group-list">
        `;

        items.forEach(it => {
            html += `
                <div class="so-row" data-type="item" data-id="${it.id}">
                    <div class="so-main">
                        <div class="so-line1">
                            <span class="so-id-tag">${it.name || "صنف بدون اسم"}</span>
                            ${it.code ? `<span class="so-badge">${it.code}</span>` : ""}
                        </div>
                        <div class="so-line2">
                            <span>الطلبات المرتبطة: ${it.orders?.length || 0}</span>
                        </div>
                    </div>
                </div>
                <div class="so-expand" id="so_expand_item_${it.id}"></div>
            `;
        });

        html += `
                </div>
            </div>
        `;

        return html;
    }
};

window.SOListing = SOListing;