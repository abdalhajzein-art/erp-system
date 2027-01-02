/* ============================================================================
   DNA ERP — Command Palette / البحث السريع (المرحلة 5)
   فتح: Ctrl/⌘ + K أو أي زر [data-cmdk-open]. الوحدات تُقرأ من القائمة الجانبية
   (فهي مفلترة بالصلاحيات أصلًا)، والسجلات من /api/quick-search (معزولة للمستأجر).
   لا إيموجي ولا أنماط مضمّنة؛ الأيقونات عبر data-icon والتنسيق في cmdk.css.
============================================================================ */
(function () {
    'use strict';

    const API = '/api/quick-search';
    const MIN_REMOTE = 2;
    const DEBOUNCE_MS = 160;
    const GROUPS = [
        { key: 'modules', title: 'الوحدات' },
        { key: 'customers', title: 'عملاء' },
        { key: 'items', title: 'أصناف' },
        { key: 'suppliers', title: 'موردون' },
        { key: 'sales_orders', title: 'أوامر بيع' },
        { key: 'purchase_orders', title: 'أوامر شراء' },
    ];
    // أيقونة الوحدة من رابطها (القائمة الجانبية تحمل SVG مضمّنًا في بعض المواضع)
    const MODULE_ICONS = [
        [/\/dashboard/, 'layout-dashboard'], [/\/customers/, 'users'], [/\/suppliers/, 'truck'],
        [/\/items/, 'box'], [/\/pos/, 'shopping-cart'], [/\/sales-orders/, 'file-text'],
        [/\/purchase-orders/, 'clipboard-list'], [/\/inventory-hub/, 'warehouse'],
        [/\/warehouses?/, 'warehouse'], [/\/accounting/, 'calculator'], [/\/users/, 'user-cog'],
        [/\/roles/, 'shield'], [/\/permissions/, 'key'], [/\/settings/, 'settings'],
        [/\/notifications/, 'bell'], [/\/shipments/, 'truck'], [/\/import/, 'upload'],
        [/\/compliance/, 'scale'], [/\/expenses/, 'receipt'], [/\/manufacturing/, 'factory'],
        [/\/projects/, 'briefcase'], [/\/jobs/, 'briefcase'], [/\/reports/, 'bar-chart'],
        [/\/system-owner/, 'crown'], [/\/billing/, 'credit-card'], [/\/profile/, 'user'],
    ];
    const ENTITY_ICONS = { customers: 'user', items: 'box', suppliers: 'truck', sales_orders: 'file-text', purchase_orders: 'clipboard-list' };
    const CREATE_ACTIONS = [
        { key: 'items', url: '/items?new=1', title: 'صنف جديد', icon: 'plus' },
        { key: 'customers', url: '/customers?new=1', title: 'عميل جديد', icon: 'user-plus' },
    ];

    const state = { open: false, flat: [], active: 0, query: '', loading: false, controller: null, timer: null, lastFocus: null };

    const normalize = (text) => (text || '')
        .replace(/[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed]/g, '')
        .replace(/[أإآٱ]/g, 'ا').replace(/ى/g, 'ي').replace(/ة/g, 'ه').replace(/\u06cc/g, '\u064a')
        .toLowerCase().replace(/\s+/g, ' ').trim();

    let root, input, results, panel;

    /* ---- الإنشاء ---- */
    function build() {
        root = document.createElement('div');
        root.id = 'cmdk';
        root.className = 'cmdk';
        root.hidden = true;
        root.innerHTML = [
            '<div class="cmdk-backdrop" data-cmdk-close></div>',
            '<div class="cmdk-panel" role="dialog" aria-modal="true" aria-label="البحث السريع والانتقال">',
            '  <div class="cmdk-input-row">',
            '    <span class="uie-icon" data-icon="search"></span>',
            '    <input id="cmdk-input" class="cmdk-input" type="text" role="combobox" aria-expanded="true" aria-autocomplete="list"',
            '           aria-controls="cmdk-results" aria-label="بحث سريع" autocomplete="off" spellcheck="false"',
            '           placeholder="انتقل إلى وحدة، عميل، صنف…">',
            '    <kbd class="cmdk-kbd">Esc</kbd>',
            '  </div>',
            '  <div id="cmdk-results" class="cmdk-results" role="listbox" aria-label="النتائج"></div>',
            '  <div class="cmdk-footer">',
            '    <span><kbd>↑</kbd><kbd>↓</kbd> تنقّل</span>',
            '    <span><kbd>Enter</kbd> فتح</span>',
            '    <span><kbd>Ctrl</kbd> + <kbd>K</kbd> فتح/إغلاق</span>',
            '  </div>',
            '</div>',
        ].join('');
        document.body.appendChild(root);
        input = root.querySelector('#cmdk-input');
        results = root.querySelector('#cmdk-results');
        panel = root.querySelector('.cmdk-panel');

        input.addEventListener('input', () => { state.query = input.value; schedule(); });
        input.addEventListener('keydown', onKeydown);
        root.addEventListener('click', (e) => {
            if (e.target.closest('[data-cmdk-close]')) { close(); return; }
            const item = e.target.closest('[data-cmdk-url]');
            if (item) go(item.getAttribute('data-cmdk-url'));
        });
        root.addEventListener('mousemove', (e) => {
            const item = e.target.closest('.cmdk-item');
            if (item) setActive(Number(item.dataset.index), false);
        });
        if (window.UIE && typeof window.UIE.hydrateIcons === 'function') window.UIE.hydrateIcons(root);
    }

    /* مستمعات عامة تُسجَّل منذ البداية (اللوحة نفسها تُبنى عند أول فتح) */
    function listen() {
        document.addEventListener('keydown', (e) => {
            if ((e.ctrlKey || e.metaKey) && String(e.key).toLowerCase() === 'k') {
                e.preventDefault();
                toggle();
            } else if (e.key === 'Escape' && state.open) {
                e.preventDefault();
                close();
            }
        });
        document.addEventListener('click', (e) => {
            const trigger = e.target.closest && e.target.closest('[data-cmdk-open]');
            if (trigger) { e.preventDefault(); open(); }
        });
    }

    /* ---- الوحدات من القائمة الجانبية ---- */
    function modules() {
        const out = [];
        const seen = new Set();
        document.querySelectorAll('#sidebar a.menu-parent, #sidebar a.submenu-item').forEach((a) => {
            const url = a.getAttribute('href');
            if (!url || url === '#' || /^\/(auth\/logout|lang\/)/.test(url) || seen.has(url)) return;
            const spans = a.querySelectorAll('span');
            const label = (spans.length > 1 ? spans[spans.length - 1] : a).textContent.trim();
            if (!label) return;
            seen.add(url);
            const hit = MODULE_ICONS.find(([re]) => re.test(url));
            out.push({ group: 'modules', title: label, subtitle: url.replace(/^https?:\/\/[^/]+/, ''), url, icon: hit ? hit[1] : 'arrow-left' });
        });
        return out;
    }

    /* ---- البحث ---- */
    function schedule() {
        clearTimeout(state.timer);
        state.timer = setTimeout(run, DEBOUNCE_MS);
    }

    function run() {
        const q = state.query.trim();
        const nq = normalize(q);
        const mods = modules().filter((m) => !nq || normalize(m.title).includes(nq) || normalize(m.subtitle).includes(nq));
        if (q.length < MIN_REMOTE) {
            abortRemote();
            render({ modules: mods }, q, false);
            return;
        }
        render({ modules: mods }, q, true);
        abortRemote();
        const ctrl = new AbortController();
        state.controller = ctrl;
        state.loading = true;
        fetch(`${API}?q=${encodeURIComponent(q)}`, { credentials: 'same-origin', signal: ctrl.signal })
            .then((r) => (r.ok ? r.json() : { groups: {} }))
            .then((data) => {
                if (state.controller !== ctrl) return;
                const groups = Object.assign({ modules: mods }, (data && data.groups) || {});
                render(groups, q, false);
            })
            .catch(() => { /* أُلغي الطلب أو فشل الاتصال: تبقى نتائج الوحدات */ })
            .finally(() => { if (state.controller === ctrl) { state.loading = false; } });
    }

    function abortRemote() {
        if (state.controller) { state.controller.abort(); state.controller = null; }
        state.loading = false;
    }

    /* ---- العرض ---- */
    function highlight(title, q) {
        const nq = normalize(q);
        if (!nq) return escapeHtml(title);
        const lower = normalize(title);
        let i = lower.indexOf(nq);
        if (i < 0) return escapeHtml(title);
        let j = i + nq.length;
        // ضبط نهاية المطابقة عند اختلاف طول النص المطبع
        while (j <= title.length && normalize(title.slice(i, j)).length < nq.length) j++;
        while (j > i && normalize(title.slice(i, j)).length > nq.length) j--;
        return escapeHtml(title.slice(0, i)) + '<mark>' + escapeHtml(title.slice(i, j)) + '</mark>' + escapeHtml(title.slice(j));
    }

    function escapeHtml(s) {
        return String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
    }

    function render(groups, q, loading) {
        state.flat = [];
        const parts = [];
        GROUPS.forEach((g) => {
            const rows = groups[g.key] || [];
            if (!rows.length) return;
            parts.push(`<div class="cmdk-group-title">${g.title}</div>`);
            rows.forEach((row) => {
                const idx = state.flat.length;
                state.flat.push(row);
                const icon = row.icon || ENTITY_ICONS[g.key] || 'arrow-left';
                const sub = row.subtitle ? `<span class="cmdk-item-sub">${escapeHtml(row.subtitle)}</span>` : '';
                parts.push(
                    `<button type="button" class="cmdk-item" id="cmdk-item-${idx}" role="option" data-index="${idx}" data-cmdk-url="${escapeHtml(row.url)}" aria-selected="false">` +
                    `<span class="uie-icon" data-icon="${icon}"></span>` +
                    `<span class="cmdk-item-main"><span class="cmdk-item-title">${highlight(row.title, q)}</span>${sub}</span>` +
                    `<span class="uie-icon uie-icon-sm cmdk-item-trail" data-icon="arrow-left"></span>` +
                    `</button>`,
                );
            });
        });

        if (!state.flat.length) {
            const creates = CREATE_ACTIONS.filter((c) => document.querySelector(`#sidebar a[href^="${c.url.split('?')[0]}"]`))
                .map((c) => `<button type="button" class="cmdk-create" data-cmdk-url="${c.url}"><span class="uie-icon uie-icon-sm" data-icon="${c.icon}"></span>${c.title}</button>`)
                .join('');
            parts.push(
                '<div class="cmdk-empty"><span class="uie-icon" data-icon="search"></span>' +
                `<div class="cmdk-empty-title">${q ? `لا نتائج لـ «${escapeHtml(q)}»` : 'ابدأ الكتابة للبحث'}</div>` +
                `<div class="cmdk-empty-text">جرّب اسم وحدة، أو عميل، أو صنف، أو رقم أمر بيع</div>` +
                (creates ? `<div class="cmdk-empty-actions">${creates}</div>` : '') +
                '</div>',
            );
        }
        if (loading) parts.push('<div class="cmdk-empty"><span class="cmdk-spinner"></span></div>');
        results.innerHTML = parts.join('');
        state.active = 0;
        setActive(0, false);
        if (window.UIE && typeof window.UIE.hydrateIcons === 'function') window.UIE.hydrateIcons(results);
    }

    function setActive(index, scroll) {
        const items = results.querySelectorAll('.cmdk-item');
        if (!items.length) return;
        const n = items.length;
        const i = ((index % n) + n) % n;
        state.active = i;
        items.forEach((el, k) => {
            const on = k === i;
            el.classList.toggle('is-active', on);
            el.setAttribute('aria-selected', on ? 'true' : 'false');
        });
        if (scroll !== false) items[i].scrollIntoView({ block: 'nearest' });
        if (items[i].id) input.setAttribute('aria-activedescendant', items[i].id);
    }

    function go(url) {
        close();
        window.location.assign(url);
    }

    function onKeydown(e) {
        if (e.key === 'Escape') { e.preventDefault(); close(); return; }
        if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
            e.preventDefault();
            setActive(state.active + (e.key === 'ArrowDown' ? 1 : -1));
            return;
        }
        if (e.key === 'Enter') {
            const row = state.flat[state.active];
            if (row) { e.preventDefault(); go(row.url); }
            return;
        }
        if (e.key === 'Tab') {
            e.preventDefault();
            setActive(state.active + (e.shiftKey ? -1 : 1));
        }
    }

    /* ---- الفتح والإغلاق ---- */
    function open() {
        if (state.open) { input.focus(); input.select(); return; }
        if (!root) build();
        state.open = true;
        state.lastFocus = document.activeElement;
        root.hidden = false;
        document.body.classList.add('cmdk-open');
        input.value = '';
        state.query = '';
        render({ modules: modules() }, '', false);
        setTimeout(() => { input.focus(); }, 0);
    }

    function close() {
        if (!state.open) return;
        state.open = false;
        abortRemote();
        clearTimeout(state.timer);
        root.hidden = true;
        document.body.classList.remove('cmdk-open');
        if (state.lastFocus && typeof state.lastFocus.focus === 'function') state.lastFocus.focus();
    }

    function toggle() { if (state.open) close(); else open(); }

    window.DNACmdk = { open, close, toggle };
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', listen);
    } else {
        listen();
    }
})();
