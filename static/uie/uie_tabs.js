/* ============================================================
   UIE Tabs Engine — Lightweight Tabs Controller
============================================================ */

window.UieTabs = {
    init() {
        const tabs = document.querySelectorAll(".uie-tab");
        const contents = document.querySelectorAll(".uie-tab-content");

        if (!tabs.length || !contents.length) return;

        tabs.forEach(tab => {
            tab.addEventListener("click", () => {
                const target = tab.dataset.tab;

                // إزالة active من كل التابات
                tabs.forEach(t => t.classList.remove("active"));

                // إخفاء كل المحتويات
                contents.forEach(c => c.classList.add("hidden"));

                // تفعيل التاب الحالي
                tab.classList.add("active");

                // إظهار المحتوى المطلوب
                const content = document.getElementById(`tab-${target}`);
                if (content) content.classList.remove("hidden");
            });
        });
    }
};