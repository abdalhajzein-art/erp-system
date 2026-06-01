/* ============================================================
   UIE Core — Unified Interface Engine
   النسخة الرسمية (Refined by Abd & Copilot)
============================================================ */

window.UIE = {

    /* ============================================================
       1) MODAL ENGINE (UIEModal Integration)
    ============================================================= */
    open(id, options = {}) {
        if (window.UIEModal) {
            UIEModal.open(id, options);
            if (UIE.events.onModalOpen) UIE.events.onModalOpen(id);
        }
    },

    close() {
        if (window.UIEModal) {
            UIEModal.close();
            if (UIE.events.onModalClose) UIE.events.onModalClose();
        }
    },

    setTitle(text) {
        if (window.UIEModal) UIEModal.setTitle(text);
    },

    setBody(html) {
        if (window.UIEModal) UIEModal.setBody(html);
    },

    setFooter(html) {
        if (window.UIEModal) UIEModal.setFooter(html);
    },

    /* ============================================================
       2) DROPDOWN ENGINE
    ============================================================= */
    toggleDropdown(id) {
        if (window.UIEDropdown) {
            UIEDropdown.toggle(id);
            if (UIE.events.onDropdownOpen) UIE.events.onDropdownOpen(id);
        }
    },

    closeAllDropdowns() {
        if (window.UIEDropdown) {
            UIEDropdown.closeAll();
            if (UIE.events.onDropdownClose) UIE.events.onDropdownClose();
        }
    },

    /* ============================================================
       3) LENS ENGINE
    ============================================================= */
    lens: {
        open(id) {
            const el = document.getElementById(id);
            if (el) el.classList.add("active");
        },

        close(id) {
            const el = document.getElementById(id);
            if (el) el.classList.remove("active");
        },

        render(id, html) {
            const el = document.getElementById(id);
            if (el) el.innerHTML = html;
        }
    },

    /* ============================================================
       4) TOAST ENGINE (Advanced)
    ============================================================= */
    toast: {

        _ensureContainer() {
            let c = document.querySelector(".uie-toast-container");
            if (!c) {
                c = document.createElement("div");
                c.className = "uie-toast-container";
                document.body.appendChild(c);
            }
            return c;
        },

        _create(type, message) {
            const container = this._ensureContainer();

            const toast = document.createElement("div");
            toast.className = `uie-toast ${type}`;

            toast.innerHTML = `
                <div class="icon">${
                    type === "success" ? "✔️" :
                    type === "error"   ? "❌" :
                    type === "info"    ? "ℹ️" :
                    type === "warning" ? "⚠️" : ""
                }</div>
                <div class="text">${message}</div>
            `;

            container.appendChild(toast);

            // Show animation
            setTimeout(() => toast.classList.add("show"), 10);

            // Auto-remove
            setTimeout(() => {
                toast.classList.remove("show");
                setTimeout(() => toast.remove(), 250);
            }, 3500);
        },

        success(msg) { this._create("success", msg); },
        error(msg)   { this._create("error", msg); },
        info(msg)    { this._create("info", msg); },
        warning(msg) { this._create("warning", msg); }
    },

    /* ============================================================
       5) ANIMATIONS
    ============================================================= */
    animate: {
        fadeIn(el, duration = 200) {
            if (!el) return;
            el.style.opacity = 0;
            el.style.display = "block";
            setTimeout(() => el.style.transition = `opacity ${duration}ms`, 10);
            setTimeout(() => el.style.opacity = 1, 20);
        },

        fadeOut(el, duration = 200) {
            if (!el) return;
            el.style.transition = `opacity ${duration}ms`;
            el.style.opacity = 0;
            setTimeout(() => el.style.display = "none", duration);
        },

        slideDown(el, duration = 200) {
            if (!el) return;
            el.style.height = "0px";
            el.style.overflow = "hidden";
            el.style.display = "block";
            const full = el.scrollHeight + "px";
            setTimeout(() => {
                el.style.transition = `height ${duration}ms`;
                el.style.height = full;
            }, 10);
        },

        slideUp(el, duration = 200) {
            if (!el) return;
            el.style.transition = `height ${duration}ms`;
            el.style.height = "0px";
            setTimeout(() => el.style.display = "none", duration);
        }
    },

    /* ============================================================
       6) FORMS
    ============================================================= */
    form: {
        serialize(form) {
            const data = {};
            new FormData(form).forEach((v, k) => data[k] = v);
            return data;
        },

        reset(form) {
            if (form) form.reset();
        },

        validate(form) {
            return form ? form.checkValidity() : false;
        }
    },

    /* ============================================================
       7) UTILS
    ============================================================= */
    utils: {
        qs(s) { return document.querySelector(s); },
        qsa(s) { return document.querySelectorAll(s); },

        on(el, event, fn) {
            if (typeof el === "string") el = document.querySelector(el);
            if (el) el.addEventListener(event, fn);
        },

        debounce(fn, delay = 300) {
            let t;
            return (...args) => {
                clearTimeout(t);
                t = setTimeout(() => fn(...args), delay);
            };
        },

        uuid() {
            return "xxxx-4xxx-yxxx".replace(/[xy]/g, c => {
                const r = Math.random() * 16 | 0;
                return (c === "x" ? r : (r & 0x3 | 0x8)).toString(16);
            });
        }
    },

    /* ============================================================
       8) EVENTS (Hooks)
    ============================================================= */
    events: {
        onModalOpen: null,
        onModalClose: null,
        onDropdownOpen: null,
        onDropdownClose: null
    },

    /* ============================================================
       9) LAYOUT ENGINE (UIELayout Integration)
    ============================================================= */
    layout: {
        toggleSidebar() {
            if (window.UIELayout) UIELayout.toggleSidebar();
        },
        overlay(show) {
            if (window.UIELayout) UIELayout.overlay(show);
        }
    }
};