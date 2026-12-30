/* ============================================================================
   UIE TypeSelector — مكوّن اختيار "نوع" (عميل / مورد / قطاع)
   ----------------------------------------------------------------------------
   كان مستدعىً من customer_filters.js دون أن يكون معرّفاً في المشروع، ما يوقف
   تهيئة الفلاتر في صفحة العملاء بخطأ JS. هذا التنفيذ الدفاعي يستخدم نفس
   أصناف uie_type_selector.css:
     TypeSelector.init(boxEl, selectedKey, onChange, options?)
   - options.types: { key: { label, description?, icon? } }  (افتراضياً window.CustomerTypes)
   - options.placeholder: نص عندما لا توجد أنواع معرّفة
   أيقونة النوع إن وُجدت تُرسم بنظام الأيقونات الموحّد (data-icon).
============================================================================ */
(function () {
    "use strict";

    function esc(s) {
        return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
    }

    const TypeSelector = {
        _box: null,
        _selected: null,
        _onChange: null,
        _types: {},

        init(box, selected, onChange, options) {
            if (!box) return;
            options = options || {};
            this._box = box;
            this._selected = selected || null;
            this._onChange = typeof onChange === "function" ? onChange : null;
            this._types = options.types || window.CustomerTypes || {};

            box.classList.add("uie-type-box");
            this.render();
        },

        render() {
            const box = this._box;
            if (!box) return;
            const keys = Object.keys(this._types || {});
            if (!keys.length) {
                box.innerHTML = '<div class="uie-type-list"><div class="uie-type-option" style="color:var(--text-muted);cursor:default">لا توجد أنواع معرّفة بعد</div></div>';
                return;
            }
            box.innerHTML =
                '<div class="uie-type-list" role="listbox" aria-label="اختر النوع">' +
                keys.map((k) => {
                    const t = this._types[k] || {};
                    const active = k === this._selected ? " active" : "";
                    const icon = t.icon ? '<span class="uie-type-icon uie-icon" data-icon="' + esc(t.icon) + '"></span>' : "";
                    return (
                        '<div class="uie-type-option' + active + '" role="option" aria-selected="' + (k === this._selected) + '" tabindex="0" data-type-key="' + esc(k) + '">' +
                        '<button type="button" class="uie-type-btn">' + icon +
                        '<span class="uie-type-info"><span class="uie-type-label">' + esc(t.label || k) + "</span>" +
                        (t.description ? '<span class="uie-type-desc">' + esc(t.description) + "</span>" : "") +
                        "</span></button></div>"
                    );
                }).join("") +
                "</div>";

            box.querySelectorAll("[data-type-key]").forEach((el) => {
                const pick = () => this.select(el.getAttribute("data-type-key"));
                el.addEventListener("click", pick);
                el.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); pick(); } });
            });
            if (window.UIEIcons) window.UIEIcons.hydrate(box);
        },

        select(key) {
            // النقر على الخيار المحدد يلغي التحديد
            this._selected = key === this._selected ? null : key;
            this.render();
            if (this._onChange) this._onChange(this._selected);
        },

        get selected() { return this._selected; }
    };

    window.TypeSelector = TypeSelector;
})();
