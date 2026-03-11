/* ============================================================
   UIE CUSTOMERS MODULE — UIE CORE UNIFIED EDITION
   محرك واحد — مودال واحد — سلوك واحد — بدون أي تضارب
============================================================ */
/* ============================================================
   DELETE MODAL — NEW LOGIC (ARCHIVE + TRANSFER + ORDERS)
   بدون حذف نهائي — فلسفة النظام الجديدة
============================================================ */

window.UIEDeleteModal = {
    id: null,
    name: null,
    afterDelete: null,
    ordersCache: null,
    customersCache: null,

    /* -----------------------------------------
       شاشة الخيارات الأساسية
    ----------------------------------------- */
    open(id, name) {
        this.id = id;
        this.name = name;

        // نجلب الطلبات قبل فتح المودال
        fetch(`/customers/api/${id}/orders`)
            .then(r => r.json())
            .then(res => {
                const hasOrders = res.ok && res.orders && res.orders.length > 0;
                this.ordersCache = res.orders || [];

                UIEModal.open({
                    title: "🗑️ إدارة العميل",
                    size: "auto",
                    closeOnBg: true,

                    body: `
                        <div style="line-height:1.8; margin-bottom: 12px;">
                            لا يجب حذف العميل نهائيًا من قاعدة البيانات، ذلك قد يؤثر على سياق عملك.
                            <br><br>
                            اختر الإجراء المناسب للعميل:
                            <br>
                            <strong style="color:#ff6b6b;">${name}</strong>
                        </div>

                        <div class="uie-list-actions">

                            <!-- أرشفة العميل -->
                            <button class="uie-btn warning full" onclick="UIEDeleteModal.archive()">
                                أرشفة العميل
                            </button>
                            <div style="font-size:11px; opacity:0.7; margin-bottom:10px;">
                                هذا الخيار ينقل العميل إلى الأرشيف ويخفيه من السجلات، ويمكنك استعادته لاحقًا.
                            </div>

                            ${hasOrders ? `
                                <!-- تحويل الطلبات -->
                                <button class="uie-btn primary full" onclick="UIEDeleteModal.showTransfer()">
                                    تحويل طلبات العميل
                                </button>
                                <div style="font-size:11px; opacity:0.7; margin-bottom:10px;">
                                    يمكنك نقل سجلات العميل لعميل آخر، ثم اختيار إبقائه أو أرشفته لاحقًا.
                                </div>
                            ` : ""}

                            <!-- عرض الطلبات المرتبطة -->
                            <button class="uie-btn light full" onclick="UIEDeleteModal.showOrders()">
                                عرض الطلبات المرتبطة
                            </button>
                        </div>
                    `,

                    actions: `
                        <button class="uie-btn light" onclick="UIEDeleteModal.close()">إلغاء</button>
                    `
                });
            });
    },

    /* -----------------------------------------
       أرشفة العميل
    ----------------------------------------- */
    archive() {
        if (!this.id) return;

        fetch(`/customers/api/archive/${this.id}`, { method: "POST" })
            .then(r => r.json())
            .then(res => {

                if (!res.ok) {
                    UIE.toast.error("تعذّر أرشفة العميل");
                    return;
                }

                UIEModal.close();
                UIE.toast.success("تمت أرشفة العميل");

                if (this.afterDelete) {
                    this.afterDelete();
                } else {
                    if (window.listing) listing.load();
                    if (window.customerView?.afterDelete) customerView.afterDelete();
                }

                this.afterDelete = null;
            });
    },

    /* -----------------------------------------
       عرض الطلبات المرتبطة
    ----------------------------------------- */
    showOrders() {
        if (!this.ordersCache) return;
        this.renderOrdersModal(this.ordersCache);
    },

    renderOrdersModal(orders) {
        let content = "";

        if (!orders.length) {
            content = `
                <div style="padding: 8px 0; color:#aaa;">
                    لا توجد طلبات مرتبطة بهذا العميل.
                </div>
            `;
        } else {
            const rows = orders.map(o => `
                <tr>
                    <td>#${o.id}</td>
                    <td>${o.date}</td>
                    <td>${o.total}</td>
                    <td>${o.status}</td>
                </tr>
            `).join("");

            content = `
                <div style="max-height:260px; overflow:auto; margin-top:8px;">
                    <table class="uie-table small">
                        <thead>
                            <tr>
                                <th>رقم</th>
                                <th>التاريخ</th>
                                <th>الإجمالي</th>
                                <th>الحالة</th>
                            </tr>
                        </thead>
                        <tbody>
                            ${rows}
                        </tbody>
                    </table>
                </div>
            `;
        }

        UIEModal.open({
            title: `📄 الطلبات المرتبطة — ${this.name}`,
            size: "lg",

            body: `
                <div style="line-height:1.6;">
                    هذه هي الطلبات المرتبطة بالعميل:
                    <br>
                    <strong>${this.name}</strong>
                </div>
                ${content}
            `,

            actions: `
                <button class="uie-btn light" onclick="UIEDeleteModal.open(UIEDeleteModal.id, UIEDeleteModal.name)">رجوع</button>
            `
        });
    },

    /* -----------------------------------------
       تحويل الطلبات لعميل آخر
    ----------------------------------------- */
    showTransfer() {
        if (this.customersCache) {
            this.renderTransferModal(this.customersCache);
            return;
        }

        fetch(`/customers/api/list`)
            .then(r => r.json())
            .then(res => {
                if (!res.ok) {
                    UIE.toast.error("تعذّر جلب قائمة العملاء");
                    return;
                }

                const items = (res.items || []).filter(c => c.id !== this.id);
                this.customersCache = items;
                this.renderTransferModal(items);
            });
    },

    renderTransferModal(customers) {
        const options = customers.map(c => `
            <option value="${c.id}">${c.name}</option>
        `).join("");

        UIEModal.open({
            title: "🔄 تحويل الطلبات لعميل آخر",
            size: "auto",

            body: `
                <div style="line-height:1.8; margin-bottom:8px;">
                    سيتم تحويل جميع الطلبات من:
                    <br>
                    <strong style="color:#ff6b6b;">${this.name}</strong>
                    <br><br>
                    اختر العميل الذي تريد نقل الطلبات إليه.
                </div>

                <label class="uie-label">اختر العميل البديل</label>
                <select id="uie-transfer-target" class="uie-input" style="width:100%;">
                    <option value="">اختر عميلًا...</option>
                    ${options}
                </select>
            `,

            actions: `
                <button class="uie-btn light" onclick="UIEDeleteModal.open(UIEDeleteModal.id, UIEDeleteModal.name)">رجوع</button>
                <button class="uie-btn primary" onclick="UIEDeleteModal.confirmTransfer()">متابعة</button>
            `
        });
    },

    /* -----------------------------------------
       تنفيذ التحويل مباشرة بدون صفحة
    ----------------------------------------- */
    confirmTransfer() {
        const select = document.getElementById("uie-transfer-target");
        if (!select) return;

        const newId = parseInt(select.value, 10);
        if (!newId) {
            UIE.toast.warning("يرجى اختيار العميل البديل أولاً");
            return;
        }

        fetch(`/customers/api/transfer-orders-and-delete/${this.id}`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ new_customer_id: newId })
        })
        .then(r => r.json())
        .then(res => {
            if (!res.ok) {
                UIE.toast.error("تعذّر تحويل الطلبات");
                return;
            }

            UIEModal.close();
            UIE.toast.success("تم تحويل الطلبات بنجاح");

            if (this.afterDelete) {
                this.afterDelete();
            } else {
                if (window.listing) listing.load();
                if (window.customerView?.afterDelete) customerView.afterDelete();
            }

            this.afterDelete = null;
        });
    },

    close() {
        UIEModal.close();
    }
};


