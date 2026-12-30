/* ============================================================
   USER PERMISSIONS — إدارة مستخدم (أدوار + صلاحيات)  ·  UIE 2.0
------------------------------------------------------------
   نموذج العرض: الدور أولاً، والاستثناء الفردي استثناء واضح لا قاعدة.
     effective = (صلاحيات الأدوار ∪ استثناءات المنح) − استثناءات المنع
   - كل صف يبيّن مصدر الصلاحية: «موروث من الدور» أو «استثناء».
   - التغيير يُطبَّق فوراً ويُحدَّث الصف في مكانه (بلا إعادة رسم للقائمة).
   - تجميع حسب الوحدة + بحث + فلتر (الكل / فعّالة / استثناءات).
   API:
     GET  /api/user-permissions/full/<id>
     POST /api/user-permissions/<id>/set {permission_code, allow}
     POST /api/user-permissions/<id>/reset
     POST /api/userroles/assign/<id> {role_id}
============================================================ */

window.UserPermissions = {

    cache: { full: null, currentRole: null, userId: null, filter: "all", search: "" },

    GROUP_AR: {
        dashboard: "لوحة التحكم", customers: "العملاء", suppliers: "الموردون", items: "المنتجات",
        sales_orders: "أوامر البيع", sales: "المبيعات", purchase_orders: "أوامر الشراء", purchase: "المشتريات",
        inventory: "المخزون", stock: "المخزون", warehouses: "المستودعات", accounting: "المحاسبة",
        expenses: "المصاريف", hr: "الموارد البشرية", users: "المستخدمون", roles: "الأدوار",
        permissions: "الصلاحيات", userroles: "أدوار المستخدمين", rolepermissions: "صلاحيات الأدوار",
        settings: "الإعدادات", reports: "التقارير", notifications: "الإشعارات", pos: "نقطة البيع",
        billing: "الفوترة والاشتراكات", system_owner: "مالك النظام", compliance: "الامتثال الضريبي",
        tax: "الامتثال الضريبي", logs: "السجلات", behavior: "سلوك المستخدمين", files: "الملفات",
        profile: "الملف الشخصي", shipments: "الشحن والتسليم", tenants: "الشركات", sessions: "الجلسات"
    },

    /* ============================================================
       API
    ============================================================ */
    api: {
        _json(r) {
            if (!r.ok) {
                const err = new Error("http_" + r.status);
                err.status = r.status;
                throw err;
            }
            return r.json();
        },

        async getFull(userId) {
            const r = await fetch(`/api/user-permissions/full/${userId}`, { credentials: "include" });
            return this._json(r);
        },

        async assignRole(userId, roleId) {
            const r = await fetch(`/api/userroles/assign/${userId}`, {
                method: "POST",
                credentials: "include",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ role_id: roleId })
            });
            return this._json(r);
        },

        async setOverride(userId, code, allow) {
            const r = await fetch(`/api/user-permissions/${userId}/set`, {
                method: "POST",
                credentials: "include",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ permission_code: code, allow })
            });
            return this._json(r);
        },

        async resetOverrides(userId) {
            const r = await fetch(`/api/user-permissions/${userId}/reset`, {
                method: "POST",
                credentials: "include"
            });
            return this._json(r);
        }
    },

    /* ============================================================
       HELPERS
    ============================================================ */
    esc(s) {
        return String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
    },

    permLabel(p) { return p.arabic_name || p.name || p.code; },
    permGroup(p) { return p.group || "other"; },
    groupLabel(g) { return this.GROUP_AR[g] || g; },

    initials(name) {
        const parts = String(name || "?").trim().split(/\s+/);
        return (parts[0][0] || "") + (parts[1] ? parts[1][0] : "");
    },

    stateOf(code) {
        const f = this.cache.full;
        const inherited = f.inherited_permissions.includes(code);
        const effective = f.effective_permissions.includes(code);
        const added = f.overrides.added.includes(code);
        const removed = f.overrides.removed.includes(code);
        return { inherited, effective, added, removed, exception: added || removed };
    },

    /* ============================================================
       RENDER — رأس المودال
    ============================================================ */
    renderHead() {
        const f = this.cache.full;
        const u = f.user || {};
        const userRoles = f.user_roles && f.user_roles.length
            ? f.user_roles
            : (f.roles || []).filter(r => r.id === f.role_id);
        const exc = f.overrides.added.length + f.overrides.removed.length;
        return `
            <div class="upm-avatar" aria-hidden="true">${this.esc(this.initials(u.name))}</div>
            <div class="upm-id">
                <div class="upm-name">${this.esc(u.name)}</div>
                <div class="upm-meta">
                    <span class="uie-badge ${u.is_active === false ? "warning" : "success"}">
                        <span class="uie-dot uie-dot-${u.is_active === false ? "warning" : "success"}"></span>
                        ${u.is_active === false ? "معطّل" : "نشط"}
                    </span>
                    ${userRoles.length
                        ? userRoles.map(r => `<span class="uie-badge primary">${this.esc(r.arabic_name || r.name)}</span>`).join("")
                        : `<span class="uie-badge muted">بلا دور</span>`}
                    ${exc ? `<span class="uie-badge info" id="upm-exc-badge">${exc} استثناء</span>` : ""}
                </div>
                ${u.email ? `<div class="upm-email">${this.esc(u.email)}</div>` : ""}
            </div>`;
    },

    /* ============================================================
       RENDER — قسم الدور
    ============================================================ */
    renderRoleTab() {
        const f = this.cache.full;
        const exc = f.overrides.added.length + f.overrides.removed.length;
        const canEditRolePerms = !!window.CAN_EDIT_ROLE_PERMS;
        const inherited = f.inherited_permissions;

        const groups = {};
        inherited.forEach(code => {
            const p = f.all_permissions.find(x => x.code === code);
            const g = p ? this.permGroup(p) : "other";
            (groups[g] = groups[g] || []).push(p ? this.permLabel(p) : code);
        });

        return `
            <section class="upm-section">
                <div class="upm-section-title">
                    <span class="uie-icon" data-icon="briefcase"></span>
                    الدور الوظيفي
                    <span class="uie-muted">${(f.roles || []).length} أدوار متاحة</span>
                </div>
                <div class="upm-roles" role="radiogroup" aria-label="اختيار الدور">
                    ${(f.roles || []).map(r => `
                        <label class="upm-role ${r.id === f.role_id ? "is-active" : ""}">
                            <input type="radio" name="upm-role" value="${r.id}" ${r.id === f.role_id ? "checked" : ""}>
                            <span class="upm-role-check"><span class="uie-icon uie-icon-sm" data-icon="check"></span></span>
                            <span class="upm-role-name">${this.esc(r.arabic_name || r.name)}</span>
                        </label>
                    `).join("") || `<div class="uie-empty"><span class="uie-icon" data-icon="briefcase"></span><div class="uie-empty-title">لا توجد أدوار بعد</div><div class="uie-empty-text">أنشئ دوراً من صفحة الأدوار أولاً.</div></div>`}
                </div>
                ${!window.CAN_ASSIGN_ROLES ? `<p class="uie-hint">ليست لديك صلاحية تغيير الأدوار — العرض للقراءة فقط.</p>` : ""}
            </section>

            ${exc ? `
            <div class="upm-alert">
                <span class="uie-icon" data-icon="alert-triangle"></span>
                <div>لهذا المستخدم <strong>${exc}</strong> استثناء فردي. تغيير الدور قد يجعل بعضها زائداً عن الحاجة.</div>
                <button type="button" class="uie-btn small" data-upm-action="review-exceptions">مراجعة</button>
            </div>` : ""}

            <section class="upm-section">
                <div class="upm-section-title">
                    <span class="uie-icon" data-icon="shield-check"></span>
                    صلاحيات الدور
                    <span class="uie-badge muted">${inherited.length}</span>
                </div>
                <p class="uie-hint">تُمنح تلقائياً مع الدور لكل من يحمله. لتعديلها عدّل الدور نفسه.</p>
                <div class="upm-groups">
                    ${Object.keys(groups).sort().map(g => `
                        <details class="upm-group" open>
                            <summary>
                                <span class="upm-group-name">${this.esc(this.groupLabel(g))}</span>
                                <span class="uie-badge muted">${groups[g].length}</span>
                                <span class="uie-icon uie-icon-sm upm-chev" data-icon="chevron-down"></span>
                            </summary>
                            <div class="upm-group-body">
                                ${groups[g].sort().map(n => `<div class="upm-inherited"><span class="uie-icon uie-icon-sm" data-icon="check"></span>${this.esc(n)}</div>`).join("")}
                            </div>
                        </details>
                    `).join("") || `<div class="uie-muted">هذا الدور لا يمنح صلاحيات.</div>`}
                </div>
                ${canEditRolePerms && f.role_id ? `
                <a class="uie-btn uie-btn-block" href="/rolepermissions/" style="margin-top:12px">
                    <span class="uie-icon" data-icon="pencil"></span> تعديل صلاحيات الدور
                </a>` : ""}
            </section>`;
    },

    /* ============================================================
       RENDER — قسم الصلاحيات
    ============================================================ */
    renderPermissionsTab() {
        const f = this.cache.full;
        const groups = {};
        f.all_permissions.forEach(p => {
            const g = this.permGroup(p);
            (groups[g] = groups[g] || []).push(p);
        });
        const order = Object.keys(groups).sort((a, b) => this.groupLabel(a).localeCompare(this.groupLabel(b), "ar"));

        return `
            <div class="upm-toolbar">
                <label class="upm-search">
                    <span class="uie-icon uie-icon-sm" data-icon="search"></span>
                    <input type="search" id="permSearch" class="uie-input" placeholder="ابحث باسم الصلاحية أو الرمز…" autocomplete="off" value="${this.esc(this.cache.search)}">
                </label>
                <div class="uie-segmented upm-filter" role="tablist" aria-label="فلتر الصلاحيات">
                    <button type="button" role="tab" data-filter="all" class="${this.cache.filter === "all" ? "is-active" : ""}">الكل <span data-count="all"></span></button>
                    <button type="button" role="tab" data-filter="active" class="${this.cache.filter === "active" ? "is-active" : ""}">فعّالة <span data-count="active"></span></button>
                    <button type="button" role="tab" data-filter="exception" class="${this.cache.filter === "exception" ? "is-active" : ""}">استثناءات <span data-count="exception"></span></button>
                </div>
            </div>

            <div id="permissionsList" class="upm-groups">
                ${order.map(g => `
                    <details class="upm-group upm-perm-group" data-group="${this.esc(g)}" open>
                        <summary>
                            <span class="upm-group-name">${this.esc(this.groupLabel(g))}</span>
                            <span class="uie-badge muted" data-group-count="${this.esc(g)}"></span>
                            <span class="uie-icon uie-icon-sm upm-chev" data-icon="chevron-down"></span>
                        </summary>
                        <div class="upm-group-body">
                            ${groups[g].map(p => this.renderPermRow(p)).join("")}
                        </div>
                    </details>
                `).join("")}
            </div>
            <div class="uie-empty" id="permEmpty" hidden>
                <span class="uie-icon" data-icon="search"></span>
                <div class="uie-empty-title">لا نتائج مطابقة</div>
                <div class="uie-empty-text">جرّب كلمة أخرى أو غيّر الفلتر.</div>
            </div>`;
    },

    renderPermRow(p) {
        const s = this.stateOf(p.code);
        const badge = s.added
            ? `<span class="uie-badge success"><span class="uie-dot uie-dot-success"></span>استثناء: منح</span>`
            : s.removed
                ? `<span class="uie-badge danger"><span class="uie-dot uie-dot-danger"></span>استثناء: منع</span>`
                : s.inherited
                    ? `<span class="uie-badge muted">موروث من الدور</span>`
                    : `<span class="uie-badge muted">غير ممنوحة</span>`;
        const locked = p.sensitive;
        return `
            <div class="upm-perm ${s.effective ? "is-on" : ""} ${s.exception ? "is-exception" : ""}" data-code="${this.esc(p.code)}">
                <div class="upm-perm-text">
                    <div class="upm-perm-name">${this.esc(this.permLabel(p))} ${locked ? '<span class="uie-icon uie-icon-sm" data-icon="lock" title="صلاحية حسّاسة — تُدار من الدور فقط"></span>' : ""}</div>
                    <div class="upm-perm-code">${this.esc(p.code)}${p.description ? ` · ${this.esc(p.description)}` : ""}</div>
                    <div class="upm-perm-badges">${badge}</div>
                </div>
                <button type="button" role="switch" aria-checked="${s.effective}" aria-label="${this.esc(this.permLabel(p))}" class="upm-switch ${s.effective ? "is-on" : ""}" data-code="${this.esc(p.code)}" ${locked ? "disabled" : ""}>
                    <span class="upm-switch-thumb"></span>
                </button>
            </div>`;
    },

    /* ============================================================
       MODAL CONTROLLER
    ============================================================ */
    modal: {

        async open(userId) {
            UserPermissions.cache.userId = userId;

            // افتح فوراً بهيكل فارغ (حالة تحميل)، ثم املأ
            let html = "";
            try {
                html = await fetch("/users/user_permissions_modal.html", { credentials: "include" }).then(r => r.text());
            } catch (e) {
                UIE.notify.error("تعذّر فتح نافذة الصلاحيات");
                return;
            }

            UIEModal.open({
                title: "إدارة المستخدم",
                size: "lg",
                body: html,
                footer: `
                    <button type="button" class="uie-btn danger light" id="upmResetBtn" hidden onclick="UserPermissions.modal.resetAll()">
                        <span class="uie-icon" data-icon="rotate-ccw"></span> حذف الاستثناءات
                    </button>
                    <button type="button" class="uie-btn primary" onclick="UIEModal.close()">إغلاق</button>
                `,
                onClose: () => { document.removeEventListener("keydown", UserPermissions.modal._onKey); }
            });
            if (window.UIEIcons) UIEIcons.hydrate(document);

            try {
                const full = await UserPermissions.api.getFull(userId);
                UserPermissions.cache.full = full;
                UserPermissions.cache.currentRole = full.role_id;
                this.paint();
                this.bind();
            } catch (e) {
                const el = document.getElementById("upmHead");
                if (el) el.innerHTML = `<div class="upm-alert upm-alert-danger"><span class="uie-icon" data-icon="x-circle"></span><div>${e.status === 403 ? "لا تملك صلاحية عرض هذا المستخدم." : "تعذّر تحميل الصلاحيات."}</div></div>`;
                if (window.UIEIcons) UIEIcons.hydrate(el);
            }
        },

        /** يرسم كل الأقسام من الكاش */
        paint() {
            const P = UserPermissions;
            document.getElementById("upmHead").innerHTML = P.renderHead();
            document.getElementById("roleTabContent").innerHTML = P.renderRoleTab();
            document.getElementById("roleTabContent").classList.remove("upm-loading");
            document.getElementById("permissionsTabContent").innerHTML = P.renderPermissionsTab();
            document.getElementById("permissionsTabContent").classList.remove("upm-loading");
            this.updateCounters();
            this.applyFilter();
            if (window.UIEIcons) UIEIcons.hydrate(document.getElementById("upm"));
            this.bind();
        },

        /** يحدّث الأعداد والشارات فقط (بعد تغيير صلاحية واحدة) */
        updateCounters() {
            const f = UserPermissions.cache.full;
            const exc = f.overrides.added.length + f.overrides.removed.length;
            const set = (sel, txt) => document.querySelectorAll(sel).forEach(el => { el.textContent = txt; });
            set('[data-count="all"]', f.all_permissions.length);
            set('[data-count="active"]', f.effective_permissions.length);
            set('[data-count="exception"]', exc);
            document.querySelectorAll("[data-group-count]").forEach(el => {
                const g = el.getAttribute("data-group-count");
                const codes = f.all_permissions.filter(p => UserPermissions.permGroup(p) === g).map(p => p.code);
                el.textContent = `${codes.filter(c => f.effective_permissions.includes(c)).length}/${codes.length}`;
            });
            const c = document.getElementById("upm-exc-count");
            if (c) { c.textContent = exc; c.hidden = !exc; }
            const b = document.getElementById("upm-exc-badge");
            if (b) { b.textContent = `${exc} استثناء`; b.hidden = !exc; }
            const r = document.getElementById("upmResetBtn");
            if (r) r.hidden = !exc;
        },

        /** يحدّث صفاً واحداً في مكانه بعد تغيير صلاحية */
        patchRow(code) {
            const P = UserPermissions;
            const f = P.cache.full;
            const p = f.all_permissions.find(x => x.code === code);
            const row = document.querySelector(`.upm-perm[data-code="${CSS.escape(code)}"]`);
            if (!p || !row) { this.paint(); return; }
            const tmp = document.createElement("div");
            tmp.innerHTML = P.renderPermRow(p);
            const fresh = tmp.firstElementChild;
            row.replaceWith(fresh);
            if (window.UIEIcons) UIEIcons.hydrate(fresh);
            this.updateCounters();
            this.applyFilter();
        },

        /** يطبّق البحث والفلتر على الصفوف دون إعادة بناء */
        applyFilter() {
            const P = UserPermissions;
            const q = (P.cache.search || "").trim().toLowerCase();
            const mode = P.cache.filter;
            let visible = 0;
            document.querySelectorAll(".upm-perm").forEach(row => {
                const code = row.getAttribute("data-code");
                const s = P.stateOf(code);
                const p = P.cache.full.all_permissions.find(x => x.code === code) || {};
                const text = `${P.permLabel(p)} ${code} ${p.description || ""}`.toLowerCase();
                const matchQ = !q || text.includes(q);
                const matchF = mode === "all" || (mode === "active" && s.effective) || (mode === "exception" && s.exception);
                const show = matchQ && matchF;
                row.hidden = !show;
                if (show) visible++;
            });
            document.querySelectorAll(".upm-perm-group").forEach(g => {
                const any = [...g.querySelectorAll(".upm-perm")].some(r => !r.hidden);
                g.hidden = !any;
                if (q && any) g.open = true;
            });
            const empty = document.getElementById("permEmpty");
            if (empty) empty.hidden = visible !== 0;
        },

        switchTab(name) {
            document.getElementById("tab-role").hidden = name !== "role";
            document.getElementById("tab-permissions").hidden = name !== "permissions";
            document.getElementById("upm-tab-role").setAttribute("aria-selected", name === "role");
            document.getElementById("upm-tab-permissions").setAttribute("aria-selected", name === "permissions");
            document.getElementById("upm-tab-role").classList.toggle("is-active", name === "role");
            document.getElementById("upm-tab-permissions").classList.toggle("is-active", name === "permissions");
        },

        bind() {
            const P = UserPermissions;
            const userId = P.cache.userId;
            const root = document.getElementById("upm");
            if (!root) return;

            // أقسام
            root.querySelectorAll(".upm-tabs [data-tab]").forEach(btn => {
                btn.onclick = () => this.switchTab(btn.getAttribute("data-tab"));
            });

            // تغيير الدور (فوري)
            root.querySelectorAll('input[name="upm-role"]').forEach(inp => {
                inp.onchange = async () => {
                    if (!window.CAN_ASSIGN_ROLES) return;
                    const roleId = parseInt(inp.value, 10);
                    try {
                        await P.api.assignRole(userId, roleId);
                        UIE.notify.success("تم تغيير الدور");
                        await this.reload();
                    } catch (e) {
                        UIE.notify.error(e.status === 403 ? "لا تملك صلاحية تغيير الأدوار" : "تعذّر تغيير الدور");
                        this.paint();
                    }
                };
            });

            // مراجعة الاستثناءات من قسم الدور
            const review = root.querySelector('[data-upm-action="review-exceptions"]');
            if (review) review.onclick = () => {
                P.cache.filter = "exception";
                this.paint();
                this.switchTab("permissions");
            };

            // مفاتيح الصلاحيات
            root.querySelectorAll(".upm-switch:not([disabled])").forEach(sw => {
                sw.onclick = async () => {
                    const code = sw.getAttribute("data-code");
                    const s = P.stateOf(code);
                    const next = !s.effective;
                    sw.disabled = true;
                    try {
                        const res = await P.api.setOverride(userId, code, next);
                        P.applyServerState(res);
                        this.patchRow(code);
                        UIE.notify.success(res.action === "cleared"
                            ? `أُلغي الاستثناء: ${P.permLabel(P.cache.full.all_permissions.find(p => p.code === code))}`
                            : `${next ? "مُنحت" : "مُنعت"}: ${P.permLabel(P.cache.full.all_permissions.find(p => p.code === code))}`);
                    } catch (e) {
                        UIE.notify.error(e.status === 403 ? "لا تملك صلاحية التعديل" : "تعذّر حفظ التغيير");
                    } finally {
                        sw.disabled = false;
                    }
                };
            });

            // بحث + فلاتر
            const search = document.getElementById("permSearch");
            if (search) {
                search.oninput = () => { P.cache.search = search.value; this.applyFilter(); };
            }
            root.querySelectorAll(".upm-filter [data-filter]").forEach(b => {
                b.onclick = () => {
                    P.cache.filter = b.getAttribute("data-filter");
                    root.querySelectorAll(".upm-filter [data-filter]").forEach(x => x.classList.toggle("is-active", x === b));
                    this.applyFilter();
                };
            });

            // Escape/Enter داخل الحقول لا يغلق المودال عن طريق الخطأ
            this._onKey = (e) => { if (e.key === "Enter" && e.target.id === "permSearch") e.preventDefault(); };
            document.addEventListener("keydown", this._onKey);
        },

        async reload() {
            const P = UserPermissions;
            P.cache.full = await P.api.getFull(P.cache.userId);
            P.cache.currentRole = P.cache.full.role_id;
            this.paint();
        },

        /** يطبّق نتيجة الخادم على الكاش (بدون إعادة تحميل كل شيء) */
        applyServerState(res) {
            const f = UserPermissions.cache.full;
            const rm = (arr, c) => { const i = arr.indexOf(c); if (i !== -1) arr.splice(i, 1); };
            rm(f.overrides.added, res.code);
            rm(f.overrides.removed, res.code);
            if (res.action === "granted") f.overrides.added.push(res.code);
            if (res.action === "denied") f.overrides.removed.push(res.code);
            rm(f.effective_permissions, res.code);
            if (res.effective) f.effective_permissions.push(res.code);
        },

        async resetAll() {
            const P = UserPermissions;
            const exc = P.cache.full.overrides.added.length + P.cache.full.overrides.removed.length;
            const ok = await UIE.confirm({
                title: "حذف الاستثناءات",
                message: `سيتم حذف ${exc} استثناء فردي لهذا المستخدم، وستعود صلاحياته إلى ما يمنحه الدور فقط.`,
                confirmText: "حذف الاستثناءات", danger: true
            });
            if (!ok) return;
            try {
                await P.api.resetOverrides(P.cache.userId);
                UIE.notify.success("عاد المستخدم إلى صلاحيات دوره");
                await this.reload();
            } catch (e) {
                UIE.notify.error("تعذّر تنفيذ العملية");
            }
        }
    }
};

window.UserPermissionsModal = UserPermissions.modal;
