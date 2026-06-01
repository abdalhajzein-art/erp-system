// ============================================================
//  PURCHASE ORDERS FILTER PANELS — FINAL VERSION (WORKING)
// ============================================================

document.addEventListener("DOMContentLoaded", () => {

    const buttons = document.querySelectorAll(".filter-btn");
    const panels  = document.querySelectorAll(".filter-panel");

    let activePanel  = null;
    let activeButton = null;

    // ------------------------------------------------------------
    //  SEARCH STATE
    // ------------------------------------------------------------
    let searchActive = false;

    window.setSearchActive = function (state) {
        searchActive = state;

        if (!searchActive) {
            closeAll();
        }
    };

    // ------------------------------------------------------------
    //  Hide all panels initially
    // ------------------------------------------------------------
    panels.forEach(p => p.style.display = "none");

    // ------------------------------------------------------------
    //  Panel open/close logic
    // ------------------------------------------------------------
    document.addEventListener("click", (e) => {

        const btn = e.target.closest(".filter-btn");
        if (btn) {

            if (!searchActive) return;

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

        const isSame = (activePanel === panel);

        closeAll();

        if (isSame) return;

        panel.style.display = "block";
        btn.classList.add("active");

        activePanel  = panel;
        activeButton = btn;
    }

    function closeAll() {
        panels.forEach(p => p.style.display = "none");
        buttons.forEach(b => b.classList.remove("active"));
        activePanel  = null;
        activeButton = null;
    }

    // ------------------------------------------------------------
    //  🔥 أهم قسم: تشغيل الفلاتر فوراً
    // ------------------------------------------------------------

    const filterInputs = document.querySelectorAll(
        ".filter-panel select, .filter-panel input"
    );

    filterInputs.forEach(el => {
        el.addEventListener("change", () => {

            // فعّل وضع البحث
            setSearchActive(true);

            // نفّذ الفلترة فوراً
            if (window.POListing && POListing.loadList) {
                POListing.loadList();
            }
        });
    });

    // كشف closeAll للملفات الأخرى
    window.closeAllFilterPanels = closeAll;

});