/* ============================================================
   CUSTOMER DETAILS MODAL — FINAL PREMIUM VERSION
   Snapshot + Contact + Files (Preview) + Reports
============================================================ */

const getCustomerModalBody = () => {
    const bodies = document.querySelectorAll(".uie-modal-layer .uie-modal-body");
    return bodies[bodies.length - 1] || document.querySelector("#uie-modal-body");
};

const CustomerDetailsModal = {
    currentId: null,
    reportLoaded: false,

    /* ============================================================
       OPEN MODAL
    ============================================================ */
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
            footer: [],
            size: "lg",
            mode: "center",
            class: ""
        });

        const tplRes = await fetch("/customers/details-modal-template");
        const tplHtml = await tplRes.text();

        const body = getCustomerModalBody();
        if (body) body.innerHTML = tplHtml;

        this.loadAll(id);
    },

    /* ============================================================
       LOAD ALL CUSTOMER DATA
    ============================================================ */
    async loadAll(id) {
        try {
            const safeJson = async (url, fallback) => {
                try {
                    const r = await fetch(url);
                    if (!r.ok) return fallback;
                    return await r.json();
                } catch (_) {
                    return fallback;
                }
            };

            const [details, timelineJson, filesJson, analyticsJson] = await Promise.all([
                safeJson(`/customers/api/details/${id}`, null),
                safeJson(`/customers/api/${id}/timeline`, { items: [] }),
                safeJson(`/customers/api/${id}/files`, { items: [] }),
                safeJson(`/customers/api/${id}/analytics`, { analytics: { sales: { orders_count: 0, total_sales: 0, avg_order: 0, last_order: null, last_30_total: 0, last_30_count: 0 }, engagement: { timeline_count: 0, last_contact: null, last_30_contacts_count: 0 } } })
            ]);

            if (!details || details.ok === false) {
                throw new Error("customer_details_unavailable");
            }

            const customer = details.customer || details;
            const timeline = Array.isArray(timelineJson.items) ? timelineJson.items : [];
            const files = Array.isArray(filesJson.items) ? filesJson.items : [];
            const analytics = analyticsJson.analytics || analyticsJson || { sales: {}, engagement: {} };

            this.render(customer, timeline, files, analytics);

        } catch (e) {
            const body = getCustomerModalBody();
            if (body) {
                body.innerHTML = `
                    <div class="customer-details-modal">
                        <div class="cdm-empty">حدث خطأ أثناء تحميل البيانات.</div>
                    </div>
                `;
            }
        }
    },

    /* ============================================================
       RENDER ALL TABS
    ============================================================ */
    render(customer, timeline, files, analytics) {
        const body = getCustomerModalBody();
        if (!body) return;

        // SNAPSHOT
        SnapshotTab.render(customer, analytics, timeline, files);

        // CONTACT
        body.querySelector('[data-pane="contact"]').innerHTML =
            this.renderContactTab(customer, timeline);

        // FILES
        body.querySelector('[data-pane="files"]').innerHTML =
            this.renderFilesTab(files);

        this.bindTabEvents();
        this.bindFileUpload(customer.id);
        this.bindFileActions(customer.id);
        this.bindContactActions(customer);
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

                <button class="cdm-btn" data-contact="call"><span class="uie-icon uie-icon-sm" data-icon="phone"></span> اتصال</button>
                <button class="cdm-btn" data-contact="whatsapp"><span class="uie-icon uie-icon-sm" data-icon="message-square"></span> واتساب</button>
                <button class="cdm-btn" data-contact="sms"><span class="uie-icon uie-icon-sm" data-icon="scan-line"></span> SMS</button>
                <button class="cdm-btn" data-contact="email"><span class="uie-icon uie-icon-sm" data-icon="mail"></span> بريد إلكتروني</button>

                <button class="cdm-btn primary" data-contact="add"><span class="uie-icon uie-icon-sm" data-icon="plus"></span> إضافة تواصل جديد</button>
            </div>

            <div class="cdm-timeline-list">${timelineHtml}</div>

            <button class="cdm-btn" style="margin-top:15px;" data-contact="full">
                🧭 عرض السجل الكامل
            </button>
        `;
    },

    bindContactActions(c) {
        const body = getCustomerModalBody();
        if (!body) return;

        body.querySelectorAll("[data-contact]").forEach(btn => {
            btn.onclick = () => {
                const action = btn.dataset.contact;

                switch(action) {
                    case "call": ContactOptions.open(c.phone); break;
                    case "whatsapp": window.open(`https://wa.me/${c.phone}`, "_blank"); break;
                    case "sms": window.location.href = `sms:${c.phone}`; break;
                    case "email": window.location.href = `mailto:${c.email}`; break;
                    case "add": openAddTimelineModal(c.id, c.tenant_id, window.currentUserId); break;
                    case "full": window.location.href = `/customers/view_full/${c.id}`; break;
                }
            };
        });
    },

