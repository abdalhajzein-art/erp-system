/* ============================================================================
   DNA ERP — رسوم لوحة القيادة التنفيذية (المرحلة 5)
   البيانات من خصائص data-* على عنصر canvas، والألوان من رموز النظام وقت الرسم
   (فتتبدّل تلقائيًا بين الوضع الليلي والنهاري) بدل القيم الثابتة في قالب.
============================================================================ */
(function () {
    'use strict';

    function token(name, fallback) {
        const v = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
        return v || fallback;
    }

    function numbers(el, key) {
        const raw = el ? el.dataset[key] : '';
        if (raw === undefined || raw === '') return [];
        return raw.split(',').map((n) => Number(n)).filter((n) => !Number.isNaN(n));
    }

    function palette() {
        return {
            cyan: token('--accent-cyan', '#22d3ee'),
            blue: token('--accent', '#38bdf8'),
            indigo: token('--accent-indigo', '#6366f1'),
            amber: token('--warning-fg', '#f59e0b'),
            text: token('--text-secondary', '#cbd5e1'),
            muted: token('--text-muted', '#8694ab'),
            grid: `color-mix(in srgb, ${token('--border-subtle', 'rgba(148,163,184,0.12)')} 70%, transparent)`,
            surface: token('--surface-card', '#101624'),
            font: token('--font-sans', 'Cairo, sans-serif'),
        };
    }

    function renderOps(canvas) {
        const p = palette();
        const labels = (canvas.dataset.labels || '').split('|').filter(Boolean);
        const values = numbers(canvas, 'values');
        if (!values.length) return;
        new Chart(canvas, {
            type: 'bar',
            data: {
                labels,
                datasets: [{
                    label: canvas.dataset.label || '',
                    data: values,
                    backgroundColor: [p.cyan, p.indigo, p.blue, p.amber].slice(0, values.length),
                    borderRadius: 8,
                    maxBarThickness: 46,
                }],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: { legend: { display: false } },
                scales: {
                    x: { ticks: { color: p.text, font: { family: p.font } }, grid: { color: p.grid } },
                    y: { beginAtZero: true, ticks: { color: p.muted, precision: 0, font: { family: p.font } }, grid: { color: p.grid } },
                },
            },
        });
    }

    function renderOrders(canvas) {
        const p = palette();
        const so = Number(canvas.dataset.so || 0);
        const po = Number(canvas.dataset.po || 0);
        const hasAny = so + po > 0;
        new Chart(canvas, {
            type: 'doughnut',
            data: {
                labels: hasAny ? [canvas.dataset.labelSo || '', canvas.dataset.labelPo || ''] : [canvas.dataset.labelEmpty || ''],
                datasets: [{
                    data: hasAny ? [so, po] : [1],
                    backgroundColor: hasAny ? [p.cyan, p.indigo] : [p.surface],
                    borderColor: p.surface,
                    borderWidth: 3,
                    hoverOffset: 6,
                }],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                cutout: '64%',
                plugins: { legend: { position: 'bottom', labels: { color: p.text, font: { family: p.font } } } },
            },
        });
    }

    document.addEventListener('DOMContentLoaded', function () {
        if (typeof Chart === 'undefined') return;
        document.querySelectorAll('canvas[data-chart="ops"]').forEach(renderOps);
        document.querySelectorAll('canvas[data-chart="orders"]').forEach(renderOrders);
    });
})();