/* ============================================================
   VIEW MODAL — UIE CORE
============================================================ */
window.UIEViewModal = {

    openById(id) {
        fetch(`/customers/api/details/${id}`)
            .then(r => r.json())
            .then(customer => this.open(customer));
    },

    open(c) {
        if (!c) return;

        UIEModal.open({
            title: "👁️ عرض العميل",
            size: "auto",
            closeOnBg: true,

            body: this.renderContent(c),
            footer: this.renderActions(c)
        });
    },

    renderContent(c) {
        const typeInfo = window.CustomerTypes[c.type] || {
            label: c.type,
            icon: "📌",
            badgeColor: "#555"
        };

        return `
            <div class="uie-view-modal">

                <div class="uie-view-header">
                    <div class="uie-avatar-lg">${c.name?.[0] || "?"}</div>

                    <div class="uie-header-text">
                        <h2 class="uie-title">${c.name}</h2>

                        <div class="uie-tag"
                             style="background:${typeInfo.badgeColor}20; color:${typeInfo.badgeColor}">
                            ${typeInfo.icon} ${typeInfo.label}
                        </div>
                    </div>
                </div>

                <div class="uie-section">
                    <div class="uie-section-title">المعلومات الأساسية</div>
                    <div class="uie-row"><span>📞 الهاتف</span><strong>${c.phone || "—"}</strong></div>
                    <div class="uie-row"><span>📍 العنوان</span><strong>${c.address || "—"}</strong></div>
                    <div class="uie-row"><span>⚡ الحالة</span><strong>${c.status || "—"}</strong></div>
                    <div class="uie-row"><span>🏷️ الوسوم</span><strong>${c.tags || "—"}</strong></div>
                </div>

                ${this.renderDynamic(c)}
            </div>
        `;
    },

    renderDynamic(c) {
        const dyn = c.dynamic || {};
        const fields = window.CustomerDynamicFields.getFieldsForType(c.type) || [];

        if (!fields.length) {
            return `
                <div class="uie-section">
                    <div class="uie-section-title">البيانات الإضافية</div>
                    <p class="uie-muted-text">لا توجد بيانات إضافية.</p>
                </div>
            `;
        }

        return `
            <div class="uie-section">
                <div class="uie-section-title">البيانات الإضافية</div>
                ${fields.map(f => `
                    <div class="uie-row">
                        <span>${f.label}</span>
                        <strong>${dyn[f.key] || "—"}</strong>
                    </div>
                `).join("")}
            </div>
        `;
    },

    renderfooters(c) {
        return `
            <button class="uie-btn light" onclick="UIEViewModal.close()">إلغاء</button>
            <button class="uie-btn primary" onclick="CustomerEditModal.openById(${c.id})">تعديل</button>
            <button class="uie-btn danger" onclick="UIEDeleteModal.open(${c.id}, '${c.name}')">حذف</button>
        `;
    },

    close() {
        UIEModal.close();
    }
};

