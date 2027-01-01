/* ============================================================
   UIE DYNAMIC FIELDS — جمع وتعبئة حقول القطاع الديناميكية
   ------------------------------------------------------------
   الحقول الديناميكية يرسمها الخادم (core/dynamic/renderer.py) بسمة
   data-dyn-field="<name>" وخاصية name ذات بادئة (dyn__<name>) حتى لا تتعارض
   مع حقول النموذج الأساسية. هذا المساعد يجمع قيمها لتُرسل كـ dynamic_fields
   ويعيد تعبئتها عند التعديل. لا أنماط مضمّنة ولا رموز — فئات UIE فقط.
============================================================ */
window.UIEDynamicFields = {
    collect(root) {
        const out = {};
        const scope = root || document;
        scope.querySelectorAll("[data-dyn-field]").forEach(el => {
            const key = el.getAttribute("data-dyn-field");
            if (!key) return;
            if (el.type === "checkbox") {
                out[key] = el.checked ? "1" : "";
            } else {
                out[key] = el.value == null ? "" : String(el.value).trim();
            }
        });
        return out;
    },

    fill(root, values) {
        if (!values || typeof values !== "object") return;
        const scope = root || document;
        scope.querySelectorAll("[data-dyn-field]").forEach(el => {
            const key = el.getAttribute("data-dyn-field");
            const v = values[key];
            if (v === undefined || v === null) return;
            if (el.type === "checkbox") {
                el.checked = v === true || v === 1 || v === "1" || v === "true";
            } else {
                el.value = v;
            }
        });
    },

    /* يُخفي القسم كله إذا لم يُرسم أي حقل (قطاع بلا حقول تخص الكيان) */
    toggleSection(section, hasFields) {
        if (section) section.hidden = !hasFields;
    }
};
