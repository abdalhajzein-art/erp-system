/* ============================================================
   SERVICE CENTER — DYNAMIC VERSION (SECTOR-AWARE)
============================================================ */
window.ServiceModal = {

    customerId: null,
    profile: null,
    activeTab: "new",

    /* ------------------------------------------------------------
       فتح المودال
    ------------------------------------------------------------ */
    async open(customerId) {
        this.customerId = customerId;

        const res = await fetch(`/full/customers/${customerId}/full-profile`);
        const data = await res.json();

        if (!data.ok) {
            UIE.toast.error("تعذر تحميل بيانات العميل");
            return;
        }

        this.profile = data;

        UIEModal.open({
            title: "🛠️ مركز خدمات العميل",
            size: "xxl",
            closeOnBg: false,
            body: this.renderTabs(),
            footer: this.renderFooter(),
            onSubmit: () => this.submit()
        });

        this.switchTab("new");
    },

    /* ------------------------------------------------------------
       التابات
    ------------------------------------------------------------ */
    renderTabs() {
        return `
            <div class="service-modal-wrapper">

                <div class="sm-tabs">
                    <div class="sm-tab active" data-tab="new" onclick="ServiceModal.switchTab('new')">تسجيل خدمة</div>
                    <div class="sm-tab" data-tab="history" onclick="ServiceModal.switchTab('history')">السجل</div>
                    <div class="sm-tab" data-tab="summary" onclick="ServiceModal.switchTab('summary')">الملخص</div>
                    <div class="sm-tab" data-tab="workflow" onclick="ServiceModal.switchTab('workflow')">سير العمل</div>
                </div>

                <div id="service-tab-container" class="sm-pane active"></div>

            </div>
        `;
    },

    /* ------------------------------------------------------------
       تبديل التابات
    ------------------------------------------------------------ */
    switchTab(tab) {
        this.activeTab = tab;

        document.querySelectorAll(".sm-tab").forEach(t => t.classList.remove("active"));
        document.querySelector(`.sm-tab[data-tab="${tab}"]`).classList.add("active");

        this.loadTab(tab);
    },

    /* ------------------------------------------------------------
       تحميل محتوى التاب
    ------------------------------------------------------------ */
    async loadTab(tab) {
        const container = document.getElementById("service-tab-container");
        container.innerHTML = "<div class='cdm-empty'>جار التحميل…</div>";

        if (tab === "new") return this.loadNewService(container);
        if (tab === "history") return this.loadHistory(container);
        if (tab === "summary") return this.loadSummary(container);
        if (tab === "workflow") return this.loadWorkflow(container);
    },

    /* ------------------------------------------------------------
       TAB 1 — تسجيل خدمة جديدة (ديناميكي بالكامل)
    ------------------------------------------------------------ */
    async loadNewService(container) {
        try {
            const data = this.profile || {};
            const kgFields = (data.kg && Array.isArray(data.kg.fields)) ? data.kg.fields : [];

            let fields = [];
            if (data.service_profile?.fields?.length) {
                fields = data.service_profile.fields;
            } else {
                fields = kgFields.filter(f =>
                    !["sales", "inventory", "logistics", "shipping"].includes(f.group)
                );
            }

            fields = fields.filter(f => f.group !== "customer");

            if (!fields.length) {
                container.innerHTML = `<div class="cdm-empty">لا توجد حقول خدمة ديناميكية معرّفة لهذا القطاع حالياً.</div>`;
                return;
            }

            let ui = null;
            if (data.service_ui_profile?.length) {
                const groups = {};
                const order = [];
                const labels = {};
                for (const g of data.service_ui_profile) {
                    groups[g.group] = (g.fields || []).map(f => f.name);
                    order.push(g.group);
                    labels[g.group] = g.group_label || g.group;
                }
                ui = { groups, order, group_labels: labels };
            } else {
                const groups = {};
                const order = [];
                const labels = {};
                const uniqueGroups = [...new Set(fields.map(f => f.group || "general"))];
                for (const g of uniqueGroups) {
                    groups[g] = fields.filter(f => (f.group || "general") === g).map(f => f.name);
                    order.push(g);
                    labels[g] = (data.kg && data.kg.ui?.groups?.[g]) || g;
                }
                ui = { groups, order, group_labels: labels };
            }

            const html = await this.renderDynamic(ui, fields);
            container.innerHTML = `<form id="service-form" class="sm-pane active">${html}</form>`;
        } catch (err) {
            container.innerHTML = `<div class="cdm-empty">تعذر تحميل نموذج الخدمة حالياً. يرجى المحاولة مجدداً.</div>`;
        }
    },

    /* ------------------------------------------------------------
       TAB 2 — السجل
    ------------------------------------------------------------ */
    async loadHistory(container) {
        const res = await fetch(`/customers/api/${this.customerId}/services/history`);
        const data = await res.json();

        if (!data.ok || !data.items.length) {
            container.innerHTML = "<div class='cdm-empty'>لا يوجد سجل خدمات</div>";
            return;
        }

        const keys = Object.keys(data.items[0]);

        const header = keys.map(k => `<th>${k}</th>`).join("");
        const rows = data.items.map(s => `
            <tr>${keys.map(k => `<td>${s[k] ?? ""}</td>`).join("")}</tr>
        `).join("");

        container.innerHTML = `
            <table class="sm-table">
                <thead><tr>${header}</tr></thead>
                <tbody>${rows}</tbody>
            </table>
        `;
    },

    /* ------------------------------------------------------------
       TAB 3 — الملخص
    ------------------------------------------------------------ */
    async loadSummary(container) {
        const res = await fetch(`/customers/api/${this.customerId}/services/summary`);
        const data = await res.json();

        if (!data.ok) {
            container.innerHTML = "<div class='cdm-empty'>تعذر تحميل الملخص</div>";
            return;
        }

        const s = data.summary || {};

        const cards = Object.entries(s).map(([k, v]) => `
            <div class="sm-summary-card">
                <div class="label">${k}</div>
                <div class="value">${v ?? "—"}</div>
            </div>
        `).join("");

        container.innerHTML = `<div class="sm-summary-grid">${cards}</div>`;
    },

    /* ------------------------------------------------------------
       TAB 4 — سير العمل
    ------------------------------------------------------------ */
    async loadWorkflow(container) {
        const wf = this.profile.dna.workflows || {};

        if (!Object.keys(wf).length) {
            container.innerHTML = "<div class='cdm-empty'>لا يوجد سير عمل لهذا القطاع</div>";
            return;
        }

        const workflowLabels = {
            installation_flow: "🔧 تركيب الفلتر",
            sales_flow: "🛒 المبيعات",
            service_flow: "🛠️ الصيانة"
        };

        const html = Object.entries(wf).map(([key, steps]) => `
            <div class="wf-block">
                <div class="wf-title">${workflowLabels[key] || key}</div>
                <ol class="wf-steps">
                    ${steps.map(s => `<li>${s}</li>`).join("")}
                </ol>
            </div>
        `).join("");

        container.innerHTML = `<div class="wf-container">${html}</div>`;
    },

/* ------------------------------------------------------------
       Renderer
    ------------------------------------------------------------ */
    async renderDynamic(ui, fields) {
        const res = await fetch("/dynamic/render", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                ui_profile: ui,
                fields,
                kg: (this.profile && this.profile.kg) ? this.profile.kg : {}
            })
        });
        if (!res.ok) throw new Error("render_dynamic_failed_" + res.status);
        return await res.text();
    },

    /* ------------------------------------------------------------
       حفظ الخدمة
    ------------------------------------------------------------ */
    async submit() {
        if (this.activeTab !== "new") {
            UIE.toast.error("لا يوجد خدمة جديدة للحفظ");
            return;
        }

        const form = document.getElementById("service-form");
        const payload = Object.fromEntries(new FormData(form).entries());

        const res = await fetch(`/customers/api/${this.customerId}/services`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        });

        const data = await res.json();

        if (!data.ok) {
            UIE.toast.error("تعذر حفظ الخدمة");
            return;
        }

        UIE.toast.success("تم حفظ الخدمة بنجاح");
        this.switchTab("history");
    },

    /* ------------------------------------------------------------
       FOOTER
    ------------------------------------------------------------ */
    renderFooter() {
        return [
            { label: "إغلاق", type: "light", action: "close" },
            { label: "حفظ الخدمة", type: "primary", action: "submit" }
        ];
    }
};

