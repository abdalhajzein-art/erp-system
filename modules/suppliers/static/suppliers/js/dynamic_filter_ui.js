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
            const data = await res.json();

            if (!data.ok) return;

            let fields = data.fields || [];

            /* ------------------------------------------------------------
               FIX 1: IGNORE FIELDS WITHOUT VALID NAME
            ------------------------------------------------------------ */
            fields = fields.filter(f => {
                if (!f.name || typeof f.name !== "string" || f.name.trim() === "") {
                    console.warn("⚠️ Ignored field with invalid name:", f);
                    return false;
                }
                return true;
            });

            /* ------------------------------------------------------------
               FIX 2: BASIC FILTERS + SELECT FILTERS
               (based on actual UI-Profile fields)
            ------------------------------------------------------------ */
            const allowedBasic = [
                "sub_sector",       // التخصص اللوجستي
                "active_status",    // الحالة
                "payment_terms",    // شروط الدفع
                "currency",         // العملة
                "risk_level"        // مستوى المخاطر
            ];

            fields = fields.filter(f => {

                // 1) الحقول الأساسية الثابتة
                if (allowedBasic.includes(f.name)) return true;

                // 2) الحقول الديناميكية من نوع select فقط
                if (f.type === "select") return true;

                return false;
            });

            this.render(fields);

        } catch (err) {
            console.error("UI Profile load error:", err);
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
        suppliersListing.filters.dynamic = {};

        fields.forEach(f => {

            // زر في الشريط
            const btn = document.createElement("button");
            btn.className = "uie-btn light filter-btn";
            btn.dataset.filter = f.name;
            btn.textContent = f.label_ar || f.label;
            bar.appendChild(btn);

            // Panel خاص بالحقل
            const panel = document.createElement("div");
            panel.className = "dynamic-filter-panel";
            panel.id = `panel_${f.name}`;

            let inputHTML = "";

            if (f.type === "select" && f.options) {
                inputHTML = `
                    <label>${f.label_ar || f.label}</label>
                    <select id="dyn_${f.name}" data-field="${f.name}" class="uie-input dynamic-filter">
                        <option value="">الكل</option>
                        ${f.options.map(o => `
                            <option value="${o.value || o}">
                                ${o.label_ar || o.label || o}
                            </option>
                        `).join("")}
                    </select>
                `;
            } else {
                inputHTML = `
                    <label>${f.label_ar || f.label}</label>
                    <input type="text" id="dyn_${f.name}" data-field="${f.name}" class="uie-input dynamic-filter" placeholder="${f.label_ar || f.label}…">
                `;
            }

            panel.innerHTML = `
                <div class="filter-panel-row">${inputHTML}</div>
                <div class="filter-panel-actions">
                    <button class="uie-btn light clear-btn" data-field="${f.name}">مسح</button>
                </div>
            `;

            panels.appendChild(panel);

            // زر يفتح بانيلو ويغلق الباقي
            btn.addEventListener("click", () => {
                document.querySelectorAll(".dynamic-filter-panel").forEach(p => p.classList.remove("open"));
                panel.classList.add("open");
            });
        });

        this.attachEvents();
    },

    /* ------------------------------------------------------------
       EVENTS
    ------------------------------------------------------------ */
    attachEvents() {
        document.querySelectorAll(".dynamic-filter").forEach(input => {
            input.addEventListener("input", () => {
                const field = input.dataset.field;
                const value = input.value.trim();
                suppliersListing.filters.dynamic[`dyn_${field}`] = value;
                suppliersListing.load();
            });
        });

        document.querySelectorAll(".clear-btn").forEach(btn => {
            btn.addEventListener("click", () => {
                const field = btn.dataset.field;
                const input = document.querySelector(`#dyn_${field}`);
                if (input) input.value = "";
                suppliersListing.filters.dynamic[`dyn_${field}`] = "";
                suppliersListing.load();
            });
        });
    }
};

/* ============================================================
   INIT ON PAGE LOAD
============================================================ */
document.addEventListener("DOMContentLoaded", () => {
    DynamicFilterUI.init();
});