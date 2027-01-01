// ============================================================
//  PURCHASE ORDERS FILTER PANELS — FINAL VERSION (WORKING)
// ============================================================

document.addEventListener("DOMContentLoaded", () => {

    const buttons = document.querySelectorAll(".filter-btn");
    const panels  = document.querySelectorAll(".filter-panel");

    let activePanel = null;
    let activeButton = null;

    // ------------------------------------------------------------
    //  Hide all panels initially
    // ------------------------------------------------------------
    panels.forEach(p => p.style.display = "none");
    buttons.forEach(button => {
        button.setAttribute("aria-expanded", "false");
        button.setAttribute("aria-controls", `panel_${button.dataset.filter}`);
    });

    function syncAppliedFilters() {
        buttons.forEach(button => {
            const panel = document.getElementById(`panel_${button.dataset.filter}`);
            const hasValue = panel && [...panel.querySelectorAll("input, select")]
                .some(input => input.value.trim() !== "");
            button.classList.toggle("has-value", Boolean(hasValue));
        });
    }

    // ------------------------------------------------------------
    //  Panel open/close logic
    // ------------------------------------------------------------
    document.addEventListener("click", (e) => {

        const btn = e.target.closest(".filter-btn");
        if (btn) {
            e.stopPropagation();
            togglePanel(btn);
            return;
        }

        if (activePanel && !activePanel.contains(e.target)) {
            closeAll();
        }
    });

    function togglePanel(btn) {

        const key   = btn.dataset.filter;
        const panel = document.getElementById(`panel_${key}`);
        if (!panel) return;

        const isSame = (activePanel === panel);

        closeAll();

        if (isSame) return;

        panel.style.display = "block";
        btn.classList.add("active");
        btn.setAttribute("aria-expanded", "true");

        activePanel  = panel;
        activeButton = btn;
    }

    function closeAll() {
        panels.forEach(p => p.style.display = "none");
        buttons.forEach(b => {
            b.classList.remove("active");
            b.setAttribute("aria-expanded", "false");
        });
        activePanel  = null;
        activeButton = null;
    }

    document.addEventListener("keydown", event => {
        if (event.key !== "Escape" || !activePanel) return;
        const buttonToFocus = activeButton;
        closeAll();
        buttonToFocus?.focus();
    });

    // ------------------------------------------------------------
    //  🔥 أهم قسم: تشغيل الفلاتر فوراً
    // ------------------------------------------------------------

    const filterInputs = document.querySelectorAll(
        ".filter-panel select, .filter-panel input"
    );

    filterInputs.forEach(el => {
        el.addEventListener("change", () => {
            syncAppliedFilters();
            if (window.POListing && POListing.loadList) {
                POListing.loadList();
            }
        });
    });
    document.getElementById("clear_order_filters")?.addEventListener("click", () => {
        filterInputs.forEach(input => { input.value = ""; });
        syncAppliedFilters();
        window.POListing?.loadList();
    });
    syncAppliedFilters();

    // كشف closeAll للملفات الأخرى
    window.closeAllFilterPanels = closeAll;
});