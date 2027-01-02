// ============================================================
//  UIE TYPE SEARCH POPUP — UIE Native Version (Final Polished)
// ============================================================

const UIETypeSearchPopup = {

    container: null,
    input: null,
    list: null,
    callback: null,
    apiUrl: null,

    init(box, onSelect, apiUrl = "/purchase-orders/search-suppliers") {
        this.callback = onSelect;
        this.apiUrl = apiUrl;

        box.innerHTML = `
            <div class="uie-type-search">
                <input type="text" 
                       class="uie-input uie-type-input" 
                       placeholder="ابحث عن مورد بالاسم أو الشركة..." 
                       id="uie_type_search_input"
                       autocomplete="off">

                <div class="uie-type-results" id="uie_type_search_results"></div>
            </div>
        `;

        this.container = box;
        this.input = box.querySelector("#uie_type_search_input");
        this.list = box.querySelector("#uie_type_search_results");

        this.input.addEventListener("input", () => {
            const q = this.input.value.trim();
            this.search(q);
        });

        document.addEventListener("click", (e) => {
            if (!this.container.contains(e.target)) {
                this.list.classList.remove("active");
            }
        });

        this.input.addEventListener("focus", () => {
            if (this.input.value.trim().length >= 2) {
                this.list.classList.add("active");
            }
        });
    },

    async search(query) {
        if (!query || query.length < 2) {
            this.list.innerHTML = `<div class="uie-empty">اكتب حرفين على الأقل للبحث…</div>`;
            this.list.classList.add("active");
            return;
        }

        try {
            const res = await fetch(`${this.apiUrl}?q=${encodeURIComponent(query)}`);
            const data = await res.json();

            this.renderList(data.items || []);

        } catch (err) {
            console.error("Search error:", err);
            this.list.innerHTML = `<div class="uie-error-box"><span class="uie-icon uie-icon-sm" data-icon="alert-triangle"></span> خطأ في الاتصال</div>`;
        }
    },

    renderList(items) {
        this.list.innerHTML = "";
        this.list.classList.add("active");

        if (!items || items.length === 0) {
            this.list.innerHTML = `<div class="uie-empty">لا توجد نتائج تطابق بحثك</div>`;
            return;
        }

        items.forEach(item => {
            if (item.id === 0) {
                this.list.innerHTML = `<div class="uie-empty">${item.name}</div>`;
                return;
            }

            const div = document.createElement("div");
            div.className = "uie-list-item";

            div.innerHTML = `
                <div class="uie-list-title">${item.name}</div>
                ${item.company ? `<div class="uie-list-sub"><span class="uie-icon uie-icon-sm" data-icon="building"></span> ${item.company}</div>` : ""}
            `;

            div.onclick = () => {
                this.input.value = item.name;
                this.list.classList.remove("active");
                if (this.callback) this.callback(item.id);
            };

            this.list.appendChild(div);
        });
    }
};