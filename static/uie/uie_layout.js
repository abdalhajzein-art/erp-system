/* ============================================================
   UIE LAYOUT ENGINE — Sidebar + Overlay + Submenus
   Safe, Defensive, Mobile-First
============================================================ */

document.addEventListener("DOMContentLoaded", () => {

    const body = document.body;
    const sidebar = document.getElementById("sidebar");
    const toggle = document.getElementById("sidebarToggle");
    const overlay = document.getElementById("overlay");

    /* ============================================================
       SIDEBAR TOGGLE (Mobile)
    ============================================================= */
    if (toggle && sidebar && overlay) {
        toggle.addEventListener("click", () => {
            sidebar.classList.toggle("open");
            overlay.classList.toggle("show");
        });
    }

    /* ============================================================
       OVERLAY CLICK — Close Sidebar
    ============================================================= */
    if (overlay && sidebar) {
        overlay.addEventListener("click", () => {
            sidebar.classList.remove("open");
            overlay.classList.remove("show");
        });
    }

    /* ============================================================
       SUBMENU TOGGLE
    ============================================================= */
    document.querySelectorAll(".menu-parent").forEach(parent => {
        parent.addEventListener("click", () => {
            const next = parent.nextElementSibling;

            if (next && next.classList.contains("submenu")) {
                next.classList.toggle("open");
            }
        });
    });

});