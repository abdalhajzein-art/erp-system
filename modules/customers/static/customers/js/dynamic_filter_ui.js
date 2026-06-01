/* ============================================================
   UIE DYNAMIC FILTER ENGINE — CALM PRO FINAL VERSION (FULL)
============================================================ */

const DynamicFilterUI = {

    render(fields) {
        const box = document.getElementById("dynamic_filters");
        if (!box) return;

        // تفريغ الفلاتر السابقة
        box.innerHTML = "";
        listing.filters.dynamic = {};

        // إذا ما في حقول ديناميكية → خروج
        if (!fields || fields.length === 0) return;

        // رسم الحقول
        fields.forEach(f => {
            const div = document.createElement("div");
            div.className = "dynamic-filter-box";

            div.innerHTML = `
                <label class="uie-filter-label">${f.label}</label>
                <input 
                    type="text"
                    data-field="${f.key}"
                    class="uie-input dynamic-filter"
                    placeholder="${f.label}…"
                >
            `;

            box.appendChild(div);
        });

        this.attachEvents();
        this.restoreDynamicValues();
    },

    /* ------------------------------------------------------------
       EVENTS
    ------------------------------------------------------------ */
    attachEvents() {
        document.querySelectorAll(".dynamic-filter").forEach(input => {
            input.addEventListener("input", () => {

                const field = input.dataset.field;
                const value = input.value.trim();

                // حفظ القيمة
                listing.filters.dynamic[field] = value;

                // لا تحميل بدون بحث
                const q = (listing.filters.search || "").trim();
                if (q === "") {
                    listing.items = [];
                    listing.render();
                    return;
                }

                // تحميل النتائج بعد تغيير الفلتر
                listing.load();
            });
        });
    },

    /* ------------------------------------------------------------
       RESTORE VALUES
    ------------------------------------------------------------ */
    restoreDynamicValues() {
        const saved = listing.filters.dynamic || {};

        Object.entries(saved).forEach(([key, value]) => {
            const input = document.querySelector(`[data-field="${key}"]`);
            if (input) input.value = value;
        });
    },

    /* ------------------------------------------------------------
       CLEAR FILTERS
    ------------------------------------------------------------ */
    clear() {
        const box = document.getElementById("dynamic_filters");
        if (box) box.innerHTML = "";

        listing.filters.dynamic = {};
    }
};