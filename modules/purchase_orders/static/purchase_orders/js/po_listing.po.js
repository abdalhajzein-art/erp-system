// =============================
//  PO SMART CARD — ENTERPRISE FINAL VERSION (FIXED)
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
        const res = await fetch(`/api/purchase-orders/${id}/full`);
        const raw = await res.json();

        if (!raw?.ok) {
            box.innerHTML = `
                <div class="po-details-inner po-smart-card">
                    <div class="uie-error-box"><span class="uie-icon uie-icon-sm" data-icon="alert-triangle"></span> تعذر تحميل تفاصيل أمر الشراء</div>
                </div>
            `;
            return;
        }

        const o        = raw.order || {};
        const items    = raw.items || [];
        const files    = raw.files || [];
        const timeline = raw.timeline || [];
        const totals   = raw.extra || {};

        const defaultMode = "overview";

        box.innerHTML = `
            <div class="po-details-inner po-smart-card">

                <!-- HEADER -->
                <div class="po-card-header">
                    <div class="po-card-title"><span class="uie-icon uie-icon-sm" data-icon="receipt"></span> أمر شراء ${o.po_number}</div>
                    <div class="po-card-subtitle">${o.supplier?.name || "-"}</div>
                </div>

                <!-- OVERVIEW -->
                <div class="po-card-overview">
                    <div class="po-card-overview-item">
                        <div class="po-details-title">الحالة</div>
                        <div>${o.status || "-"}</div>
                    </div>

                    <div class="po-card-overview-item">
                        <div class="po-details-title">التاريخ</div>
                        <div>${formatArabicDate(o.order_date)}</div>
                    </div>

                    <div class="po-card-overview-item">
                        <div class="po-details-title">الإجمالي</div>
                        <div>${o.total_amount || 0}</div>
                    </div>
                </div>

                <!-- MODE BUTTONS -->
                <div class="po-mode-buttons" data-context="po" data-id="${id}">
                    <button type="button" data-mode="overview"><span class="uie-icon uie-icon-sm" data-icon="pin"></span> نظرة عامة</button>
                    <button type="button" data-mode="items"><span class="uie-icon uie-icon-sm" data-icon="box"></span> الأصناف</button>
                    <button type="button" data-mode="files"><span class="uie-icon uie-icon-sm" data-icon="folder"></span> الملفات</button>
                    <button type="button" data-mode="timeline"><span class="uie-icon uie-icon-sm" data-icon="history"></span> النشاط</button>
                </div>

                <!-- MODE CONTENT -->
                <div class="po-mode-content" id="po_mode_po_${id}">
                    ${this.renderPOModeContent(o, items, files, timeline, defaultMode)}
                </div>

                <!-- ACTIONS -->
                <div class="po-expand-actions">
                    <button type="button" class="po-action-btn" data-action="edit" data-type="po" data-id="${id}">
                        ✏️ تعديل
                    </button>

                    <button type="button" class="po-action-btn" data-action="delete" data-type="po" data-id="${id}">
                        🗑️ حذف
                    </button>

                    <button type="button" class="po-action-btn" data-action="view" data-type="po" data-id="${id}">
                        🔍 عرض كامل
                    </button>
                </div>
            </div>
        `;

        this.attachPOModeEvents(id, o, items, files, timeline);

    } catch (err) {
        console.error(err);
        box.innerHTML = `
            <div class="po-details-inner po-smart-card">
                <div class="uie-error-box"><span class="uie-icon uie-icon-sm" data-icon="alert-triangle"></span> لم يتم الاتصال بالخادم</div>
            </div>
        `;
    }
};


// =============================
//  MODE CONTENT RENDERER — FIXED
// =============================
POListing.renderPOModeContent = function(o, items, files, timeline, mode) {

    // -----------------------------
    //  OVERVIEW
    // -----------------------------
    if (mode === "overview") {
        return `
            <div class="po-mode-section">
                <div class="po-details-title">ملخص أمر الشراء</div>

                <div class="po-summary-line"><span class="uie-icon uie-icon-sm" data-icon="user"></span> المورد: ${o.supplier?.name || "-"}</div>
                <div class="po-summary-line"><span class="uie-icon uie-icon-sm" data-icon="store"></span> المستودع: ${o.warehouse?.name || "-"}</div>
                <div class="po-summary-line"><span class="uie-icon uie-icon-sm" data-icon="calendar"></span> التاريخ: ${formatArabicDate(o.order_date)}</div>
                <div class="po-summary-line"><span class="uie-icon uie-icon-sm" data-icon="banknote"></span> الإجمالي: ${o.total_amount || 0}</div>
                <div class="po-summary-line"><span class="uie-icon uie-icon-sm" data-icon="file-text"></span> ملاحظات: ${o.notes || "-"}</div>
            </div>
        `;
    }

    // -----------------------------
    //  ITEMS
    // -----------------------------
    if (mode === "items") {

        if (!items.length) {
            return `
                <div class="po-mode-section">
                    <div class="po-details-title">الأصناف</div>
                    <div class="po-summary-line">لا توجد أصناف في هذا الطلب.</div>
                </div>
            `;
        }

        // Mobile Cards
        if (this.isMobile()) {
            const cards = items.map(i => `
                <div class="po-sub-row">
                    <div class="po-sub-line1">
                        <span class="po-id-tag">${i.name}</span>
                        <span class="po-total">${i.total_price}</span>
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

        // Desktop Table
        const rows = items.map(i => `
            <tr>
                <td>${i.name}</td>
                <td>${i.quantity}</td>
                <td>${i.unit_price}</td>
                <td>${i.total_price}</td>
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

    // -----------------------------
    //  FILES
    // -----------------------------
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
            <div class="po-file">${f.filename}</div>
        `).join("");

        return `
            <div class="po-mode-section">
                <div class="po-details-title">الملفات</div>
                <div class="po-files">${rows}</div>
            </div>
        `;
    }

    // -----------------------------
    //  TIMELINE
    // -----------------------------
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



// =============================
//  MODE EVENTS — FIXED
// =============================
POListing.attachPOModeEvents = function(id, o, items, files, timeline) {

    const container = this.listEl.querySelector(
        `.po-mode-buttons[data-context="po"][data-id="${id}"]`
    );

    if (!container) return;

    const buttons = container.querySelectorAll("button[data-mode]");
    const contentBox = document.getElementById(`po_mode_po_${id}`);

    buttons.forEach(btn => {
        btn.addEventListener("click", (e) => {
            e.stopPropagation();

            const mode = btn.dataset.mode;
            if (!contentBox) return;

            // Active state
            buttons.forEach(b => b.classList.remove("active"));
            btn.classList.add("active");

            // Render mode
            contentBox.innerHTML = this.renderPOModeContent(
                o, items, files, timeline, mode
            );

            // Animation
            contentBox.classList.remove("active");
            contentBox.getBoundingClientRect();
            contentBox.classList.add("active");
        });
    });

    // Default mode
    const defaultBtn = container.querySelector('[data-mode="overview"]');
    if (defaultBtn) defaultBtn.classList.add("active");

    if (contentBox) contentBox.classList.add("active");
};