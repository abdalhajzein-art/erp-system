/* ============================================================
   CUSTOMER DETAILS MODAL — NEW UIE CORE VERSION (FINAL)
============================================================ */

const CustomerDetailsModal = {
    currentId: null,
    reportLoaded: false,

    async open(id) {
        this.currentId = id;
        window.currentCustomerId = id;
        this.reportLoaded = false;

        UIEModal.open({
            title: "تفاصيل العميل",
            body: `
                <div class="customer-details-modal">
                    <div class="cdm-loading">جاري تحميل البيانات…</div>
                </div>
            `,
            footer: [],   // ⭐ مهم جداً — يمنع ظهور footer فارغ
            size: "lg",
            mode: "center",
            class: ""
        });

        const tplRes = await fetch("/customers/details-modal-template");
        const tplHtml = await tplRes.text();

        const body = document.querySelector("#uie-modal-body");
        if (body) body.innerHTML = tplHtml;

        this.loadAll(id);
    },

    async loadAll(id) {
        try {
            const [detailsRes, timelineRes, filesRes] = await Promise.all([
                fetch(`/customers/api/details/${id}`),
                fetch(`/customers/api/${id}/timeline`),
                fetch(`/customers/api/${id}/files`)
            ]);

            const details = await detailsRes.json();
            const timelineJson = await timelineRes.json();
            const filesJson = await filesRes.json();

            const customer = details.customer || details;
            const timeline = timelineJson.items || [];
            const files = filesJson.items || [];

            this.render(customer, timeline, files);

        } catch (e) {
            const body = document.querySelector("#uie-modal-body");
            if (body) {
                body.innerHTML = `
                    <div class="customer-details-modal">
                        <div class="cdm-empty">حدث خطأ أثناء تحميل البيانات.</div>
                    </div>
                `;
            }
        }
    },

    render(customer, timeline, files) {
        const body = document.querySelector("#uie-modal-body");
        if (!body) return;

        body.querySelector('[data-pane="basic"]').innerHTML   = this.renderBasicTab(customer);
        body.querySelector('[data-pane="contact"]').innerHTML = this.renderContactTab(customer, timeline);
        body.querySelector('[data-pane="dynamic"]').innerHTML = this.renderDynamicTab(customer);
        body.querySelector('[data-pane="files"]').innerHTML   = this.renderFilesTab(files);
        body.querySelector('[data-pane="actions"]').innerHTML = this.renderActionsTab(customer);

        this.bindTabEvents();
        this.bindActions(customer);
        this.bindFileUpload(customer.id);
        this.bindContactActions(customer);
    },

    /* ============================================================
       BASIC TAB
    ============================================================ */
    renderBasicTab(c) {
        return `
            <div class="cdm-fields">

                <div class="cdm-field">
                    <div class="cdm-field-label">الاسم</div>
                    <div class="cdm-field-value">${c.name}</div>
                </div>

                <div class="cdm-field">
                    <div class="cdm-field-label">الهاتف</div>
                    <div class="cdm-field-value">${c.phone || "-"}</div>
                </div>

                <div class="cdm-field">
                    <div class="cdm-field-label">البريد الإلكتروني</div>
                    <div class="cdm-field-value">${c.email || "-"}</div>
                </div>

                <div class="cdm-field">
                    <div class="cdm-field-label">العنوان</div>
                    <div class="cdm-field-value">${c.address || "-"}</div>
                </div>

                <div class="cdm-field">
                    <div class="cdm-field-label">النوع</div>
                    <div class="cdm-field-value">${c.type}</div>
                </div>

                <div class="cdm-field">
                    <div class="cdm-field-label">الحالة</div>
                    <div class="cdm-field-value">${StatusLabels[c.status] || c.status}</div>
                </div>

                <div class="cdm-field">
                    <div class="cdm-field-label">الوسوم</div>
                    <div class="cdm-field-value">${c.tags || "-"}</div>
                </div>

                <div class="cdm-field">
                    <div class="cdm-field-label">الدرجة</div>
                    <div class="cdm-field-value">${c.grade?.toUpperCase() || "-"}</div>
                </div>

                <div class="cdm-field" style="grid-column: span 2;">
                    <div class="cdm-field-label">ملاحظات</div>
                    <div class="cdm-field-value">${c.notes || "-"}</div>
                </div>

                <div class="cdm-field">
                    <div class="cdm-field-label">تاريخ الإنشاء</div>
                    <div class="cdm-field-value">${c.created_at}</div>
                </div>

                <div class="cdm-field">
                    <div class="cdm-field-label">آخر تعديل</div>
                    <div class="cdm-field-value">${c.updated_at}</div>
                </div>

            </div>
        `;
    },

    /* ============================================================
       CONTACT TAB
    ============================================================ */
    renderContactTab(c, timeline) {
        const last3 = timeline.slice(0, 3);

        const timelineHtml = last3.length
            ? last3.map(t => `
                <div class="cdm-timeline-item">
                    <div class="cdm-timeline-title">${t.title || "بدون عنوان"}</div>
                    <div class="cdm-timeline-text">${t.text || ""}</div>
                    <div class="cdm-timeline-meta">${t.created_at}</div>
                </div>
            `).join("")
            : `<div class="cdm-empty">لا يوجد تواصل سابق.</div>`;

        return `
            <div class="cdm-actions" style="margin-bottom:15px;">

                <button class="cdm-btn" data-contact="call">📞 اتصال</button>
                <button class="cdm-btn" data-contact="whatsapp">💬 واتساب</button>
                <button class="cdm-btn" data-contact="sms">📱 SMS</button>
                <button class="cdm-btn" data-contact="email">✉️ بريد إلكتروني</button>

                <button class="cdm-btn primary" data-contact="add">➕ إضافة تواصل جديد</button>
            </div>

            <div class="cdm-timeline-list">${timelineHtml}</div>

            <button class="cdm-btn" style="margin-top:15px;" data-contact="full">
                🧭 عرض السجل الكامل
            </button>
        `;
    },

    bindContactActions(c) {
        const body = document.querySelector("#uie-modal-body");
        if (!body) return;

        body.querySelectorAll("[data-contact]").forEach(btn => {
            btn.onclick = () => {
                const action = btn.dataset.contact;

                switch(action) {
                    case "call": ContactOptions.open(c.phone); break;
                    case "whatsapp": window.open(`https://wa.me/${c.phone}`, "_blank"); break;
                    case "sms": window.location.href = `sms:${c.phone}`; break;
                    case "email": window.location.href = `mailto:${c.email}`; break;
                    case "add": alert("ميزة إضافة تواصل جديد ستُدمج لاحقًا."); break;
                    case "full": window.location.href = `/customers/view_full/${c.id}`; break;
                }
            };
        });
    },

    /* ============================================================
       DYNAMIC FIELDS
    ============================================================ */
    renderDynamicTab(c) {
        let dynamic = {};
        try { dynamic = JSON.parse(c.dynamic_fields || "{}"); }
        catch { dynamic = {}; }

        const keys = Object.keys(dynamic);

        if (!keys.length) {
            return `<div class="cdm-empty">لا توجد حقول إضافية.</div>`;
        }

        return `
            <div class="cdm-fields">
                ${keys.map(k => `
                    <div class="cdm-field">
                        <div class="cdm-field-label">${k}</div>
                        <div class="cdm-field-value">${dynamic[k]}</div>
                    </div>
                `).join("")}
            </div>
        `;
    },

    /* ============================================================
       FILES TAB
    ============================================================ */
    renderFilesTab(files) {
        const list = files.length
            ? files.map(f => `
                <div class="cdm-file-item">
                    <div class="cdm-file-main">
                        <span>📄</span>
                        <div>
                            <div class="cdm-file-name">${f.name}</div>
                            <div class="cdm-file-size">${f.size}</div>
                        </div>
                    </div>
                    <div class="cdm-file-actions">
                        <a href="/customers/api/file/${f.id}/download" target="_blank">تحميل</a>
                    </div>
                </div>
            `).join("")
            : `<div class="cdm-empty">لا توجد ملفات مرفقة.</div>`;

        return `
            <div style="margin-bottom:12px;">
                <input type="file" id="cdm-file-upload" style="display:none;">
                <button class="cdm-btn primary" id="cdm-upload-btn">📤 رفع ملف</button>
            </div>

            <div class="cdm-files-list">${list}</div>
        `;
    },

    bindFileUpload(customerId) {
        const uploadBtn = document.getElementById("cdm-upload-btn");
        const fileInput = document.getElementById("cdm-file-upload");

        if (!uploadBtn || !fileInput) return;

        uploadBtn.onclick = () => fileInput.click();

        fileInput.onchange = async () => {
            const file = fileInput.files[0];
            if (!file) return;

            const formData = new FormData();
            formData.append("file", file);

            await fetch(`/customers/api/${customerId}/files`, {
                method: "POST",
                body: formData
            });

            this.loadAll(customerId);
        };
    },

    /* ============================================================
       ACTIONS TAB
    ============================================================ */
    renderActionsTab(c) {
        return `
            <div class="cdm-actions">

                <button class="cdm-btn primary" data-action="edit">
                    ✏️ تعديل العميل
                </button>

                <button class="cdm-btn danger" data-action="delete">
                    🗑️ حذف العميل
                </button>

                <button class="cdm-btn" data-action="open-page">
                    🧭 فتح صفحة التفاصيل الكاملة
                </button>

                <button class="cdm-btn" data-action="add-note">
                    📝 إضافة ملاحظة
                </button>

                <button class="cdm-btn" data-action="add-file">
                    📤 إضافة ملف
                </button>

            </div>
        `;
    },

    bindActions(c) {
        const body = document.querySelector("#uie-modal-body");
        if (!body) return;

        body.querySelector('[data-action="edit"]').onclick = () => {
            CustomerEditModal.openById(c.id);
        };

        body.querySelector('[data-action="delete"]').onclick = () => {
            UIEDeleteModal.afterDelete = () => {
                UIEModal.close();
                listing.load();
            };
            UIEDeleteModal.open(c.id, c.name);
        };

        body.querySelector('[data-action="open-page"]').onclick = () => {
            window.location.href = `/customers/view_full/${c.id}`;
        };

        body.querySelector('[data-action="add-note"]').onclick = () => {
            alert("ميزة إضافة الملاحظات ستُدمج لاحقًا.");
        };

        body.querySelector('[data-action="add-file"]').onclick = () => {
            document.getElementById("cdm-file-upload").click();
        };
    },

    /* ============================================================
       REPORTS TAB
    ============================================================ */
    async loadReports(customerId) {
        if (this.reportLoaded) return;
        this.reportLoaded = true;

        const body = document.querySelector("#uie-modal-body");
        if (!body) return;

        const loadingEl = body.querySelector(".cdm-report-loading");
        const contentEl = body.querySelector(".cdm-report-content");

        try {
            const res = await fetch(`/customers/${customerId}/report-data`);
            const json = await res.json();

            if (!json.ok) throw new Error("failed");

            const r = json.report;

            body.querySelector("#cdm-r-total-sales").innerText = r.total_sales;
            body.querySelector("#cdm-r-orders-count").innerText = r.orders_count;
            body.querySelector("#cdm-r-avg-order").innerText = r.avg_order;
            body.querySelector("#cdm-r-last-order").innerText = r.last_order || "-";

            const orders = r.orders || [];

            const tbody = body.querySelector("#cdm-last-orders-body");
            tbody.innerHTML = "";

            if (orders.length) {
                orders.slice(0, 5).forEach(o => {
                    tbody.innerHTML += `
                        <tr>
                            <td>${o.id}</td>
                            <td>${o.date}</td>
                            <td>${o.total}</td>
                            <td>${o.status}</td>
                        </tr>
                    `;
                });
            } else {
                tbody.innerHTML = `
                    <tr>
                        <td colspan="4" style="text-align:center; color:#777;">
                            لا توجد طلبات
                        </td>
                    </tr>
                `;
            }

            loadingEl.style.display = "none";
            contentEl.style.display = "block";

            this.bindReportExport(customerId);

        } catch (e) {
            loadingEl.innerHTML = `<div class="cdm-empty">تعذّر تحميل التقارير.</div>`;
        }
    },

    bindReportExport(customerId) {
        const body = document.querySelector("#uie-modal-body");
        if (!body) return;

        setTimeout(() => {
            const btnPdf = body.querySelector("#cdm-export-pdf");
            const btnExcel = body.querySelector("#cdm-export-excel");
            const btnFull = body.querySelector("#cdm-export-full-pdf");

            if (btnPdf) btnPdf.onclick = () => exportCustomerPDF(customerId);
            if (btnExcel) btnExcel.onclick = () => exportCustomerExcel(customerId);
            if (btnFull) btnFull.onclick = () => exportCustomerFullPDF(customerId);

        }, 120);
    },

    /* ============================================================
       TABS
    ============================================================ */
    bindTabEvents() {
        const body = document.querySelector("#uie-modal-body");
        if (!body) return;

        const tabs = body.querySelectorAll(".cdm-tab");
        const panes = body.querySelectorAll(".cdm-pane");

        tabs.forEach(tab => {
            tab.onclick = async () => {
                const target = tab.dataset.tab;

                tabs.forEach(t => t.classList.remove("active"));
                panes.forEach(p => p.classList.remove("active"));

                tab.classList.add("active");
                body.querySelector(`.cdm-pane[data-pane="${target}"]`).classList.add("active");

                if (target === "reports") {
                    await CustomerDetailsModal.loadReports(CustomerDetailsModal.currentId);
                }
            };
        });
    }
};