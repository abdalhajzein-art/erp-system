// ============================================================
//  PURCHASE ORDERS FILTER PANELS — ABD UI ENHANCED VERSION
// ============================================================

document.addEventListener("DOMContentLoaded", () => {

    const buttons = document.querySelectorAll(".filter-btn");
    const panels = document.querySelectorAll(".filter-panel");

    // إخفاء كل البانيلات عند البداية
    panels.forEach(p => p.style.display = "none");

    let activePanel = null;
    let activeButton = null;

    // فتح/إغلاق البانيل
    buttons.forEach(btn => {
        btn.addEventListener("click", (e) => {
            e.stopPropagation();

            const key = btn.dataset.filter;
            const panel = document.getElementById("panel_" + key);

            const isSamePanel = (activePanel === panel);

            // إغلاق كل شيء
            panels.forEach(p => p.style.display = "none");
            buttons.forEach(b => b.classList.remove("active"));

            if (isSamePanel) {
                // إذا ضغط على نفس الزر → إغلاق فقط
                activePanel = null;
                activeButton = null;
                return;
            }

            // فتح البانيل الجديد
            panel.style.display = "block";
            btn.classList.add("active");

            activePanel = panel;
            activeButton = btn;
        });
    });

    // إغلاق البانيل عند الضغط خارجها
    document.addEventListener("click", (e) => {
        if (!activePanel) return;

        const clickedInsidePanel = activePanel.contains(e.target);
        const clickedButton = activeButton.contains(e.target);

        if (!clickedInsidePanel && !clickedButton) {
            activePanel.style.display = "none";
            activeButton.classList.remove("active");
            activePanel = null;
            activeButton = null;
        }
    });

});