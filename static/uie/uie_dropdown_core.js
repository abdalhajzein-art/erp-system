/* ============================================================
   UIE DROPDOWN MANAGER — Material Calm PRO
   - إدارة القوائم المنسدلة Dropdowns
   - إغلاق تلقائي عند النقر خارجها
   - كود نظيف وقابل للتوسّع
============================================================ */

const UIEDropdown = {

    /* ------------------------------------------------------------
       فتح/إغلاق Dropdown حسب الـ ID
    ------------------------------------------------------------ */
    toggle(id) {
        const el = document.getElementById(id);
        if (!el) return;

        // إغلاق أي dropdown آخر مفتوح
        this.closeAll();

        el.classList.toggle("open");
    },

    /* ------------------------------------------------------------
       إغلاق جميع الـ Dropdowns المفتوحة
    ------------------------------------------------------------ */
    closeAll() {
        document.querySelectorAll(".uie-dropdown.open").forEach(el => {
            el.classList.remove("open");
        });
    }
};

/* ------------------------------------------------------------
   إغلاق أي dropdown عند النقر خارجها
------------------------------------------------------------ */
document.addEventListener("click", e => {
    if (!e.target.closest(".uie-dropdown")) {
        UIEDropdown.closeAll();
    }
});