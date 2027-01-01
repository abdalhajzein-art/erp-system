/* ============================================================
   UIE DYNAMIC FILTER ENGINE — AUTO BUTTONS + PANELS
============================================================ */

const DynamicFilterUI = {

    /* ------------------------------------------------------------
       LOAD PROFILE FROM API
    ------------------------------------------------------------ */
    async init() {
        try {
            const res = await fetch("/suppliers/api/ui-profile");
            if (!res.ok) throw new Error(`UI profile request failed (${res.status})`);
            const data = await res.json();

            if (!data.ok) throw new Error(data.msg || "Supplier UI profile was unavailable");
            this.render(Array.isArray(data.fields) ? data.fields : []);

        } catch (err) {
            console.error("Supplier UI profile load failed:", err);
            this.render([]);
        }
    },

    /* ------------------------------------------------------------
       RENDER BUTTONS + PANELS
    ------------------------------------------------------------ */
    render(fields) {
        const bar = document.querySelector(".uie-filter-bar");
        const panels = document.getElementById("filter_panels_container");

        if (!bar || !panels) return;

        bar.innerHTML = "";
        panels.innerHTML = "";
        suppliersListing.filters = suppliersListing.filters || { search: "", dynamic: {}, fixed: {} };
        suppliersListing.filters.dynamic = {};
        suppliersListing.filters.fixed = {};

        const staticFilters = [
            { key: "status", label: "الحالة", type: "select", options: [
                { value: "active", label: "نشط" }, { value: "inactive", label: "غير نشط" }
            ] },
            { key: "grade", label: "التصنيف", type: "select", options: [
                { value: "a", label: "A" }, { value: "b", label: "B" }, { value: "c", label: "C" }
            ] },
            { key: "tags", label: "الوسوم", type: "text" },
            { key: "date_from", label: "من تاريخ الإنشاء", type: "date" },
            { key: "date_to", label: "إلى تاريخ الإنشاء", type: "date" }
        ];
        const supportedTypes = new Set([
            "text", "string", "textarea", "longtext", "number", "int", "integer", "float",
            "date", "datetime", "select", "choice", "dropdown"
        ]);
        const fixedKeys = new Set(staticFilters.map(filter => filter.key));
        const dynamicFilters = fields.filter(field =>
            field && typeof field.name === "string" &&
            field.name.trim() !== "" &&
            !fixedKeys.has(field.name) &&
            supportedTypes.has((field.type || "text").toLowerCase())
        );

        staticFilters.forEach(filter => this.renderFilter(bar, panels, filter, false));
        dynamicFilters.forEach(field => {
            const rawType = (field.type || "text").toLowerCase();
            const type = {
                string: "text",
                longtext: "textarea",
                int: "number",
                integer: "number",
                float: "number",
                choice: "select",
                dropdown: "select"
            }[rawType] || rawType;
            const options = Array.isArray(field.options) ? field.options : [];
            this.renderFilter(bar, panels, {
                key: field.name,
                label: field.label_ar || field.label || field.name,
                type: type === "select" && !options.length ? "text" : type,
                options
            }, true);
        });

        if (!dynamicFilters.length) {
            const note = document.createElement("span");
            note.className = "supplier-filter-note";
            note.textContent = "لا توجد حقول قطاع إضافية قابلة للفلترة.";
            bar.appendChild(note);
        }

        const clearButton = document.createElement("button");
        clearButton.type = "button";
        clearButton.className = "uie-btn light filter-clear-all";
        clearButton.textContent = "مسح الفلاتر";
        clearButton.addEventListener("click", () => {
            bar.querySelectorAll("input, select").forEach(input => { input.value = ""; });
            suppliersListing.filters.dynamic = {};
            suppliersListing.filters.fixed = {};
            this.syncButtons();
            suppliersListing.load();
        });
        bar.appendChild(clearButton);

        this.attachEvents();
    },

    renderFilter(bar, panels, filter, dynamic) {
        const button = document.createElement("button");
        button.type = "button";
        button.className = "uie-btn light filter-btn";
        button.dataset.filter = filter.key;
        button.setAttribute("aria-expanded", "false");
        button.setAttribute("aria-controls", `panel_${filter.key}`);
        button.textContent = filter.label;
        bar.appendChild(button);

        const panel = document.createElement("div");
        panel.className = "dynamic-filter-panel";
        panel.id = `panel_${filter.key}`;

        const label = document.createElement("label");
        label.textContent = filter.label;
        panel.appendChild(label);

        const input = filter.type === "select"
            ? document.createElement("select")
            : document.createElement("input");
        input.className = "uie-input dynamic-filter";
        input.dataset.field = filter.key;
        input.dataset.dynamic = String(dynamic);
        input.id = `${dynamic ? "dyn" : "fixed"}_${filter.key}`;
        if (input instanceof HTMLInputElement) {
            input.type = ["date", "datetime"].includes(filter.type) ? "date"
                : filter.type === "number" ? "number" : "search";
            input.placeholder = `تصفية حسب ${filter.label}`;
        } else {
            const all = document.createElement("option");
            all.value = "";
            all.textContent = "الكل";
            input.appendChild(all);
            filter.options.forEach(option => {
                const item = document.createElement("option");
                item.value = typeof option === "object" ? option.value : option;
                item.textContent = typeof option === "object"
                    ? option.label_ar || option.label || option.value
                    : option;
                input.appendChild(item);
            });
        }
        panel.appendChild(input);

        const clear = document.createElement("button");
        clear.type = "button";
        clear.className = "uie-btn light clear-btn";
        clear.textContent = "مسح";
        clear.addEventListener("click", () => {
            input.value = "";
            this.setFilterValue(input);
            suppliersListing.load();
        });
        panel.appendChild(clear);
        panels.appendChild(panel);

        button.addEventListener("click", () => {
            const wasOpen = panel.classList.contains("open");
            panels.querySelectorAll(".dynamic-filter-panel").forEach(item => item.classList.remove("open"));
            bar.querySelectorAll(".filter-btn").forEach(item => item.setAttribute("aria-expanded", "false"));
            if (!wasOpen) {
                panel.classList.add("open");
                button.setAttribute("aria-expanded", "true");
                input.focus();
            }
        });
    },

    /* ------------------------------------------------------------
       EVENTS
    ------------------------------------------------------------ */
    attachEvents() {
        document.querySelectorAll(".dynamic-filter").forEach(input => {
            input.addEventListener(input.tagName === "SELECT" || input.type === "date" ? "change" : "input", () => {
                this.setFilterValue(input);
                suppliersListing.load();
            });
        });
        this.syncButtons();
    },

    setFilterValue(input) {
        const key = input.dataset.field;
        const value = input.value.trim();
        const filters = input.dataset.dynamic === "true"
            ? suppliersListing.filters.dynamic
            : suppliersListing.filters.fixed;
        if (value) filters[key] = value;
        else delete filters[key];
        this.syncButtons();
    },

    syncButtons() {
        document.querySelectorAll(".uie-filter-bar .filter-btn").forEach(button => {
            const key = button.dataset.filter;
            const hasValue = Object.hasOwn(suppliersListing.filters.fixed || {}, key) ||
                Object.hasOwn(suppliersListing.filters.dynamic || {}, key);
            button.classList.toggle("has-value", hasValue);
        });
    }
};

/* ============================================================
   INIT ON PAGE LOAD
============================================================ */
document.addEventListener("DOMContentLoaded", () => {
    DynamicFilterUI.init();
});