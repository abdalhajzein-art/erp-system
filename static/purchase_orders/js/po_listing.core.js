//  PURCHASE ORDERS LISTING — ABD UI SMART CARD (FULL WIDTH, MODE 2)
// =============================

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

const POListing = {
    init() {
        this.listEl = document.getElementById("po_list");
        this.searchEl = document.getElementById("po_search");
        this.currentOpen = null;
        this.debounceTimer = null;

        this.suppliersMap = {};
        this.posMap = {};
        this.itemsMap = {};
        this.warehousesMap = {};

        if (!this.listEl) return;

        this.renderEmptyState();

        if (this.searchEl) {
            this.searchEl.addEventListener("input", () => {
                clearTimeout(this.debounceTimer);

                const q = this.searchEl.value.trim();
                if (q.length === 0) {
                    this.renderEmptyState();
                    return;
                }

                this.debounceTimer = setTimeout(() => {
                    this.loadList();
                }, 300);
            });
        }

        const filterButtons = document.querySelectorAll(".filter-panel-actions button");
        filterButtons.forEach(btn => {
            btn.addEventListener("click", () => this.loadList());
        });
    },

    isMobile() {
        return window.innerWidth <= 700;
    },

    getFilters() {
        return {
            q: this.searchEl ? this.searchEl.value.trim() : "",
            supplier: document.getElementById("filter_supplier")?.value || "",
            warehouse: document.getElementById("filter_warehouse")?.value || "",
            status: document.getElementById("filter_status")?.value || "",
            date_from: document.getElementById("filter_date_from")?.value || "",
            date_to: document.getElementById("filter_date_to")?.value || "",
            total_min: document.getElementById("filter_total_min")?.value || "",
            total_max: document.getElementById("filter_total_max")?.value || "",
            has_files: document.getElementById("filter_has_files")?.value || ""
        };
    },

    async loadList() {
        const params = new URLSearchParams(this.getFilters());
        this.renderLoadingState();

        try {
            const res = await fetch(`/purchase-orders/api/list?${params.toString()}`);
            const data = await res.json();

            if (!data || !data.items) {
                this.renderErrorState("⚠️ خطأ في البيانات");
                return;
            }

            this.renderList(data.items);

        } catch (err) {
            console.error(err);
            this.renderErrorState("⚠️ لم يتم الاتصال بالخادم");
        }
    },

    renderEmptyState() {
        this.listEl.innerHTML = `
            <div class="uie-empty">
                <div class="uie-empty-icon">📦</div>
                <div class="uie-empty-title">ابدأ بالبحث عن أمر شراء أو مورد أو صنف أو مستودع</div>
                <div class="uie-empty-text">اكتب اسم المورد، رقم أمر الشراء، اسم الصنف، أو اسم المستودع.</div>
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
};