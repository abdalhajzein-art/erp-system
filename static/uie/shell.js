/* ============================================================================
   DNA ERP — Shell behaviour (UIE 2.0)
   ----------------------------------------------------------------------------
   - درج تنقّح موحّد (فتح/إغلاق/خلفية/Escape/قفل تمرير/إرجاع التركيز)
   - تمييز الرابط النشط في الشريط الجانبي والتنقل السفلي تلقائياً
   - alert() الأصلي ← تنبيه النظام الموحّد (بلا حظر، وبلا إيموجي)
   - UIE.confirm(): بديل وعدٍ (Promise) لـ confirm() الأصلي
   - UIE.loadScript(): تحميل كسول للمكتبات الثقيلة (ExcelJS …)
   يعتمد على: tokens.css, shell.css, icons.js, uie/uie_modal_core.js, uie/uie_core.js
============================================================================ */
(function () {
    "use strict";
    const UIE = (window.UIE = window.UIE || {});

    /* ---------------------------------------------------------------
       Helpers
    --------------------------------------------------------------- */
    const escapeHtml = (s) => String(s ?? "")
        .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;").replace(/'/g, "&#39;");

    UIE.escapeHtml = escapeHtml;

    /** تحميل ملف JavaScript مرة واحدة فقط عند الحاجة */
    const _loaded = {};
    UIE.loadScript = function (src) {
        if (_loaded[src]) return _loaded[src];
        _loaded[src] = new Promise((resolve, reject) => {
            const s = document.createElement("script");
            s.src = src;
            s.async = true;
            s.onload = () => resolve();
            s.onerror = () => { delete _loaded[src]; reject(new Error("failed to load " + src)); };
            document.head.appendChild(s);
        });
        return _loaded[src];
    };

    /* ---------------------------------------------------------------
       Toast — واجهة واحدة (تعتمد على UIE.toast الموجودة إن وُجدت)
    --------------------------------------------------------------- */
    const TOAST_ICON = { success: "check-circle", error: "x-circle", info: "info", warning: "alert-triangle" };
    function toast(type, message) {
        type = TOAST_ICON[type] ? type : "info";
        const html = '<span class="uie-icon" data-icon="' + TOAST_ICON[type] + '"></span><div class="text">' + escapeHtml(message) + "</div>";
        if (UIE.toast && typeof UIE.toast._create === "function") {
            // نستخدم محرك التنبيهات القائم لكن بمحتوى آمن وأيقونة موحّدة
            const container = document.querySelector(".uie-toast-container") || (() => {
                const c = document.createElement("div");
                c.className = "uie-toast-container";
                document.body.appendChild(c);
                return c;
            })();
            const el = document.createElement("div");
            el.className = "uie-toast " + type;
            el.setAttribute("role", type === "error" ? "alert" : "status");
            el.innerHTML = html;
            container.appendChild(el);
            if (window.UIEIcons) window.UIEIcons.hydrate(el);
            requestAnimationFrame(() => el.classList.add("show"));
            setTimeout(() => { el.classList.remove("show"); setTimeout(() => el.remove(), 260); }, 3600);
            return el;
        }
        if (UIE.toast && typeof UIE.toast[type] === "function") { UIE.toast[type](message); return null; }
        return null;
    }
    UIE.notify = { success: (m) => toast("success", m), error: (m) => toast("error", m), info: (m) => toast("info", m), warning: (m) => toast("warning", m) };

    /* ---------------------------------------------------------------
       alert() الأصلي ← تنبيه النظام
       (تنبيه المتصفح يحجب الواجهة ويظهر بأسلوب مختلف على كل جهاز.
        alert لا يُرجع قيمة، فالاستبدال آمن لكل مواضع الاستدعاء الحالية.)
    --------------------------------------------------------------- */
    const nativeAlert = window.alert;
    window.alert = function (message) {
        if (message === undefined || message === "") return;
        toast(/خطأ|فشل|error|fail/i.test(String(message)) ? "error" : "info", message);
    };
    UIE.nativeAlert = nativeAlert; // إن لزم الأمر التنبيه الأصلي

    /* ---------------------------------------------------------------
       UIE.confirm — نافذة تأكيد موحّدة تُرجع Promise<boolean>
    --------------------------------------------------------------- */
    UIE.prompt = function (opts) {
        opts = typeof opts === "string" ? { message: opts } : (opts || {});
        return new Promise((resolve) => {
            const M = window.UIEModal;
            if (!M || typeof M.open !== "function") {
                resolve(window.prompt(opts.message || ""));
                return;
            }
            let settled = false;
            const done = (val) => {
                if (settled) return;
                settled = true;
                resolve(val);
            };
            const inputId = "uie-prompt-input-" + Date.now();
            const safeMsg = String(opts.message || "أدخل القيمة:")
                .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
            const safeVal = String(opts.defaultValue || "")
                .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/"/g, "&quot;");
            const submit = () => {
                const el = document.getElementById(inputId);
                const val = el ? el.value : "";
                if (typeof M.close === "function") M.close();
                done(val);
            };
            M.open({
                title: opts.title || "إدخال بيانات",
                size: "sm",
                closeOnBg: false,
                body: `<div style="display:grid;gap:10px;padding:4px 0;">
                    <label for="${inputId}" style="font-size:13px;color:#cbd5e1;">${safeMsg}</label>
                    <input id="${inputId}" class="uie-input" type="text" value="${safeVal}" placeholder="${opts.placeholder || ""}" autofocus>
                </div>`,
                footer: [
                    { label: opts.cancelLabel || "إلغاء", type: "light", onClick: () => { if (typeof M.close === "function") M.close(); done(null); } },
                    { label: opts.okLabel || "تأكيد", type: "primary", onClick: submit }
                ],
                onClose: () => done(null)
            });
            setTimeout(() => {
                const el = document.getElementById(inputId);
                if (el) {
                    el.focus();
                    el.addEventListener("keydown", (e) => {
                        if (e.key === "Enter") { e.preventDefault(); submit(); }
                        if (e.key === "Escape") { if (typeof M.close === "function") M.close(); done(null); }
                    });
                }
            }, 30);
        });
    };

    UIE.confirm = function (opts) {
        opts = typeof opts === "string" ? { message: opts } : (opts || {});
        return new Promise((resolve) => {
            const M = window.UIEModal;
            if (!M || typeof M.open !== "function") {
                // تراجع آمن: confirm الأصلي إن لم يكن محرك المودالات جاهزاً
                resolve(window.confirm(opts.message || ""));
                return;
            }
            const icon = opts.danger ? "alert-triangle" : "help-circle";
            let decided = false;
            const done = (val) => { if (decided) return; decided = true; resolve(val); };
            const body =
                '<div class="uie-cluster" style="justify-content:flex-start">' +
                '<span class="uie-icon uie-icon-lg" data-icon="' + icon + '" style="color:var(--' + (opts.danger ? "danger" : "info") + '-fg)"></span>' +
                '<p style="margin:0;flex:1 1 200px">' + escapeHtml(opts.message || "") + "</p></div>";
            const close = M.open({
                title: escapeHtml(opts.title || "تأكيد"),
                size: "sm",
                body,
                footer: [
                    { label: opts.cancelText || "إلغاء", type: "light", action: "close", onClick: () => done(false) },
                    { label: opts.confirmText || "تأكيد", type: opts.danger ? "danger" : "primary", onClick: (c) => { done(true); c(); } }
                ],
                onClose: () => done(false)
            });
            void close;
        });
    };

    /** إنشاء رسم Chart.js بأمان: يُتلف أي رسم سابق على نفس اللوحة أولاً */
    UIE.chart = function (ctx, config) {
        if (!window.Chart) return null;
        try {
            const prev = Chart.getChart && Chart.getChart(ctx);
            if (prev) prev.destroy();
        } catch (e) { /* متجاهل */ }
        return new Chart(ctx, config);
    };

    /* ---------------------------------------------------------------
       Drawer — آلية واحدة للتنقّل
    --------------------------------------------------------------- */
    const Drawer = {
        open() {
            document.body.classList.add("nav-open", "sidebar-open");
            const btn = document.querySelector("[data-nav-toggle]");
            if (btn) { btn.classList.add("is-open"); btn.setAttribute("aria-expanded", "true"); }
            const first = document.querySelector("#sidebar a, #sidebar button");
            if (first) setTimeout(() => first.focus({ preventScroll: true }), 60);
        },
        close() {
            if (!document.body.classList.contains("nav-open")) return;
            document.body.classList.remove("nav-open", "sidebar-open");
            const btn = document.querySelector("[data-nav-toggle]");
            if (btn) { btn.classList.remove("is-open"); btn.setAttribute("aria-expanded", "false"); btn.focus({ preventScroll: true }); }
        },
        toggle() {
            document.body.classList.contains("nav-open") ? this.close() : this.open();
        },
        get isDesktop() { return window.matchMedia("(min-width: 1024px)").matches; }
    };
    UIE.drawer = Drawer;

    function bindDrawer() {
        document.querySelectorAll("[data-nav-toggle]").forEach(btn => {
            btn.setAttribute("aria-expanded", "false");
            btn.setAttribute("aria-controls", "sidebar");
            btn.addEventListener("click", (e) => { e.preventDefault(); Drawer.toggle(); });
        });
        const overlay = document.getElementById("uie-overlay");
        if (overlay) overlay.addEventListener("click", () => Drawer.close());
        document.addEventListener("keydown", (e) => {
            if (e.key === "Escape" && document.body.classList.contains("nav-open")) Drawer.close();
        });
        // اختيار رابط من الدرج على الجوال يغلقه
        document.querySelectorAll("#sidebar a").forEach(a => {
            a.addEventListener("click", () => { if (!Drawer.isDesktop) Drawer.close(); });
        });
        // العودة لسطح المكتب تُلغي حالة القفل
        window.matchMedia("(min-width: 1024px)").addEventListener("change", (e) => { if (e.matches) Drawer.close(); });
    }

    /* ---------------------------------------------------------------
       Active link — تمييز الصفحة الحالية في كل عناصر التنقل
    --------------------------------------------------------------- */
    function markActive() {
        let path = location.pathname.replace(/\/+$/, "") || "/";
        const navLinks = document.querySelectorAll("#sidebar a[href], .uie-bottomnav a[href]");
        let best = null, bestLen = -1;
        navLinks.forEach(a => {
            const href = (a.getAttribute("href") || "").split("?")[0].replace(/\/+$/, "");
            if (!href || href.startsWith("http") || href === "/auth/logout" || href.startsWith("/lang/")) return;
            if (href === path || path.startsWith(href + "/")) {
                // أطول تطابق يفوز (المحاسبة/القيود قبل المحاسبة)
                if (href.length > bestLen) { bestLen = href.length; best = a; }
            }
        });
        if (!best && path === "/") best = document.querySelector('#sidebar a[href="/dashboard"]');
        if (best) {
            best.classList.add("is-active");
            best.setAttribute("aria-current", "page");
            const sub = best.closest(".submenu");
            if (sub) {
                sub.classList.add("open");
                const parent = document.querySelector('[data-target="' + sub.id + '"]');
                if (parent) { parent.classList.add("is-active"); parent.setAttribute("aria-expanded", "true"); }
            }
        }
        navLinks.forEach(a => {
            const href = (a.getAttribute("href") || "").replace(/\/+$/, "");
            if (best && (href === (best.getAttribute("href") || "").replace(/\/+$/, ""))) a.classList.add("is-active");
        });
    }

    /* ---------------------------------------------------------------
       Submenus — فتح/إغلاق بسيط مع aria-expanded
    --------------------------------------------------------------- */
    function bindSubmenus() {
        document.querySelectorAll(".menu-parent.has-sub[data-target]").forEach(parent => {
            const sub = document.getElementById(parent.getAttribute("data-target"));
            if (!sub) return;
            parent.setAttribute("aria-expanded", sub.classList.contains("open") ? "true" : "false");
            parent.addEventListener("click", (e) => {
                e.preventDefault();
                const open = sub.classList.toggle("open");
                parent.setAttribute("aria-expanded", open ? "true" : "false");
            });
        });
    }

    /* ---------------------------------------------------------------
       Emoji migration aid — يحوّل الإيموجي المعروفة داخل عناصر محددة
       إلى أيقونات النظام (يُستخدم تدريجياً، ليس تلقائياً على كل الصفحة).
    --------------------------------------------------------------- */
    UIE.replaceEmoji = function (root) {
        const map = window.UIEIcons ? window.UIEIcons.EMOJI_MAP : {};
        const walker = document.createTreeWalker(root || document.body, NodeFilter.SHOW_TEXT);
        const targets = [];
        while (walker.nextNode()) {
            const node = walker.currentNode;
            if (node.parentElement.closest("script,style,textarea")) continue;
            for (const key of Object.keys(map)) {
                if (node.nodeValue.includes(key)) { targets.push(node); break; }
            }
        }
        targets.forEach(node => {
            const frag = document.createDocumentFragment();
            let text = node.nodeValue;
            const keys = Object.keys(map).sort((a, b) => b.length - a.length);
            while (text.length) {
                let hit = null;
                for (const key of keys) {
                    const i = text.indexOf(key);
                    if (i !== -1 && (hit === null || i < hit.i)) hit = { i, key };
                }
                if (!hit) { frag.appendChild(document.createTextNode(text)); break; }
                if (hit.i > 0) frag.appendChild(document.createTextNode(text.slice(0, hit.i)));
                const span = document.createElement("span");
                span.className = "uie-icon";
                span.setAttribute("data-icon", map[hit.key]);
                frag.appendChild(span);
                text = text.slice(hit.i + hit.key.length);
            }
            node.parentNode.replaceChild(frag, node);
        });
        if (window.UIEIcons) window.UIEIcons.hydrate(root || document.body);
        return targets.length;
    };

    /* ---------------------------------------------------------------
       Boot
    --------------------------------------------------------------- */
    /* ---------------------------------------------------------------
       Page header shim — صفحة واحدة = رأس واحد
       الصفحات التي بلا أي عنوان (تقارير، إعدادات فرعية، نماذج مستقلة)
       ترث رأساً موحّداً من اسم الرابط النشط في القائمة الجانبية.
    --------------------------------------------------------------- */
    function ensurePageHeader() {
        const main = document.querySelector("main.main-content");
        if (!main) return;
        if (document.body.classList.contains("welcome-page")) return;
        if (main.querySelector(".page-title, .uie-title, .dna-exec-head, h1, .card-title, .modal-title, .section-title")) return;
        const active = document.querySelector("#sidebar a.is-active, .uie-bottomnav a.is-active");
        if (!active) return;
        const text = (active.textContent || "").trim();
        if (!text) return;
        const head = document.createElement("div");
        head.className = "uie-header";
        head.setAttribute("data-uie-shim", "header");
        head.innerHTML = `<h1 class="uie-title">${text}</h1>`;
        const brand = main.querySelector(".system-brand-corner");
        const anchor = brand ? brand.nextSibling : main.firstChild;
        main.insertBefore(head, anchor && anchor.parentNode === main ? anchor : main.firstChild);
    }

    function boot() {
        try { bindDrawer(); } catch (e) { console.error("[UIE] drawer", e); }
        try { markActive(); } catch (e) { console.error("[UIE] active", e); }
        try { ensurePageHeader(); } catch (e) { console.error("[UIE] header", e); }
        // Submenus toggled inline in sidebar.html (single source of truth)
    }
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
    else boot();
})();
