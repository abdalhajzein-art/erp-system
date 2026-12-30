/* ============================================================================
   DNA ERP — Unified Chart.js Theme (Obsidian Neon / Phase 4)
   Applies one cohesive palette, tooltip, grid, and typography across ALL
   charts in Dashboard, Accounting, Inventory, Sales, Purchases, and HR.
============================================================================ */
(function () {
    "use strict";

    const PALETTE = [
        "#22d3ee", // Neon Cyan
        "#6366f1", // Electric Indigo
        "#10b981", // Emerald
        "#f59e0b", // Amber
        "#f43f5e", // Rose
        "#38bdf8", // Sky Blue
        "#a855f7", // Violet
        "#14b8a6", // Teal
    ];

    window.DNACharts = {
        palette: PALETTE,
        colors: {
            cyan: "#22d3ee",
            indigo: "#6366f1",
            emerald: "#10b981",
            amber: "#f59e0b",
            rose: "#f43f5e",
            text: "#cbd5e1",
            muted: "#8694ab",
            grid: "rgba(148, 163, 184, 0.10)",
            tooltipBg: "#0c111b",
            tooltipBorder: "rgba(56, 189, 248, 0.35)",
        },
        applyDefaults() {
            if (!window.Chart || !window.Chart.defaults) return;
            const d = window.Chart.defaults;
            d.color = "#cbd5e1";
            d.font.family = '-apple-system, BlinkMacSystemFont, "Segoe UI", Tahoma, sans-serif';
            d.font.size = 12;
            if (d.plugins && d.plugins.legend && d.plugins.legend.labels) {
                d.plugins.legend.labels.color = "#cbd5e1";
                d.plugins.legend.labels.usePointStyle = true;
                d.plugins.legend.labels.boxWidth = 8;
            }
            if (d.plugins && d.plugins.tooltip) {
                d.plugins.tooltip.backgroundColor = "#0c111b";
                d.plugins.tooltip.titleColor = "#f8fafc";
                d.plugins.tooltip.bodyColor = "#cbd5e1";
                d.plugins.tooltip.borderColor = "rgba(56, 189, 248, 0.35)";
                d.plugins.tooltip.borderWidth = 1;
                d.plugins.tooltip.padding = 10;
                d.plugins.tooltip.cornerRadius = 10;
            }
            if (d.scale && d.scale.grid) {
                d.scale.grid.color = "rgba(148, 163, 184, 0.10)";
            }
            if (d.scale && d.scale.ticks) {
                d.scale.ticks.color = "#8694ab";
            }
            d.datasets = d.datasets || {};
            if (d.datasets.line) {
                d.datasets.line.tension = 0.38;
                d.datasets.line.borderWidth = 2.5;
            }
            if (d.datasets.bar) {
                d.datasets.bar.borderRadius = 6;
            }
            d.colors = d.colors || {};
        },
    };

    window.DNACharts.applyDefaults();
    document.addEventListener("DOMContentLoaded", () => window.DNACharts.applyDefaults());
})();
