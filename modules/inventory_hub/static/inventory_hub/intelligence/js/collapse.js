document.addEventListener("click", e => {
    const header = e.target.closest(".smart-collapse-header");
    if (!header) return;

    const body = header.nextElementSibling;
    const current = header.parentElement;

    // إغلاق باقي الكولابس
    document.querySelectorAll(".smart-collapse").forEach(sec => {
        if (sec !== current) {
            sec.querySelector(".smart-collapse-header").classList.remove("open");
            sec.querySelector(".smart-collapse-body").classList.remove("open");
        }
    });

    // فتح / إغلاق الحالي
    header.classList.toggle("open");
    body.classList.toggle("open");
});