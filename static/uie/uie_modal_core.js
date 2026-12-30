/* ============================================================
   UIE MODAL STACK ENGINE (Backward-Compatible Upgrade)
   - Supports nested / stacked modals (push/pop)
   - Escape key closes ONLY the top-most modal
   - Dynamic z-index layering + safe body scroll lock
   - 100% compatible with legacy UIEModal.open() / UIEModal.close()
============================================================ */

(function () {
    const BASE_Z = 9000;
    const STEP_Z = 10;

    function buildFooter(footerEl, options, closeFn, getSubmitFn) {
        footerEl.innerHTML = "";
        if (typeof options.footer === "string") {
            footerEl.innerHTML = options.footer;
        } else if (Array.isArray(options.footer)) {
            options.footer.forEach(btn => {
                const el = document.createElement("button");
                el.type = btn.btnType || "button";
                el.textContent = btn.label || "";
                el.className = `uie-btn ${btn.type || "light"}`;

                if (btn.action === "close") {
                    el.onclick = () => closeFn();
                } else if (btn.action === "submit") {
                    el.onclick = () => {
                        const fn = getSubmitFn();
                        if (typeof fn === "function") fn();
                    };
                } else if (typeof btn.onClick === "function") {
                    el.onclick = () => btn.onClick(closeFn);
                }
                footerEl.appendChild(el);
            });
        } else if (options.actions) {
            footerEl.innerHTML = options.actions;
        }
    }

    function fillBody(bodyEl, options) {
        if (!bodyEl) return;
        if (typeof options.body === "string") {
            bodyEl.innerHTML = options.body;
        } else if (options.body instanceof HTMLElement) {
            bodyEl.innerHTML = "";
            bodyEl.appendChild(options.body);
        } else if (options.content) {
            bodyEl.innerHTML = options.content;
        } else {
            bodyEl.innerHTML = "";
        }
    }

    function lockScroll(locked) {
        document.documentElement.style.overflow = locked ? "hidden" : "";
        document.body.style.overflow = locked ? "hidden" : "";
    }

    const ModalEngine = {
        _stack: [],
        _isOpen: false,

        /**
         * Open a modal. If a modal is already open and options.stack !== false,
         * you can call UIEModal.push(options) to explicitly stack a child modal.
         * UIEModal.open(options) replaces the root modal to stay 100% compatible
         * with existing code.
         */
        open(options = {}) {
            if (options.stack === true) {
                return this.push(options);
            }
            // Close existing legacy root silently if re-opening
            if (this._stack.length > 0 && this._stack[0].isRoot) {
                this._destroyEntry(this._stack.shift(), true);
            }
            return this._createLayer(options, true);
        },

        /** Push a new stacked modal cleanly on top of any open modal. */
        push(options = {}) {
            return this._createLayer(options, false);
        },

        _createLayer(options, isRoot) {
            const zIndex = BASE_Z + (this._stack.length * STEP_Z);

            const overlay = document.createElement("div");
            overlay.className = "uie-modal-overlay";
            overlay.style.zIndex = String(zIndex);

            const layer = document.createElement("div");
            layer.className = "uie-modal-layer";
            layer.style.zIndex = String(zIndex + 1);
            layer.setAttribute("role", "dialog");
            layer.setAttribute("aria-modal", "true");

            const win = document.createElement("div");
            const size = options.size || "auto";
            win.className = `uie-modal-window uie-size-${size}`;
            const extraCls = options.class || options.cls || "";
            if (extraCls) {
                extraCls.split(/\s+/).filter(Boolean).forEach(c => win.classList.add(c));
            }

            const header = document.createElement("div");
            header.className = "uie-modal-header";

            const titleEl = document.createElement("div");
            titleEl.className = "uie-modal-title";
            titleEl.innerHTML = options.title || "";

            const closeBtn = document.createElement("button");
            closeBtn.type = "button";
            closeBtn.className = "uie-modal-close";
            closeBtn.setAttribute("aria-label", "إغلاق");
            closeBtn.textContent = "✖";

            header.appendChild(titleEl);
            header.appendChild(closeBtn);

            const bodyEl = document.createElement("div");
            bodyEl.className = "uie-modal-body";
            fillBody(bodyEl, options);

            const footerEl = document.createElement("div");
            footerEl.className = "uie-modal-footer";

            const entry = {
                isRoot,
                overlay,
                layer,
                win,
                onOpen: typeof options.onOpen === "function" ? options.onOpen : null,
                onClose: typeof options.onClose === "function" ? options.onClose : null,
                onSubmit: typeof options.onSubmit === "function" ? options.onSubmit : null,
            };

            const closeThis = () => this.closeEntry(entry);
            closeBtn.onclick = closeThis;
            buildFooter(footerEl, options, closeThis, () => entry.onSubmit);

            if (options.closeOnBg !== false) {
                layer.addEventListener("click", (e) => {
                    if (e.target === layer) closeThis();
                });
                overlay.addEventListener("click", closeThis);
            }

            win.appendChild(header);
            win.appendChild(bodyEl);
            if (footerEl.childNodes.length > 0 || footerEl.innerHTML.trim() !== "") {
                win.appendChild(footerEl);
            }
            layer.appendChild(win);

            document.body.appendChild(overlay);
            document.body.appendChild(layer);

            this._stack.push(entry);
            this._isOpen = true;
            lockScroll(true);

            requestAnimationFrame(() => {
                win.classList.add("uie-modal-open");
                if (entry.onOpen) {
                    try { entry.onOpen(layer); } catch (err) { console.error(err); }
                }
            });

            return closeThis;
        },

        closeEntry(entry) {
            const idx = this._stack.indexOf(entry);
            if (idx === -1) return;
            this._stack.splice(idx, 1);
            this._destroyEntry(entry, false);
        },

        _destroyEntry(entry, immediate) {
            entry.win.classList.remove("uie-modal-open");
            entry.overlay.classList.add("hidden");

            const finalize = () => {
                entry.overlay.remove();
                entry.layer.remove();
                if (this._stack.length === 0) {
                    this._isOpen = false;
                    lockScroll(false);
                }
                if (entry.onClose) {
                    try { entry.onClose(); } catch (err) { console.error(err); }
                }
            };

            if (immediate) {
                finalize();
            } else {
                setTimeout(finalize, 170);
            }
        },

        /** Close the top-most modal. */
        close() {
            if (this._stack.length === 0) return;
            const top = this._stack.pop();
            this._destroyEntry(top, false);
        },

        /** Close every open modal in the stack. */
        closeAll() {
            while (this._stack.length > 0) {
                const top = this._stack.pop();
                this._destroyEntry(top, true);
            }
        }
    };

    // Escape closes ONLY the top-most modal
    document.addEventListener("keydown", (e) => {
        if (e.key === "Escape" && ModalEngine._stack.length > 0) {
            ModalEngine.close();
        }
    });

    window.UIEModal = ModalEngine;
    window.openModal = undefined;
    window.closeModal = undefined;
})();