/* ============================================================
   UIE TYPES — GROUPS + LABELS
============================================================ */
window.UIETypes = {

    groupBySector() {
        const groups = {};

        Object.entries(window.CustomerTypes).forEach(([key, t]) => {
            if (!groups[t.group]) groups[t.group] = [];
            groups[t.group].push({ key, ...t });
        });

        return groups;
    },

    getGroupLabel(group) {
        const labels = {
            individual: "👤 أفراد",
            business: "🏢 شركات",
            medical: "🏥 طبي",
            education: "🎓 تعليمي",
            government: "🏛️ حكومي",
            other: "📦 أخرى"
        };

        return labels[group] || "أنواع أخرى";
    }
};

/* ============================================================
   UIE TYPE DROPDOWN — UNIFIED
============================================================ */
window.UIETypeDropdown = {

    init(container, onSelect, selectedType = null) {
        this.onSelect = onSelect;
        this.selectedType = selectedType;

        container.innerHTML = `
            <div class="uie-type-dropdown">
                <button type="button" class="uie-input uie-type-trigger">
                    ${this.getLabel(selectedType)}
                </button>

                <div class="uie-type-menu hidden">
                    <input type="text" class="uie-type-search uie-input" placeholder="ابحث عن نوع العميل…">
                    <div class="uie-type-list"></div>
                </div>
            </div>
        `;

        this.trigger = container.querySelector(".uie-type-trigger");
        this.menu = container.querySelector(".uie-type-menu");
        this.search = container.querySelector(".uie-type-search");
        this.list = container.querySelector(".uie-type-list");

        this.bindEvents();
        this.renderList("");
    },

    bindEvents() {
        this.trigger.onclick = (e) => {
            e.stopPropagation();
            UIE.closeAllDropdowns?.();
            this.menu.classList.toggle("hidden");

            if (!this.menu.classList.contains("hidden")) {
                this.search.value = "";
                this.renderList("");
                this.search.focus();
            }
        };

        this.search.oninput = () => this.renderList(this.search.value.trim());

        document.addEventListener("click", (e) => {
            if (!this.menu.contains(e.target) && !this.trigger.contains(e.target)) {
                this.menu.classList.add("hidden");
            }
        });
    },

    getLabel(typeKey) {
        if (!typeKey) return "اختر نوع العميل ▾";

        const t = window.CustomerTypes[typeKey];
        if (!t) return "اختر نوع العميل ▾";

        return `${t.icon} ${t.label} ▾`;
    },

    renderList(query) {
        const groups = window.UIETypes.groupBySector();
        this.list.innerHTML = "";

        Object.entries(groups).forEach(([group, types]) => {
            const filtered = types.filter(t => {
                const q = query.toLowerCase();
                return t.label.toLowerCase().includes(q) || (t.key && t.key.toLowerCase().includes(q));
            });

            if (!filtered.length) return;

            const title = document.createElement("div");
            title.className = "uie-type-group-title";
            title.textContent = window.UIETypes.getGroupLabel(group);
            this.list.appendChild(title);

            filtered.forEach(t => {
                const item = document.createElement("div");
                item.className = "uie-type-item";
                if (t.key === this.selectedType) item.classList.add("selected");

                item.innerHTML = `
                    <span class="icon">${t.icon}</span>
                    <span>${t.label}</span>
                `;

                item.onclick = () => {
                    this.selectedType = t.key;
                    this.trigger.innerHTML = `${t.icon} ${t.label} ▾`;
                    this.menu.classList.add("hidden");
                    this.onSelect?.(t.key);
                };

                this.list.appendChild(item);
            });
        });
    }
};