/* ============================================================
       FILES TAB — PREMIUM VERSION
    ============================================================ */
    renderFilesTab(files) {
        const list = files.length
            ? files.map(f => `
                <div class="cdm-file-item" data-file-id="${f.id}">
                    <div class="cdm-file-main">
                        <div class="cdm-file-icon">${this.getFileIcon(f.name)}</div>
                        <div>
                            <div class="cdm-file-name">${f.name}</div>
                            <div class="cdm-file-meta">
                                <span>${(f.size / 1024).toFixed(1)} KB</span>
                                ${f.created_at ? `<span>• ${f.created_at}</span>` : ""}
                            </div>
                        </div>
                    </div>

                    <div class="cdm-file-actions">
                        <button class="cdm-btn" data-file-preview="${f.id}"><span class="uie-icon uie-icon-sm" data-icon="eye"></span> عرض</button>
                        <a class="cdm-btn" href="/customers/api/files/${f.id}/download" target="_blank"><span class="uie-icon uie-icon-sm" data-icon="download"></span> تحميل</a>
                        <button class="cdm-btn danger" data-file-delete="${f.id}"><span class="uie-icon uie-icon-sm" data-icon="trash"></span> حذف</button>
                    </div>
                </div>
            `).join("")
            : `<div class="cdm-empty">لا توجد ملفات مرفقة.</div>`;

        return `
            <div style="margin-bottom:12px;">
                <input type="file" id="cdm-file-upload" style="display:none;">
                <button class="cdm-btn primary" id="cdm-upload-btn"><span class="uie-icon uie-icon-sm" data-icon="upload"></span> رفع ملف</button>
            </div>

            <div class="cdm-files-list">${list}</div>
        `;
    },

    getFileIcon(name) {
        const ext = (name.split(".").pop() || "").toLowerCase();

        if (["png", "jpg", "jpeg", "gif", "webp"].includes(ext)) return "🖼";
        if (["pdf"].includes(ext)) return "📕";
        if (["xls", "xlsx", "csv"].includes(ext)) return "📊";
        if (["doc", "docx"].includes(ext)) return "📄";
        if (["zip", "rar", "7z"].includes(ext)) return "🗂";

        return "📁";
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

            const res = await fetch(`/customers/api/${customerId}/files`, {
                method: "POST",
                body: formData
            });

            const json = await res.json();
            if (!json.ok) {
                (window.UIE && window.UIE.notify ? window.UIE.notify.info("فشل رفع الملف") : console.info("فشل رفع الملف"));
                return;
            }

            this.loadAll(customerId);
        };
    },

    bindFileActions(customerId) {
        const body = getCustomerModalBody();
        if (!body) return;

        // حذف ملف
        body.querySelectorAll("[data-file-delete]").forEach(btn => {
            btn.onclick = async () => {
                const fileId = btn.dataset.fileDelete;

                if (!(window.UIE && window.UIE.confirm ? await window.UIE.confirm({ message: "هل أنت متأكد من حذف هذا الملف؟", danger: true }) : window.confirm("هل أنت متأكد من حذف هذا الملف؟"))) return;

                const res = await fetch(`/customers/api/${customerId}/files/${fileId}`, {
                    method: "DELETE"
                });

                const json = await res.json();
                if (!json.ok) {
                    (window.UIE && window.UIE.notify ? window.UIE.notify.info("تعذّر حذف الملف") : console.info("تعذّر حذف الملف"));
                    return;
                }

                const item = body.querySelector(`.cdm-file-item[data-file-id="${fileId}"]`);
                if (item) item.remove();
            };
        });

        // Preview (Mini Modal)
        body.querySelectorAll("[data-file-preview]").forEach(btn => {
            btn.onclick = () => {
                const fileId = btn.dataset.filePreview;

                // 🔥 إنشاء نافذة البريفيو داخل <body> إذا ما كانت موجودة
                let box = document.getElementById("cdm-mini-preview");
                if (!box) {
                    box = document.createElement("div");
                    box.id = "cdm-mini-preview";
                    box.className = "cdm-mini-preview";
                    box.innerHTML = `
                        <div class="cdm-mini-preview-box">
                            <img id="cdm-mini-preview-img" src="" alt="preview">
                            <button class="cdm-mini-preview-close"><span class="uie-icon uie-icon-sm" data-icon="x"></span></button>
                        </div>
                    `;
                    document.documentElement.appendChild(box);   // 🔥 السحر الحقيقي
                }

                const img = box.querySelector("#cdm-mini-preview-img");

                img.src = `/customers/api/files/${fileId}/download`;
                box.classList.add("show");

                // زر الإغلاق
                box.querySelector(".cdm-mini-preview-close").onclick = () => {
                    box.classList.remove("show");
                    img.src = "";
                };
            };
        });
    },

    /* ============================================================
       REPORTS TAB
    ============================================================ */
    async loadReports(customerId) {
        if (this.reportLoaded) return;
        this.reportLoaded = true;

        const body = getCustomerModalBody();
        if (!body) return;

        const loadingEl = body.querySelector(".cdm-report-loading");
        const contentEl = body.querySelector(".cdm-report-content");

        try {
            const res = await fetch(`/customers/${customerId}/report-data`);
            const json = await res.json();

            if (!json.ok) throw new Error("failed");

            const r = json.report.report;

            body.querySelector("#cdm-r-total-sales").innerText = r.kpis.total_sales;
            body.querySelector("#cdm-r-orders-count").innerText = r.kpis.orders_count;
            body.querySelector("#cdm-r-avg-order").innerText = r.kpis.avg_order;
            body.querySelector("#cdm-r-last-order").innerText = r.kpis.last_order || "-";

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
        const body = getCustomerModalBody();
        if (!body) return;

        setTimeout(() => {
            const btnPdf   = body.querySelector("#cdm-export-pdf");
            const btnExcel = body.querySelector("#cdm-export-excel");

            if (btnPdf) btnPdf.onclick = () => window.open(`/print/customer-statement/${customerId}`, "_blank");
            if (btnExcel) btnExcel.onclick = () => exportCustomerExcel(customerId);
        }, 120);
    },

    /* ============================================================
       TABS
    ============================================================ */
    bindTabEvents() {
        const body = getCustomerModalBody();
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
                    await this.loadReports(this.currentId);
                }
            };
        });
    }
};

window.CustomerDetailsModal = CustomerDetailsModal;
