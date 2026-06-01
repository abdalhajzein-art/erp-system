// ============================================================
//  Warehouse Select Popup — SALES VERSION (Internal Modal)
// ============================================================

window.WarehouseSelectModal = {

    callback: null,
    inputEl: null,
    resultsEl: null,
    debounce: null,
    popup: null,

    open(cb) {
        this.callback = cb;

        this.popup = document.getElementById("warehouse-select-popup");
        this.popup.classList.remove("hidden");

        this.inputEl = document.getElementById("wh_select_input");
        this.resultsEl = document.getElementById("wh_select_results");

        this.inputEl.value = "";
        this.resultsEl.innerHTML = "";

        this.init();
        this.inputEl.focus();
    },

    close() {
        if (this.popup) {
            this.popup.classList.add("hidden");
        }
    },

    // ------------------------------------------------------------
    // INIT
    // ------------------------------------------------------------
    init() {
        this.inputEl.addEventListener("input", () => {
            clearTimeout(this.debounce);
            const q = this.inputEl.value.trim();

            if (q.length < 1) {
                this.resultsEl.innerHTML = "";
                return;
            }

            this.debounce = setTimeout(() => this.search(q), 250);
        });

        // Delegation
        this.resultsEl.addEventListener("click", (e) => {
            const row = e.target.closest(".uie-type-row");
            if (!row) return;

            this.select({
                id: row.dataset.id,
                name: row.dataset.name,
                code: row.dataset.code,
                type: row.dataset.type,
                location: row.dataset.location
            });
        });
    },

    // ------------------------------------------------------------
    // SEARCH
    // ------------------------------------------------------------
    async search(q) {
        const res = await fetch(`/api/warehouses/search?q=${encodeURIComponent(q)}`);
        const data = await res.json();

        if (!data.ok || !data.items) {
            this.resultsEl.innerHTML = `<div class="uie-empty">لا توجد نتائج</div>`;
            return;
        }

        this.renderResults(data.items);
    },

    // ------------------------------------------------------------
    // RENDER RESULTS
    // ------------------------------------------------------------
    renderResults(items) {
        this.resultsEl.innerHTML = items.map(w => `
            <div class="uie-type-row"
                data-id="${w.id}"
                data-name="${this.escape(w.name)}"
                data-code="${this.escape(w.code || "")}"
                data-type="${this.escape(w.type || "")}"
                data-location="${this.escape(w.location || "")}">
                
                <div class="name">${this.escape(w.name)}</div>
                <div class="sub">
                    ${this.escape(w.code || "")} — 
                    ${this.escape(w.type || "")} — 
                    ${this.escape(w.location || "")}
                </div>
            </div>
        `).join("");
    },

    // ------------------------------------------------------------
    // ESCAPE
    // ------------------------------------------------------------
    escape(str) {
        return String(str)
            .replace(/&/g, "&amp;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#39;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;");
    },

    // ------------------------------------------------------------
    // SELECT
    // ------------------------------------------------------------
    select(warehouse) {
        this.callback?.(warehouse);
        this.close();
    }
};