/* ============================================================
   CUSTOMER FILTERS — CLEAN STRUCTURED VERSION + TYPE POPUP
   (مربوط رسميًا مع UIE Core)
============================================================ */

const CustomerFilters = {

    selectedType: null,

    advanced: {
        date_from: "",
        date_to: "",
        status: "",
        tags: "",
        city: "",
        last_contact: "",
        has_files: ""
    },

    /* ------------------------------------------------------------
       INIT
    ------------------------------------------------------------ */
    init() {
        this.cacheElements();
        this.initTypeSelector();
        this.attachAdvancedFilterEvents();
    },

    /* ------------------------------------------------------------
       CACHE DOM ELEMENTS
    ------------------------------------------------------------ */
    cacheElements() {
        this.typeBox = document.getElementById("filter_type_box");

        this.dateFrom = document.getElementById("filter_date_from");
        this.dateTo = document.getElementById("filter_date_to");

        this.status = document.getElementById("filter_status");
        this.tags = document.getElementById("filter_tags");
        this.city = document.getElementById("filter_city");
        this.lastContact = document.getElementById("filter_last_contact");
        this.hasFiles = document.getElementById("filter_has_files");
    },

    /* ------------------------------------------------------------
       TYPE SELECTOR (SEARCHABLE POPUP)
    ------------------------------------------------------------ */
    initTypeSelector() {
        if (!this.typeBox) return;

        UIETypeSearchPopup.init(
            this.typeBox,
            (typeKey) => this.onTypeSelect(typeKey),
            this.selectedType
        );
    },

    onTypeSelect(typeKey) {
        this.selectedType = typeKey || null;

        listing.filters.types = typeKey ? [typeKey] : [];

        const fields = CustomerDynamicFields.getFieldsForType(typeKey);
        DynamicFilterUI.render(fields);

        // 🔥 Toast صغير عند اختيار النوع
        if (typeKey) {
            const t = CustomerTypes[typeKey];
            UIE.toast.info(`تم اختيار النوع: ${t.label}`);
        }

        this.reloadIfSearchExists();
    },

    /* ------------------------------------------------------------
       DYNAMIC FILTERS UPDATED
    ------------------------------------------------------------ */
    updateDynamicFilters(dynamicObj) {
        listing.filters.dynamic = dynamicObj;
        this.reloadIfSearchExists();
    },

    /* ------------------------------------------------------------
       ADVANCED FILTERS — EVENTS
    ------------------------------------------------------------ */
    attachAdvancedFilterEvents() {

        /* التاريخ */
        document.getElementById("apply_date_filter_btn").onclick = () => {
            this.advanced.date_from = this.dateFrom.value || "";
            this.advanced.date_to = this.dateTo.value || "";
            this.applyAdvancedFilters();
        };

        document.getElementById("clear_date_filter_btn").onclick = () => {
            this.dateFrom.value = "";
            this.dateTo.value = "";
            this.advanced.date_from = "";
            this.advanced.date_to = "";
            this.applyAdvancedFilters();
        };

        /* الحالة */
        document.getElementById("apply_status_filter_btn").onclick = () => {
            this.advanced.status = this.status.value || "";
            this.applyAdvancedFilters();
        };

        document.getElementById("clear_status_filter_btn").onclick = () => {
            this.status.value = "";
            this.advanced.status = "";
            this.applyAdvancedFilters();
        };

        /* الوسوم */
        document.getElementById("apply_tags_filter_btn").onclick = () => {
            this.advanced.tags = this.tags.value.trim();
            this.applyAdvancedFilters();
        };

        document.getElementById("clear_tags_filter_btn").onclick = () => {
            this.tags.value = "";
            this.advanced.tags = "";
            this.applyAdvancedFilters();
        };

        /* المدينة */
        document.getElementById("apply_city_filter_btn").onclick = () => {
            this.advanced.city = this.city.value.trim();
            this.applyAdvancedFilters();
        };

        document.getElementById("clear_city_filter_btn").onclick = () => {
            this.city.value = "";
            this.advanced.city = "";
            this.applyAdvancedFilters();
        };

        /* آخر تواصل */
        document.getElementById("apply_last_contact_filter_btn").onclick = () => {
            this.advanced.last_contact = this.lastContact.value || "";
            this.applyAdvancedFilters();
        };

        document.getElementById("clear_last_contact_filter_btn").onclick = () => {
            this.lastContact.value = "";
            this.advanced.last_contact = "";
            this.applyAdvancedFilters();
        };

        /* الملفات */
        document.getElementById("apply_files_filter_btn").onclick = () => {
            this.advanced.has_files = this.hasFiles.value || "";
            this.applyAdvancedFilters();
        };

        document.getElementById("clear_files_filter_btn").onclick = () => {
            this.hasFiles.value = "";
            this.advanced.has_files = "";
            this.applyAdvancedFilters();
        };

        /* مسح فلاتر النوع */
        const clearType = document.getElementById("clear_type_filters_btn");
        if (clearType) {
            clearType.onclick = () => {
                this.selectedType = null;
                listing.filters.types = [];
                listing.filters.dynamic = {};

                DynamicFilterUI.clear();
                this.initTypeSelector();

                UIE.toast.info("تم مسح نوع العميل");

                this.reloadIfSearchExists();
            };
        }
    },

    /* ------------------------------------------------------------
       APPLY ADVANCED FILTERS
    ------------------------------------------------------------ */
    applyAdvancedFilters() {
        listing.filters.advanced = { ...this.advanced };
        this.reloadIfSearchExists();
    },

    /* ------------------------------------------------------------
       RELOAD ONLY IF SEARCH EXISTS
    ------------------------------------------------------------ */
    reloadIfSearchExists() {
        const q = (listing.filters.search || "").trim();
        if (q !== "") {
            listing.load();

            // 🔥 إذا ما في نتائج → Toast
            setTimeout(() => {
                if (listing.items.length === 0) {
                    UIE.toast.warning("لا توجد نتائج مطابقة للفلاتر");
                }
            }, 200);
        }
    }
};

