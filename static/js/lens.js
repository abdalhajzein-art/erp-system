/* ============================================================
   UIE LENS — BASIC JS EFFECTS
============================================================ */

const UIELens = {
    hoverEffect(selector) {
        document.querySelectorAll(selector).forEach(el => {
            el.addEventListener("mousemove", e => {
                const rect = el.getBoundingClientRect();
                const x = e.clientX - rect.left;
                const y = e.clientY - rect.top;

                el.style.setProperty("--x", `${x}px`);
                el.style.setProperty("--y", `${y}px`);
            });
        });
    }
};

// تفعيل التأثير على العناصر التي تحمل class "uie-lens"
document.addEventListener("DOMContentLoaded", () => {
    UIELens.hoverEffect(".uie-lens");
});