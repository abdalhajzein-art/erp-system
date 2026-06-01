/* ============================================================
   ITEMS FILTER PANELS — ENTERPRISE EDITION v4
   (Optimized Events + Clean State + Zero Conflicts)
============================================================ */

/* ============================================================
   GLOBAL FILTER STATE
============================================================ */
window.FILTER_TYPE = "any";
window.FILTER_BEHAVIOR = "any";

/* ============================================================
   PANEL TOGGLING (Optimized)
============================================================ */
document.addEventListener("click", e => {
    const btn = e.target.closest(".filter-btn");

    if (btn) {
        const filter = btn.dataset.filter;
        const panel = document.getElementById(`panel_${filter}`);
        if (!panel) return;

        // Close all others
        document.querySelectorAll(".filter-panel").forEach(p => {
            if (p !== panel) p.classList.remove("open");
        });

        // Toggle current
        panel.classList.toggle("open");

        e.stopPropagation();
        return;
    }

    // Click inside panel → ignore
    if (e.target.closest(".filter-panel")) {
        e.stopPropagation();
        return;
    }

    // Click outside → close all
    document.querySelectorAll(".filter-panel").forEach(p => p.classList.remove("open"));
});

/* Prevent propagation inside panels */
document.querySelectorAll(".filter-panel").forEach(panel => {
    panel.addEventListener("click", e => e.stopPropagation());
});

/* ============================================================
   APPLY FILTERS — EVENT DRIVEN (Optimized)
============================================================ */
document.addEventListener("click", e => {
    const chip = e.target.closest(".chip");
    if (!chip) return;

    e.stopPropagation();

    let changed = false;

    /* TYPE FILTER */
    if (chip.dataset.type !== undefined) {
        document.querySelectorAll("#item-type-chips .chip").forEach(c => c.classList.remove("active"));
        chip.classList.add("active");

        window.FILTER_TYPE = chip.dataset.type;
        changed = true;
    }

    /* BEHAVIOR FILTER */
    if (chip.dataset.behavior !== undefined) {
        document.querySelectorAll("#item-behavior-chips .chip").forEach(c => c.classList.remove("active"));
        chip.classList.add("active");

        window.FILTER_BEHAVIOR = chip.dataset.behavior;
        changed = true;
    }

    // Close panel after selection
    const panel = chip.closest(".filter-panel");
    if (panel) panel.classList.remove("open");

    // Emit event if changed
    if (changed) {
        EventBus.emit("items:filters-changed", {
            type: window.FILTER_TYPE,
            behavior: window.FILTER_BEHAVIOR
        });
    }
});