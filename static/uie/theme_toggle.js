/* ============================================================================
   DNA ERP — مبدّل الوضع الليلي/النهاري (المرحلة 5)
   يضبط data-theme على <html> من localStorage، ويعكس الأيقونة (شمس/قمر).
   يعتمد على رموز tokens.css: [data-theme="light"] يعيد تعريف القيم الدلالية فقط.
============================================================================ */
(function () {
    'use strict';

    const KEY = 'dna-theme';
    const root = document.documentElement;

    function current() {
        return root.getAttribute('data-theme') === 'light' ? 'light' : 'dark';
    }

    function apply(theme) {
        if (theme === 'light') root.setAttribute('data-theme', 'light');
        else root.removeAttribute('data-theme');
        try { localStorage.setItem(KEY, theme); } catch (e) { /* تخزين غير متاح */ }
        document.querySelectorAll('[data-theme-toggle]').forEach((btn) => {
            const icon = btn.querySelector('[data-icon]');
            if (icon) {
                icon.setAttribute('data-icon', theme === 'light' ? 'moon' : 'sun');
                icon.dataset.iconDone = '';
                if (window.UIE && typeof window.UIE.hydrateIcons === 'function') window.UIE.hydrateIcons(btn);
            }
            const label = theme === 'light' ? 'الوضع الليلي' : 'الوضع النهاري';
            btn.setAttribute('aria-label', label);
            btn.setAttribute('title', label);
        });
    }

    function toggle() {
        apply(current() === 'light' ? 'dark' : 'light');
    }

    document.addEventListener('click', (e) => {
        const btn = e.target.closest && e.target.closest('[data-theme-toggle]');
        if (btn) {
            e.preventDefault();
            toggle();
        }
    });

    window.DNATheme = { toggle, apply, current };
    apply(current());
})();
