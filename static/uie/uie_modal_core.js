/* ============================================================
   UIE MODAL CORE — NEW ENGINE (FULL UPGRADE)
============================================================ */

window.UIEModal = {

    _isOpen: false,
    _onOpen: null,
    _onClose: null,
    _onSubmit: null,
    _bgHandler: null,
    _currentClass: null,

    open(options = {}) {
        const modal = document.getElementById("uie-modal");
        const overlay = document.getElementById("uie-modal-overlay");
        const win = modal?.querySelector(".uie-modal-window");

        if (!modal || !overlay || !win) return;

        /* SIZE */
        const size = options.size || "auto";
        win.classList.remove(
            "uie-size-sm", "uie-size-md", "uie-size-lg",
            "uie-size-xl", "uie-size-auto"
        );
        win.classList.add(`uie-size-${size}`);

        /* CUSTOM CLASS */
        const cls = options.class || options.cls || "";
        if (this._currentClass) win.classList.remove(this._currentClass);
        if (cls) {
            win.classList.add(cls);
            this._currentClass = cls;
        } else {
            this._currentClass = null;
        }

        /* TITLE */
        const t = modal.querySelector("#uie-modal-title");
        if (t) t.innerHTML = options.title || "";

        /* BODY */
        const b = modal.querySelector("#uie-modal-body");
        if (b) {
            if (typeof options.body === "string") {
                b.innerHTML = options.body;
            } else if (options.body instanceof HTMLElement) {
                b.innerHTML = "";
                b.appendChild(options.body);
            } else if (options.content) {
                b.innerHTML = options.content;
            } else {
                b.innerHTML = "";
            }
        }

        /* ============================================================
           FOOTER — FULL SUPPORT
        ============================================================ */
        const f = modal.querySelector("#uie-modal-footer");
        f.innerHTML = "";

        /* 🔥 1) footer كنص HTML */
        if (typeof options.footer === "string") {
            f.innerHTML = options.footer;
        }

        /* 🔥 2) footer كمصفوفة أزرار */
        else if (Array.isArray(options.footer)) {
            options.footer.forEach(btn => {
                const el = document.createElement("button");
                el.textContent = btn.label || "";
                el.className = `uie-btn ${btn.type || "light"}`;

                if (btn.action === "close") {
                    el.onclick = () => this.close();
                } else if (btn.action === "submit") {
                    el.onclick = () => {
                        if (typeof this._onSubmit === "function") this._onSubmit();
                    };
                } else if (typeof btn.onClick === "function") {
                    el.onclick = () => btn.onClick();
                }

                f.appendChild(el);
            });
        }

        /* 🔥 3) دعم actions القديمة */
        else if (options.actions) {
            f.innerHTML = options.actions;
        }

        /* CALLBACKS */
        this._onOpen = typeof options.onOpen === "function" ? options.onOpen : null;
        this._onClose = typeof options.onClose === "function" ? options.onClose : null;
        this._onSubmit = typeof options.onSubmit === "function" ? options.onSubmit : null;

        /* SHOW */
        modal.classList.remove("hidden");
        overlay.classList.remove("hidden");
        win.classList.add("uie-modal-open");
        this._isOpen = true;

        /* DISABLE PAGE SCROLL */
        document.documentElement.style.overflow = "hidden";
        document.body.style.overflow = "hidden";

        /* BACKGROUND CLICK */
        const closeOnBg = options.closeOnBg !== false;
        if (this._bgHandler) overlay.removeEventListener("click", this._bgHandler);
        this._bgHandler = () => { if (closeOnBg) this.close(); };
        overlay.addEventListener("click", this._bgHandler);

        /* onOpen */
        if (this._onOpen) try { this._onOpen(); } catch {}
    },

    close() {
        if (!this._isOpen) return;

        const modal = document.getElementById("uie-modal");
        const overlay = document.getElementById("uie-modal-overlay");
        const win = modal?.querySelector(".uie-modal-window");

        if (!modal || !overlay || !win) return;

        win.classList.remove("uie-modal-open");
        overlay.classList.add("hidden");
        this._isOpen = false;

        setTimeout(() => {
            modal.classList.add("hidden");

            if (this._currentClass) {
                win.classList.remove(this._currentClass);
                this._currentClass = null;
            }

            if (this._bgHandler) {
                overlay.removeEventListener("click", this._bgHandler);
                this._bgHandler = null;
            }

            document.documentElement.style.overflow = "";
            document.body.style.overflow = "";

            if (this._onClose) try { this._onClose(); } catch {}

            this._onOpen = null;
            this._onClose = null;
            this._onSubmit = null;

        }, 160);
    }
};

/* REMOVE OLD ENGINE COMPLETELY */
window.openModal = undefined;
window.closeModal = undefined;