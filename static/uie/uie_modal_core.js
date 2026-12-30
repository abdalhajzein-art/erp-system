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
                el.className = `uie-btn ${btn.type || "light"}`;
                el.innerHTML = (btn.icon ? `<span class="uie-icon" data-icon="${btn.icon}"></span>` : "") + `<span>${btn.label || ""}</span>`;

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

    /* قفل التمرير مع تعويض عرض شريط التمرير على سطح المكتب (بلا قفزة تخطيطية) */
    function lockScroll(locked) {
        const doc = document.documentElement;
        if (locked) {
            if (!document.body.dataset.uieLock) {
                const gap = window.innerWidth - doc.clientWidth;
                document.body.dataset.uieLock = "1";
                document.body.dataset.uiePad = document.body.style.paddingInlineEnd || "";
                if (gap > 0) document.body.style.paddingInlineEnd = gap + "px";
            }
            doc.style.overflow = "hidden";
            document.body.style.overflow = "hidden";
        } else if (document.body.dataset.uieLock) {
            doc.style.overflow = "";
            document.body.style.overflow = "";
            document.body.style.paddingInlineEnd = document.body.dataset.uiePad || "";
            delete document.body.dataset.uieLock;
            delete document.body.dataset.uiePad;
        }
    }

    const FOCUSABLE = 'a[href], button:not([disabled]), input:not([disabled]):not([type="hidden"]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';

    function focusables(win) {
        return [...win.querySelectorAll(FOCUSABLE)].filter(el => el.offsetParent !== null || el === document.activeElement);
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
            win.tabIndex = -1;

            // مقبض السحب البصري في وضع الورقة السفلية (الجوال)
            const handle = document.createElement("div");
            handle.className = "uie-modal-handle";
            handle.setAttribute("aria-hidden", "true");
            const extraCls = options.class || options.cls || "";
            if (extraCls) {
                extraCls.split(/\s+/).filter(Boolean).forEach(c => win.classList.add(c));
            }

            const header = document.createElement("div");
            header.className = "uie-modal-header";

            const titleEl = document.createElement("div");
            titleEl.className = "uie-modal-title";
            titleEl.id = "uie-modal-title-" + zIndex;
            titleEl.innerHTML = options.title || "";
            layer.setAttribute("aria-labelledby", titleEl.id);

            const closeBtn = document.createElement("button");
            closeBtn.type = "button";
            closeBtn.className = "uie-modal-close uie-icon-btn";
            closeBtn.setAttribute("aria-label", "إغلاق");
            closeBtn.innerHTML = '<span class="uie-icon" data-icon="x"></span>';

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
            if (window.UIEIcons) window.UIEIcons.hydrate(footerEl);

            if (options.closeOnBg !== false) {
                layer.addEventListener("click", (e) => {
                    if (e.target === layer) closeThis();
                });
                overlay.addEventListener("click", closeThis);
            }

            win.appendChild(handle);
            win.appendChild(header);
            win.appendChild(bodyEl);
            if (footerEl.childNodes.length > 0 || footerEl.innerHTML.trim() !== "") {
                win.appendChild(footerEl);
            }
            layer.appendChild(win);

            // تذكّر العنصر المركّز عليه قبل الفتح لإرجاع التركيز عند الإغلاق
            entry.previouslyFocused = document.activeElement;

            document.body.appendChild(overlay);
            document.body.appendChild(layer);

            // حبس التركيز داخل النافذة (وصولية لوحة المفاتيح)
            layer.addEventListener("keydown", (e) => {
                if (e.key !== "Tab") return;
                const list = focusables(win);
                if (!list.length) { e.preventDefault(); win.focus(); return; }
                const first = list[0], last = list[list.length - 1];
                if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
                else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
            });

            this._stack.push(entry);
            this._isOpen = true;
            lockScroll(true);

            requestAnimationFrame(() => {
                win.classList.add("uie-modal-open");
                if (window.UIEIcons) window.UIEIcons.hydrate(win);
                const target = options.initialFocus ? win.querySelector(options.initialFocus) : null;
                (target || focusables(win)[0] || win).focus({ preventScroll: true });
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
                    // إرجاع التركيز إلى العنصر الذي فتح النافذة
                    const prev = entry.previouslyFocused;
                    if (prev && typeof prev.focus === "function" && document.contains(prev)) {
                        try { prev.focus({ preventScroll: true }); } catch (err) { /* تجاهل */ }
                    }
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