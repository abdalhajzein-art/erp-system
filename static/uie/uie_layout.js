document.addEventListener("DOMContentLoaded", () => {

    const body = document.body;
    const sidebar = document.getElementById("sidebar");
    const toggle = document.getElementById("sidebarToggle");
    const overlay = document.getElementById("overlay");

    // ============================
    // Sidebar Toggle
    // ============================
    if (toggle && sidebar && overlay) {
        toggle.addEventListener("click", () => {
            sidebar.classList.toggle("open");
            overlay.classList.toggle("show");
        });
    }

    // ============================
    // Overlay Click
    // ============================
    if (overlay && sidebar) {
        overlay.addEventListener("click", () => {
            sidebar.classList.remove("open");
            overlay.classList.remove("show");
        });
    }

    // ============================
    // Submenu Toggle
    // ============================
    document.querySelectorAll(".menu-parent").forEach(parent => {
        parent.addEventListener("click", () => {
            const next = parent.nextElementSibling;

            if (next && next.classList.contains("submenu")) {
                next.classList.toggle("open");
            }
        });
    });

});