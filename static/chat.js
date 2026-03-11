document.addEventListener("DOMContentLoaded", function () {
    const sidebar = document.getElementById("sidebar");
    const toggle = document.getElementById("sidebarToggle");
    const overlay = document.getElementById("overlay");

    const assistantBtn = document.getElementById("assistant-btn");
    const chatBox = document.getElementById("chat-box");

    // فتح/إغلاق السايدبار
    if (toggle && sidebar && overlay) {
        toggle.onclick = function () {
            sidebar.classList.toggle("open");
            overlay.classList.toggle("show");
        };

        overlay.onclick = function () {
            sidebar.classList.remove("open");
            overlay.classList.remove("show");
        };
    }

    // فتح/إغلاق المساعد الذكي
    if (assistantBtn && chatBox) {
        assistantBtn.onclick = function () {
            chatBox.classList.toggle("open");
        };
    }
});