// =============================
//  PO SMART CARD (FINAL VERSION)
// =============================

POListing.renderPOCard = async function(id) {
    const box = document.getElementById(`po_expand_po_${id}`);
    if (!box) return;

    box.innerHTML = `
        <div class="po-details-inner po-smart-card">
            <div class="po-details-loading">جاري تحميل تفاصيل أمر الشراء...</div>
        </div>
    `;

    try {
        const res = await fetch(`/purchase-orders/api/details/${id}`);
        const data = await res.json();

        if (!data || !data.ok || !data.order) {
            box.innerHTML = `
                <div class="po-details-inner po-smart-card">
                    <div class="uie-error-box">⚠️ تعذر تحميل تفاصيل أمر الشراء</div>
                </div>
            `;
            return;
        }

        const o = data.order;
        const items = data.items || [];
        const files = data.files || [];
        const timeline = data.timeline || [];

        const defaultMode = "overview";

        box.innerHTML = `
            <div class="po-details-inner po-smart-card">
                <div class="po-card-header">
                    <div class="po-card-title">🧾 أمر شراء ${o.po_number}</div>
                    <div class="po-card-subtitle">${o.supplier?.name || "-"}</div>
                </div>

                <div class="po-card-overview">
                    <div class="po-card-overview-item">
                        <div class="po-details-title">الحالة</div>
                        <div>${o.status_label || o.status || "-"}</div>
                    </div>
                    <div class="po-card-overview-item">
                        <div class="po-details-title">التاريخ</div>
                        <div>${formatArabicDate(o.order_date)}</div>
                    </div>
                    <div class="po-card-overview-item">
                        <div class="po-details-title">الإجمالي</div>
                        <div>${o.total_amount}</div>
                    </div>
                </div>

                <div class="po-mode-buttons" data-context="po" data-id="${o.id}">
                    <button type="button" data-mode="overview">📌 نظرة عامة</button>
                    <button type="button" data-mode="items">📦 الأصناف</button>
                    <button type="button" data-mode="files">📁 الملفات</button>
                    <button type="button" data-mode="timeline">🕒 النشاط</button>
                </div>

                <div class="po-mode-content" id="po_mode_po_${o.id}">
                    ${this.renderPOModeContent(o, items, files, timeline, defaultMode)}
                </div>

                <div class="po-expand-actions">
                    <button type="button" class="po-action-btn" data-action="edit" data-type="po" data-id="${o.id}">
                        ✏️ تعديل
                    </button>

                    <button type="button" class="po-action-btn" data-action="delete" data-type="po" data-id="${o.id}">
                        🗑️ حذف
                    </button>

                    <button type="button" class="po-action-btn" data-action="view" data-type="po" data-id="${o.id}">
                        🔍 عرض كامل
                    </button>
                </div>
            </div>
        `;

        this.attachPOModeEvents(o.id, o, items, files, timeline);
        this.attachActionButtons();

    } catch (err) {
        console.error(err);
        box.innerHTML = `
            <div class="po-details-inner po-smart-card">
                <div class="uie-error-box">⚠️ لم يتم الاتصال بالخادم</div>
            </div>
        `;
    }
};

POListing.renderPOModeContent = function(o, items, files, timeline, mode) {
    if (mode === "overview") {
        return `
            <div class="po-mode-section">
                <div class="po-details-title">ملخص أمر الشراء</div>
                <div class="po-summary-line">👤 المورد: ${o.supplier?.name || "-"}</div>
                <div class="po-summary-line">🏬 المستودع: ${o.warehouse?.name || "-"}</div>
                <div class="po-summary-line">📅 التاريخ: ${formatArabicDate(o.order_date)}</div>
                <div class="po-summary-line">💰 الإجمالي: ${o.total_amount}</div>
                <div class="po-summary-line">📝 ملاحظات: ${o.notes || "-"}</div>
            </div>
        `;
    }

    if (mode === "items") {
        if (!items.length) {
            return `
                <div class="po-mode-section">
                    <div class="po-details-title">الأصناف</div>
                    <div class="po-summary-line">لا توجد أصناف في هذا الطلب.</div>
                </div>
            `;
        }

        if (this.isMobile()) {
            const cards = items.map(i => `
                <div class="po-sub-row">
                    <div class="po-sub-line1">
                        <span class="po-id-tag">${i.name}</span>
                        <span class="po-total">${i.total}</span>
                    </div>
                    <div class="po-sub-line2">
                        <span>الكمية: ${i.quantity}</span>
                        <span>السعر: ${i.unit_price}</span>
                    </div>
                </div>
            `).join("");

            return `
                <div class="po-mode-section">
                    <div class="po-details-title">الأصناف</div>
                    <div class="po-sub-list">${cards}</div>
                </div>
            `;
        }

        const rows = items.map(i => `
            <tr>
                <td>${i.name}</td>
                <td>${i.quantity}</td>
                <td>${i.unit_price}</td>
                <td>${i.total}</td>
            </tr>
        `).join("");

        return `
            <div class="po-mode-section">
                <div class="po-details-title">الأصناف</div>
                <table class="po-items-table">
                    <tr><th>الصنف</th><th>الكمية</th><th>السعر</th><th>الإجمالي</th></tr>
                    ${rows}
                </table>
            </div>
        `;
    }

    if (mode === "files") {
        if (!files.length) {
            return `
                <div class="po-mode-section">
                    <div class="po-details-title">الملفات</div>
                    <div class="po-summary-line">لا يوجد ملفات مرفقة.</div>
                </div>
            `;
        }

        const rows = files.map(f => `
            <div class="po-file">${f.name}</div>
        `).join("");

        return `
            <div class="po-mode-section">
                <div class="po-details-title">الملفات</div>
                <div class="po-files">${rows}</div>
            </div>
        `;
    }

    if (mode === "timeline") {
        if (!timeline.length) {
            return `
                <div class="po-mode-section">
                    <div class="po-details-title">النشاط</div>
                    <div class="po-summary-line">لا يوجد نشاط مسجل بعد.</div>
                </div>
            `;
        }

        const rows = timeline.map(t => `
            <div class="po-timeline-row">
                <div class="po-timeline-line1">${t.action}</div>
                <div class="po-timeline-line2">
                    <span>${t.created_at}</span>
                    ${t.note ? `<span>— ${t.note}</span>` : ""}
                </div>
            </div>
        `).join("");

        return `
            <div class="po-mode-section">
                <div class="po-details-title">النشاط</div>
                <div class="po-timeline">${rows}</div>
            </div>
        `;
    }

    return "";
};

POListing.attachPOModeEvents = function(id, o, items, files, timeline) {
    const container = this.listEl.querySelector(`.po-mode-buttons[data-context="po"][data-id="${id}"]`);
    if (!container) return;

    const buttons = container.querySelectorAll("button[data-mode]");
    buttons.forEach(btn => {
        btn.addEventListener("click", (e) => {
            e.stopPropagation();

            const mode = btn.getAttribute("data-mode");
            const contentBox = document.getElementById(`po_mode_po_${id}`);
            if (!contentBox) return;

            buttons.forEach(b => b.classList.remove("active"));
            btn.classList.add("active");

            contentBox.innerHTML = this.renderPOModeContent(o, items, files, timeline, mode);

            contentBox.classList.remove("active");
            void contentBox.offsetWidth;
            contentBox.classList.add("active");
        });
    });

    const defaultBtn = container.querySelector('button[data-mode="overview"]');
    if (defaultBtn) defaultBtn.classList.add("active");

    const contentBox = document.getElementById(`po_mode_po_${id}`);
    if (contentBox) contentBox.classList.add("active");
};