/* ============================================================
   SEARCHABLE TYPE POPUP — ENGINE
============================================================ */

const UIETypeSearchPopup = {

    init(container, onSelect, selectedType = null) {
        this.onSelect = onSelect;
        this.selectedType = selectedType;

        const label = selectedType && CustomerTypes[selectedType]
            ? CustomerTypes[selectedType].label
            : "اختر نوع العميل…";

        container.innerHTML = `
            <div class="uie-type-selector">
                <button type="button" id="uie-type-trigger" class="uie-input uie-type-trigger">
                    ${label}
                </button>

                <div id="uie-type-popup" class="uie-type-popup hidden">
                    <input 
                        type="text" 
                        id="uie-type-search" 
                        class="uie-input uie-type-search" 
                        placeholder="ابحث عن نوع العميل…"
                    >
                    <div id="uie-type-results" class="uie-type-results"></div>
                </div>
            </div>
        `;

        this.trigger = container.querySelector("#uie-type-trigger");
        this.popup = container.querySelector("#uie-type-popup");
        this.search = container.querySelector("#uie-type-search");
        this.results = container.querySelector("#uie-type-results");

        this.bindEvents();
        this.renderList("");
    },

    bindEvents() {
        this.trigger.onclick = () => this.togglePopup();

        this.search.oninput = () => {
            this.renderList(this.search.value.trim());
        };

        document.addEventListener("click", (e) => {
            if (!this.popup) return;
            if (!this.popup.contains(e.target) && !this.trigger.contains(e.target)) {
                this.close();
            }
        });
    },

    togglePopup() {
        if (!this.popup) return;

        // 🔥 إغلاق أي dropdown مفتوح من UIE Core
        UIE.closeAllDropdowns?.();

        this.popup.classList.toggle("hidden");

        if (!this.popup.classList.contains("hidden")) {
            this.search.value = "";
            this.renderList("");
            this.search.focus();
        }
    },

    close() {
        if (!this.popup) return;
        this.popup.classList.add("hidden");
    },

    renderList(query) {
        const groups = UIETypes.groupBySector();
        this.results.innerHTML = "";

        Object.entries(groups).forEach(([group, types]) => {
            const filtered = types.filter(t => {
                const q = query.toLowerCase();
                return (
                    t.label.toLowerCase().includes(q) ||
                    (t.key && t.key.toLowerCase().includes(q))
                );
            });

            if (filtered.length === 0) return;

            const title = document.createElement("div");
            title.className = "uie-type-group-title";
            title.textContent = UIETypes.getGroupLabel(group);
            this.results.appendChild(title);

            filtered.forEach(t => {
                const item = document.createElement("div");
                item.className = "uie-type-option";
                if (t.key === this.selectedType) item.classList.add("selected");

                item.innerHTML = `
                    <span class="icon">${t.icon}</span>
                    <span>${t.label}</span>
                `;

                item.onclick = () => {
                    this.selectedType = t.key;
                    this.onSelect(t.key);
                    this.trigger.textContent = t.label;
                    this.close();
                };

                this.results.appendChild(item);
            });
        });
    }
};