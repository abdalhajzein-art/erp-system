/* ============================================================
   ITEMS UTILS MODULE — ENTERPRISE EDITION
   (CLEAN HELPERS + EVENTBUS + SAFE FORMATTERS)
============================================================ */

window.ItemsUtils = {

    /* ============================================================
       DEBOUNCE (GLOBAL)
    ============================================================ */
    debounce(fn, delay = 250) {
        let t;
        return (...args) => {
            clearTimeout(t);
            t = setTimeout(() => fn(...args), delay);
        };
    },

    /* ============================================================
       FORMATTERS
    ============================================================ */
    formatNumber(n) {
        if (n === null || n === undefined || n === "" || isNaN(n)) return "—";
        return Number(n).toLocaleString("ar-EG");
    },

    formatList(list, key = null) {
        if (!Array.isArray(list) || !list.length) return "—";
        return key
            ? list.map(i => i[key]).join("، ")
            : list.join("، ");
    },

    /* ============================================================
       SAFE GETTER
    ============================================================ */
    get(obj, path, fallback = "—") {
        try {
            return path.split(".").reduce((o, k) => o[k], obj) ?? fallback;
        } catch {
            return fallback;
        }
    },

    /* ============================================================
       EVENT DISPATCHER (ENTERPRISE)
    ============================================================ */
    emit(name, detail = null) {
        // توحيد النظام على EventBus
        if (window.EventBus && EventBus.emit) {
            EventBus.emit(name, detail);
        } else {
            // fallback (نادرًا ما يُستخدم)
            document.dispatchEvent(new CustomEvent(name, { detail }));
        }
    },

    /* ============================================================
       LOGGER (ENTERPRISE STYLE)
    ============================================================ */
    log(...args) {
        console.log(
            "%c[ITEMS UTILS]",
            "color:#03A9F4;font-weight:bold;",
            ...args
        );
    }
};