/* ============================================================
   ADD MODAL — UIE CORE
============================================================ */
window.CustomerAddModal = {

    dynamicFields: {},
    selectedType: null,

    open() {
        this.dynamicFields = {};
        this.selectedType = null;

        UIEModal.open({
            title: "➕ عميل جديد",
            size: "auto",
            closeOnBg: false,

            body: this.renderContent(),
            actions: this.renderActions()
        });

        this.initEvents();
    },

    renderContent() {
        return `
            <div class="uie-customer-modal">

                <div class="uie-customer-grid">

                    <div class="uie-customer-column">
                        <div class="uie-section-title">المعلومات الأساسية</div>

                        ${this.input("add_name", "اسم العميل", "اكتب اسم العميل…")}
                        ${this.input("add_phone", "الهاتف", "09xxxxxxxx")}
                        ${this.input("add_address", "العنوان", "المدينة، الشارع…")}
                        ${this.input("add_email", "البريد الإلكتروني", "example@mail.com")}

                        <div class="uie-field">
                            <label>الحالة</label>
                            <select id="add_status" class="uie-input">
                                <option value="active">نشط</option>
                                <option value="inactive">غير نشط</option>
                                <option value="vip">VIP</option>
                                <option value="new">جديد</option>
                            </select>
                        </div>

                        <div class="uie-field">
                            <label>الوسوم</label>
                            <input id="add_tags" type="text" class="uie-input" placeholder="مثال: مهم, VIP, مستشفى">
                        </div>

                        <div class="uie-field">
                            <label>نوع العميل</label>
                            <div id="add_type_selector"></div>
                        </div>
                    </div>

                    <div class="uie-customer-column">
                        <div class="uie-section-title">البيانات الإضافية</div>
                        <div id="add_dynamic_fields" class="uie-dynamic-fields-box">
                            <p class="uie-muted-text">اختر نوع العميل لعرض الحقول المناسبة.</p>
                        </div>
                    </div>

                </div>

            </div>
        `;
    },

    input(id, label, placeholder) {
        return `
            <div class="uie-field">
                <label>${label}</label>
                <input id="${id}" type="text" class="uie-input" placeholder="${placeholder}">
            </div>
        `;
    },

    renderActions() {
        return `
            <button class="uie-btn light" onclick="CustomerAddModal.close()">إلغاء</button>
            <button class="uie-btn primary" onclick="CustomerAddModal.save()">حفظ</button>
        `;
    },

    initEvents() {
        const typeBox = document.getElementById("add_type_selector");

        UIETypeDropdown.init(
            typeBox,
            (typeKey) => {
                this.selectedType = typeKey;
                this.onTypeChange(typeKey);
            }
        );
    },

    onTypeChange(typeKey) {
        const box = document.getElementById("add_dynamic_fields");
        box.innerHTML = "";
        this.dynamicFields = {};

        const fields = window.CustomerDynamicFields.getFieldsForType(typeKey);

        if (!fields || fields.length === 0) {
            box.innerHTML = `<p class="uie-muted-text">لا توجد بيانات إضافية لهذا النوع.</p>`;
            return;
        }

        fields.forEach(f => {
            const id = `dyn_${f.key}`;
            const wrapper = document.createElement("div");
            wrapper.className = "uie-field";

            wrapper.innerHTML = `
                <label>${f.label}</label>
                <input id="${id}" type="text" class="uie-input" placeholder="${f.placeholder || ""}">
            `;

            box.appendChild(wrapper);
        });
    },

    collectDynamic() {
        const result = {};
        const inputs = document.querySelectorAll("#add_dynamic_fields input[id^='dyn_']");

        inputs.forEach(input => {
            const key = input.id.replace("dyn_", "");
            const value = input.value.trim();
            if (value) result[key] = value;
        });

        return result;
    },

    save() {
        const name = document.getElementById("add_name")?.value.trim() || "";
        const phone = document.getElementById("add_phone")?.value.trim() || "";
        const address = document.getElementById("add_address")?.value.trim() || "";
        const email = document.getElementById("add_email")?.value.trim() || "";
        const status = document.getElementById("add_status")?.value || "active";
        const tags = document.getElementById("add_tags")?.value.trim() || "";
        const typeKey = this.selectedType || "individual";

        if (!name) {
            UIE.toast.error("اسم العميل مطلوب");
            return;
        }

        const payload = {
            name,
            phone,
            address,
            email,
            status,
            tags,
            type: typeKey,
            dynamic: this.collectDynamic()
        };

        fetch("/customers/api/add", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        })
        .then(r => r.json())
        .then(res => {
            if (res.ok) {
                UIE.toast.success("تم إضافة العميل بنجاح");
                UIEModal.close();
                if (window.listing) listing.load();
            } else {
                UIE.toast.error("حدث خطأ أثناء الحفظ");
            }
        });
    },

    close() {
        UIEModal.close();
    }
};