/* ============================================================
   DYNAMIC ARRAY HANDLERS
============================================================ */
window.DynamicUI = {
    addArrayRow(fieldName) {
        const table = document.querySelector(`#table-${fieldName} tbody`);
        if (!table) return;

        const index = table.rows.length;
        const firstRow = table.rows[0].cloneNode(true);

        firstRow.querySelectorAll("input, select").forEach(inp => {
            const name = inp.getAttribute("name");
            if (!name) return;

            const newName = name.replace("[0]", `[${index}]`);
            inp.setAttribute("name", newName);
            inp.value = "";
        });

        table.appendChild(firstRow);
    },

    removeArrayRow(btn) {
        const row = btn.closest("tr");
        const tbody = row.parentNode;

        if (tbody.rows.length > 1) {
            row.remove();
        }
    }
};

/* ============================================================
   EVENT DELEGATION
============================================================ */
document.addEventListener("click", function (e) {
    const addBtn = e.target.closest("[data-array-add]");
    if (addBtn) {
        const field = addBtn.getAttribute("data-array-add");
        window.DynamicUI.addArrayRow(field);
        return;
    }

    const removeBtn = e.target.closest("[data-array-remove]");
    if (removeBtn) {
        window.DynamicUI.removeArrayRow(removeBtn);
        return;
    }
});