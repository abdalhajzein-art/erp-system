console.log("CORE JS LOADED — PURCHASE ORDERS ACTIVE");

// -----------------------------
//  HELPERS
// -----------------------------
function setSearchActive(status) {
    console.log(">>> Search UI Status:", status ? "Active" : "Inactive");
    const searchEl = document.getElementById("po_search");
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
const POListing = {

    init() {
        console.log("POListing: Initializing...");
        this.listEl = document.getElementById("po_list");
        this.searchEl = document.getElementById("po_search");

        this.currentOpen = null;
        this.debounceTimer = null;
        this.resettingSearch = false; // ← NEW FLAG

        if (!this.listEl) {
            console.error("POListing: #po_list not found!");
            return;
        }

        this.renderEmptyState();
        this.bindSearch();
        this.bindFilters();

        this.orchestrate();

        console.log("POListing: Ready and Listening.");
    },

    isMobile() {
        return window.innerWidth <= 700;
    },

    // =============================
    //  FIXED SEARCH BEHAVIOR
    // =============================
    bindSearch() {
        if (!this.searchEl) return;

        this.searchEl.addEventListener("input", () => {
            clearTimeout(this.debounceTimer);
            const q = this.searchEl.value.trim();

            // 🔥 FIXED: When search is cleared → reset UI + reload list
            if (q.length === 0) {
                setSearchActive(false);

                // Clear filters
                document.querySelectorAll(".filter-panel select, .filter-panel input")
                    .forEach(el => el.value = "");

                if (window.closeAllFilterPanels) window.closeAllFilterPanels();

                // 🔥 Activate reset mode
                this.resettingSearch = true;

                // 🔥 Immediately show "Start Searching"
                this.renderEmptyState();

                // 🔥 Then load default list
                this.loadList();
                return;
            }

            setSearchActive(true);

            this.debounceTimer = setTimeout(() => {
                console.log("POListing: Triggering search for:", q);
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
            supplier: document.getElementById("filter_supplier")?.value || "",
            warehouse: document.getElementById("filter_warehouse")?.value || "",
            status: document.getElementById("filter_status")?.value || "",
            date_from: document.getElementById("filter_date_from")?.value || "",
            date_to: document.getElementById("filter_date_to")?.value || "",
        };
    },

    async loadList() {
        const params = new URLSearchParams(this.getFilters());
        const targetUrl = `/api/purchase-orders?${params.toString()}`;

        // 🔥 Only show loading if NOT resetting search
        if (!this.resettingSearch) {
            this.renderLoadingState();
        }

        try {
            const res = await fetch(targetUrl);
            const data = await res.json();

            if (!data.ok) {
                this.renderErrorState("⚠️ خطأ في البيانات");
                return;
            }

            const safe = data || {};

            const groups = {
                suppliers: safe.suppliers || [],
                purchase_orders: safe.purchase_orders || safe.orders || [],
                items: safe.items || [],
                warehouses: safe.warehouses || []
            };

            const hasResults =
                groups.suppliers.length +
                groups.purchase_orders.length +
                groups.items.length +
                groups.warehouses.length;

            // 🔥 FIX: If resetting search → DO NOT show "No Results"
            if (!hasResults) {
                if (this.resettingSearch) {
                    return; // Wait silently for next load
                }
                this.renderNoResults();
                return;
            }

            if (this.renderList) {
                this.renderList(groups);
            }

            // 🔥 Reset mode is done
            this.resettingSearch = false;

            this.orchestrate();

        } catch (err) {
            console.error("POListing: API Fetch Error:", err);
            this.renderErrorState("⚠️ لم يتم الاتصال بالخادم");
        }
    },

    orchestrate() {
        if (this.attachGroupCardEvents) this.attachGroupCardEvents();
        if (this.attachRowEvents) this.attachRowEvents();
        if (this.attachActionButtons) this.attachActionButtons();
    },

    attachRowEvents() {
        if (this.rowEventsBound) return;
        this.rowEventsBound = true;

        document.addEventListener("click", (e) => {

            if (e.target.closest("#fullview-modal")) return;
            if (e.target.closest(".po-expand")) return;
            if (e.target.closest(".po-action-btn")) return;

            const row = e.target.closest(".po-row");
            if (!row) return;

            const { type, id } = row.dataset;
            if (!type || !id) return;

            this.toggleRow(type, id);
        });
    },

    renderEmptyState() {
        this.listEl.innerHTML = `
            <div class="uie-empty">
                <div class="uie-empty-icon">🧾</div>
                <div class="uie-empty-title">ابدأ بالبحث</div>
                <div class="uie-empty-text">اكتب اسم مورد، صنف، مستودع، أو رقم أمر شراء.</div>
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

    renderList(groups) {
        let html = "";

        if (groups.suppliers.length && this.renderSuppliers) {
            html += this.renderSuppliers(groups.suppliers);
        }

        if (groups.purchase_orders.length && this.renderPurchaseOrders) {
            html += this.renderPurchaseOrders(groups.purchase_orders);
        }

        if (groups.items.length) {
            html += this.renderItems(groups.items);
        }

        if (groups.warehouses.length && this.renderWarehouses) {
            html += this.renderWarehouses(groups.warehouses);
        }

        this.listEl.innerHTML = html;
    },

    renderItems(items) {
        if (!items.length) return "";

        let html = `
            <div class="group-block">
                <div class="group-title">📦 الأصناف (${items.length})</div>
                <div class="group-list">
        `;

        items.forEach(it => {
            html += `
                <div class="po-row" data-type="item" data-id="${it.id}">
                    <div class="po-main">
                        <div class="po-line1">
                            <span class="po-id-tag">${it.name || "صنف بدون اسم"}</span>
                            ${it.code ? `<span class="po-badge">${it.code}</span>` : ""}
                        </div>
                        <div class="po-line2">
                            <span>الطلبات المرتبطة: ${it.orders?.length || 0}</span>
                        </div>
                    </div>
                </div>
                <div class="po-expand" id="po_expand_item_${it.id}"></div>
            `;
        });

        html += `
                </div>
            </div>
        `;

        return html;
    }
};

window.POListing = POListing;