/* ============================================================
   EDIT MODAL — UIE CORE
============================================================ */
window.CustomerEditModal = {

    id: null,
    dynamicFields: {},
    selectedType: null,

    openById(id) {
        fetch(`/customers/api/details/${id}`)
            .then(r => r.json())
            .then(customer => this.open(customer));
    },

    open(c) {
        if (!c) return;

        this.id = c.id;
        this.selectedType = c.type;
        this.dynamicFields = c.dynamic || {};

        UIEModal.open({
            title: "✏️ تعديل العميل",
            size: "auto",
            closeOnBg: false,

            body: this.renderContent(c),
            actions: this.renderActions()
        });

        this.initEvents(c);
    },

    renderContent(c) {
        return `
            <div class="uie-customer-modal">

                <div class="uie-customer-grid">

                    <div class="uie-customer-column">
                        <div class="uie-section-title">المعلومات الأساسية</div>

                        ${this.input("edit_name", "اسم العميل", c.name)}
                        ${this.input("edit_phone", "الهاتف", c.phone)}
                        ${this.input("edit_address", "العنوان", c.address)}
                        ${this.input("edit_email", "البريد الإلكتروني", c.email || "")}

                        <div class="uie-field">
                            <label>الحالة</label>
                            <select id="edit_status" class="uie-input">
                                <option value="active" ${c.status === "active" ? "selected" : ""}>نشط</option>
                                <option value="inactive" ${c.status === "inactive" ? "selected" : ""}>غير نشط</option>
                                <option value="vip" ${c.status === "vip" ? "selected" : ""}>VIP</option>
                                <option value="new" ${c.status === "new" ? "selected" : ""}>جديد</option>
                            </select>
                        </div>

                        <div class="uie-field">
                            <label>الوسوم</label>
                            <input id="edit_tags" type="text" class="uie-input" value="${c.tags || ""}">
                        </div>

                        <div class="uie-field">
                            <label>نوع العميل</label>
                            <div id="edit_type_selector"></div>
                        </div>
                    </div>

                    <div class="uie-customer-column">
                        <div class="uie-section-title">البيانات الإضافية</div>
                        <div id="edit_dynamic_fields" class="uie-dynamic-fields-box">
                            ${this.renderDynamicFields(c.type, c.dynamic)}
                        </div>
                    </div>

                </div>

            </div>
        `;
    },

    input(id, label, value = "") {
        return `
            <div class="uie-field">
                <label>${label}</label>
                <input id="${id}" type="text" class="uie-input" value="${value || ""}">
            </div>
        `;
    },

    renderDynamicFields(typeKey, dynamic) {
        const fields = window.CustomerDynamicFields.getFieldsForType(typeKey);

        if (!fields || fields.length === 0) {
            return `<p class="uie-muted-text">لا توجد بيانات إضافية لهذا النوع.</p>`;
        }

        return fields.map(f => {
            const value = dynamic?.[f.key] || "";
            return `
                <div class="uie-field">
                    <label>${f.label}</label>
                    <input id="dyn_${f.key}" type="text" class="uie-input" value="${value}">
                </div>
            `;
        }).join("");
    },

    renderActions() {
        return `
            <button class="uie-btn light" onclick="CustomerEditModal.close()">إلغاء</button>
            <button class="uie-btn primary" onclick="CustomerEditModal.save()">حفظ التعديلات</button>
        `;
    },

    initEvents(customer) {
        const typeBox = document.getElementById("edit_type_selector");

        UIETypeDropdown.init(
            typeBox,
            (typeKey) => {
                this.selectedType = typeKey;
                this.updateDynamicFields(typeKey);
            },
            customer.type
        );
    },

    updateDynamicFields(typeKey) {
        const box = document.getElementById("edit_dynamic_fields");
        box.innerHTML = this.renderDynamicFields(typeKey, this.dynamicFields);

        Object.entries(this.dynamicFields).forEach(([key, value]) => {
            const input = document.getElementById(`dyn_${key}`);
            if (input) input.value = value;
        });
    },

    collectDynamic() {
        const result = {};
        const inputs = document.querySelectorAll("#edit_dynamic_fields input[id^='dyn_']");

        inputs.forEach(input => {
            const key = input.id.replace("dyn_", "");
            const value = input.value.trim();
            if (value) result[key] = value;
        });

        return result;
    },

    save() {
        const name = document.getElementById("edit_name")?.value.trim() || "";
        const phone = document.getElementById("edit_phone")?.value.trim() || "";
        const address = document.getElementById("edit_address")?.value.trim() || "";
        const email = document.getElementById("edit_email")?.value.trim() || "";
        const status = document.getElementById("edit_status")?.value || "active";
        const tags = document.getElementById("edit_tags")?.value.trim() || "";
        const typeKey = this.selectedType || "individual";

        if (!name) {
            UIE.toast.error("اسم العميل مطلوب");
            return;
        }

        const payload = {
            name,
            phone,
            address,
            email,
            status,
            tags,
            type: typeKey,
            dynamic: this.collectDynamic()
        };

        fetch(`/customers/api/update/${this.id}`, {
            method: "PUT",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        })
        .then(r => r.json())
        .then(res => {
            if (res.ok) {

                UIE.toast.success("تم حفظ التعديلات بنجاح");
                UIEModal.close();

                if (window.listing) listing.load();
                if (window.customerView?.reload) customerView.reload();

                setTimeout(() => {
                    const card = document.querySelector(`.customer-row[data-id="${this.id}"]`);
                    if (card) {
                        const oldBox = card.nextElementSibling;
                        if (oldBox && oldBox.classList.contains("customer-details-box")) {
                            oldBox.remove();
                        }
                        listing.toggleDetails(card, res.customer);
                    }
                }, 200);

            } else {
                UIE.toast.error("حدث خطأ أثناء الحفظ");
            }
        });
    },

    close() {
        UIEModal.close();
    }
};

/* ============================================================
   END OF UIE CUSTOMERS MODULE — CALM PRO
============================================================ */

console.log("UIE Customers Module Loaded");