/* ============================================================
   CUSTOMER FILTERS — FINAL CLEAN VERSION (TypeSelector Edition)
   متوافق 100% مع UIE Core + Listing + Dynamic Fields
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
        this.bindPanels();
        this.attachAdvancedFilterEvents();
        this.bindClearAll();
        this.syncAppliedFilters();
    },

    bindPanels() {
        this.activePanel = null;
        this.activeButton = null;
        this.buttons = [...document.querySelectorAll(".uie-page-customers .filter-btn")];
        this.panels = [...document.querySelectorAll(".uie-page-customers .filter-panel")];

        this.panels.forEach(panel => {
            panel.style.display = "none";
        });
        this.buttons.forEach(button => {
            button.setAttribute("aria-expanded", "false");
            button.setAttribute("aria-controls", `panel_${button.dataset.filter}`);
        });

        document.addEventListener("click", event => {
            const button = event.target.closest(".uie-page-customers .filter-btn");
            if (button) {
                event.preventDefault();
                const panel = document.getElementById(`panel_${button.dataset.filter}`);
                if (!panel) return;
                const wasOpen = panel === this.activePanel;
                this.closePanels();
                if (!wasOpen) {
                    panel.style.display = "block";
                    button.classList.add("active");
                    button.setAttribute("aria-expanded", "true");
                    this.activePanel = panel;
                    this.activeButton = button;
                }
                return;
            }

            if (this.activePanel && !this.activePanel.contains(event.target)) {
                this.closePanels();
            }
        });

        document.addEventListener("keydown", event => {
            if (event.key !== "Escape" || !this.activePanel) return;
            const button = this.activeButton;
            this.closePanels();
            button?.focus();
        });
    },

    closePanels() {
        this.panels?.forEach(panel => { panel.style.display = "none"; });
        this.buttons?.forEach(button => {
            button.classList.remove("active");
            button.setAttribute("aria-expanded", "false");
        });
        this.activePanel = null;
        this.activeButton = null;
    },

    syncAppliedFilters() {
        this.buttons?.forEach(button => {
            const panel = document.getElementById(`panel_${button.dataset.filter}`);
            const hasValue = button.dataset.filter === "type"
                ? Boolean(this.selectedType)
                : panel && [...panel.querySelectorAll("input, select")]
                    .some(input => input.value.trim() !== "");
            button.classList.toggle("has-value", Boolean(hasValue));
        });
    },

    bindClearAll() {
        document.getElementById("clear_customer_filters")?.addEventListener("click", () => {
            Object.keys(this.advanced).forEach(key => { this.advanced[key] = ""; });
            [this.dateFrom, this.dateTo, this.status, this.tags, this.city, this.lastContact, this.hasFiles]
                .forEach(input => { if (input) input.value = ""; });
            this.selectedType = null;
            listing.filters.types = [];
            listing.filters.dynamic = {};
            listing.filters.advanced = {};
            DynamicFilterUI.clear();
            this.initTypeSelector();
            this.syncAppliedFilters();
            listing.load();
        });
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
       TYPE SELECTOR — NEW CLEAN VERSION
    ------------------------------------------------------------ */
    initTypeSelector() {
        if (!this.typeBox) return;

        TypeSelector.init(
            this.typeBox,
            this.selectedType,
            (typeKey) => this.onTypeSelect(typeKey)
        );
    },

    onTypeSelect(typeKey) {
        this.selectedType = typeKey || null;

        listing.filters.types = typeKey ? [typeKey] : [];

        const fields = CustomerDynamicFields.getFieldsForType(typeKey);
        DynamicFilterUI.render(fields);
        this.syncAppliedFilters();

        if (typeKey) {
            const t = (window.CustomerTypes || {})[typeKey];
            if (t && t.label && window.UIE && UIE.toast) UIE.toast.info(`تم اختيار النوع: ${t.label}`);
        }

        this.reloadIfSearchExists();
    },

    /* ------------------------------------------------------------
       DYNAMIC FILTERS UPDATED
    ------------------------------------------------------------ */
    updateDynamicFilters(dynamicObj) {
        listing.filters.dynamic = dynamicObj;
        this.syncAppliedFilters();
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
        this.syncAppliedFilters();
        this.reloadIfSearchExists();
    },

    /* ------------------------------------------------------------
       RELOAD ONLY IF SEARCH EXISTS
    ------------------------------------------------------------ */
    reloadIfSearchExists() {
        listing.load();
    }
};