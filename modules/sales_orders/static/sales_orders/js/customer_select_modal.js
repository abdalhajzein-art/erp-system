// ============================================================
//  Customer Select Popup — Internal Modal Version (Final)
// ============================================================

window.CustomerSelectModal = {

    callback: null,
    inputEl: null,
    resultsEl: null,
    debounce: null,
    popup: null,

    open(cb) {
        this.callback = cb;

        this.popup = document.getElementById("customer-select-popup");
        this.popup.classList.remove("hidden");

        this.inputEl = document.getElementById("cust_select_input");
        this.resultsEl = document.getElementById("cust_select_results");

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

            this.select(
                row.dataset.id,
                row.dataset.name,
                row.dataset.phone,
                row.dataset.company
            );
        });
    },

    // ------------------------------------------------------------
    // SEARCH
    // ------------------------------------------------------------
    async search(q) {
        const res = await fetch(`/api/customers?q=${encodeURIComponent(q)}`);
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
        this.resultsEl.innerHTML = items.map(c => `
            <div class="uie-type-row"
                data-id="${c.id}"
                data-name="${this.escape(c.name)}"
                data-phone="${this.escape(c.phone || "")}"
                data-company="${this.escape(c.company || "")}">
                
                <div class="name">${this.escape(c.name)}</div>
                <div class="sub">${this.escape(c.company || "")} — ${this.escape(c.phone || "")}</div>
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
    select(id, name, phone, company) {

        // نرجّع القيمة مباشرة
        if (this.callback) {
            this.callback({ id, name, phone, company });
        }

        this.close();
    }
};