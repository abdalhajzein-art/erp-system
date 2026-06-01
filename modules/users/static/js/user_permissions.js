/* ============================================================
   USER PERMISSIONS — FINAL SaaS EDITION
   نسخة كاملة — بعد إصلاح الـ API
============================================================ */

window.UserPermissions = {

    cache: {
        full: null,
        currentRole: null,
        userId: null
    },

    /* ============================================================
       API — SINGLE SOURCE OF TRUTH
    ============================================================ */
    api: {
        async getFull(userId) {
            return fetch(`/api/user-permissions/full/${userId}`, {
                credentials: "include"
            }).then(r => r.json());
        },

        async assignRole(userId, roleId) {
            return fetch(`/api/userroles/assign/${userId}`, {
                method: "POST",
                credentials: "include",
                headers: {"Content-Type": "application/json"},
                body: JSON.stringify({ roles: [parseInt(roleId)] })
            });
        },

        async setOverride(userId, code, allow) {
            return fetch(`/api/user-permissions/${userId}/set`, {
                method: "POST",
                credentials: "include",
                headers: {"Content-Type": "application/json"},
                body: JSON.stringify({ permission_code: code, allow })
            });
        },

        async resetOverrides(userId) {
            return fetch(`/api/user-permissions/${userId}/reset`, {
                method: "POST",
                credentials: "include"
            });
        }
    },

    /* ============================================================
       RENDERERS
    ============================================================ */
    render: {

        /* --------------------------------------------
           ROLE TAB
        -------------------------------------------- */
        roleTab(data) {
            return `
                <div class="role-tab">

                    <div class="role-select-section">
                        <label>اختر الدور:</label>

                        <select id="roleSelect" class="uie-input">
                            ${data.roles.map(r => `
                                <option value="${r.id}" ${r.id === data.role_id ? "selected" : ""}>
                                    ${r.arabic_name || r.name}
                                </option>
                            `).join("")}
                        </select>
                    </div>

                    <div class="role-permissions-section">
                        <h4>صلاحيات الدور الأساسية:</h4>
                        <div id="rolePermissionsList" class="role-permissions-list">
                            ${data.role_permissions.map(code => {
                                const p = data.all_permissions.find(x => x.code === code);
                                return `<div class="perm-item">${p?.arabic_name || p?.name}</div>`;
                            }).join("")}
                        </div>
                    </div>

                </div>
            `;
        },

        /* --------------------------------------------
           PERMISSIONS TAB
        -------------------------------------------- */
        permissionsTab(data) {
            const effective = new Set(data.effective_permissions);
            const added = new Set(data.overrides.added);
            const removed = new Set(data.overrides.removed);

            return `
                <div class="permissions-tab">

                    <div style="margin-bottom: 12px;">
                        <button class="uie-btn danger small" id="resetOverridesBtn">
                            ↺ استعادة الوضع الافتراضي
                        </button>
                    </div>

                    <div class="permissions-search">
                        <input type="text" id="permSearch" class="uie-input" placeholder="ابحث عن صلاحية...">
                    </div>

                    <div id="permissionsList" class="permissions-list">
                        ${data.all_permissions.map(p => {
                            const isAdded = added.has(p.code);
                            const isRemoved = removed.has(p.code);
                            const isEffective = effective.has(p.code);

                            const checked = isEffective ? "checked" : "";
                            const highlight = isAdded ? "perm-added" : isRemoved ? "perm-removed" : "";

                            return `
                                <div class="perm-item ${highlight}">
                                    <label>
                                        <input type="checkbox" data-code="${p.code}" ${checked}>
                                        <span>${p.arabic_name || p.name}</span>
                                    </label>
                                </div>
                            `;
                        }).join("")}
                    </div>

                </div>
            `;
        }
    },

    /* ============================================================
       MODAL CONTROLLER
    ============================================================ */
    modal: {

        async open(userId) {
            UserPermissions.cache.userId = userId;

            const html = await fetch("/users/user_permissions_modal.html", {
                credentials: "include"
            }).then(r => r.text());

            const full = await UserPermissions.api.getFull(userId);
            UserPermissions.cache.full = full;
            UserPermissions.cache.currentRole = full.role_id;

            UIEModal.open({
                title: "إدارة المستخدم",
                size: "xl",
                body: html,
                actions: `
                    <button class="uie-btn light" onclick="UIEModal.close()">إلغاء</button>
                    <button class="uie-btn primary" onclick="UserPermissions.modal.saveAll()">حفظ</button>
                `
            });

            document.getElementById("roleTabContent").innerHTML =
                UserPermissions.render.roleTab(full);

            document.getElementById("permissionsTabContent").innerHTML =
                UserPermissions.render.permissionsTab(full);

            UieTabs.init();

            this.bindRoleTabEvents();
            this.bindPermissionsTabEvents();
        },

        async refresh() {
            const userId = UserPermissions.cache.userId;
            const full = await UserPermissions.api.getFull(userId);

            UserPermissions.cache.full = full;
            UserPermissions.cache.currentRole = full.role_id;

            document.getElementById("roleTabContent").innerHTML =
                UserPermissions.render.roleTab(full);

            document.getElementById("permissionsTabContent").innerHTML =
                UserPermissions.render.permissionsTab(full);

            this.bindRoleTabEvents();
            this.bindPermissionsTabEvents();
        },

        async saveAll() {
            const userId = UserPermissions.cache.userId;
            const roleId = UserPermissions.cache.currentRole;

            await UserPermissions.api.assignRole(userId, roleId);

            UIE.toast.success("تم حفظ جميع التعديلات");
            requestAnimationFrame(() => UIEModal.close());
        },

        bindRoleTabEvents() {
            const select = document.getElementById("roleSelect");
            if (!select) return;

            select.addEventListener("change", async () => {
                const roleId = parseInt(select.value);
                UserPermissions.cache.currentRole = roleId;

                await UserPermissions.api.assignRole(UserPermissions.cache.userId, roleId);
                await this.refresh();
            });
        },

        bindPermissionsTabEvents() {
            const userId = UserPermissions.cache.userId;

            const resetBtn = document.getElementById("resetOverridesBtn");
            if (resetBtn) {
                resetBtn.onclick = async () => {
                    await UserPermissions.api.resetOverrides(userId);
                    UIE.toast.success("تمت استعادة الوضع الافتراضي");
                    await this.refresh();
                };
            }

            document.querySelectorAll(".perm-item input[type=checkbox]").forEach(chk => {
                chk.addEventListener("change", async e => {
                    const code = e.target.dataset.code;
                    const allow = e.target.checked;

                    await UserPermissions.api.setOverride(userId, code, allow);
                    await this.refresh();
                });
            });

            const searchInput = document.getElementById("permSearch");
            const list = document.getElementById("permissionsList");

            if (searchInput && list) {
                searchInput.addEventListener("input", () => {
                    const search = searchInput.value.toLowerCase();

                    [...list.children].forEach(item => {
                        const text = item.innerText.toLowerCase();
                        item.style.display = text.includes(search) ? "" : "none";
                    });
                });
            }
        }
    }
};

window.UserPermissionsModal = UserPermissions.modal;