// =============================
//  SO SMART CARD — ENTERPRISE FINAL VERSION
// =============================

SOListing.renderSOCard = async function(id) {
    const box = document.getElementById(`so_expand_so_${id}`);
    if (!box) return;

    // -----------------------------
    //  Loading State
    // -----------------------------
    box.innerHTML = `
        <div class="so-details-inner so-smart-card">
            <div class="so-details-loading">جاري تحميل تفاصيل أمر البيع...</div>
        </div>
    `;

    try {
        // -----------------------------
        //  API — FULL VIEW ENDPOINT
        // -----------------------------
        const res = await fetch(`/api/sales-orders/${id}/full`);
        const raw = await res.json();

        if (!raw?.ok) {
            box.innerHTML = `
                <div class="so-details-inner so-smart-card">
                    <div class="uie-error-box"><span class="uie-icon uie-icon-sm" data-icon="alert-triangle"></span> تعذر تحميل تفاصيل أمر البيع</div>
                </div>
            `;
            return;
        }

        // بعض الواجهات ترجع {order: {...}}
        const o = raw.order || raw;

        const items    = o.items    || [];
        const totals   = o.totals   || {};
        const timeline = o.timeline || [];
        const files    = o.files    || [];

        const defaultMode = "overview";

        // -----------------------------
        //  Render Smart Card
        // -----------------------------
        box.innerHTML = `
            <div class="so-details-inner so-smart-card">

                <!-- HEADER -->
                <div class="so-card-header">
                    <div class="so-card-title"><span class="uie-icon uie-icon-sm" data-icon="receipt"></span> أمر بيع #${o.id}</div>
                    <div class="so-card-subtitle">${o.customer?.name || "-"}</div>
                </div>

                <!-- OVERVIEW -->
                <div class="so-card-overview">
                    <div class="so-card-overview-item">
                        <div class="so-details-title">الحالة</div>
                        <div>${o.status || "-"}</div>
                    </div>

                    <div class="so-card-overview-item">
                        <div class="so-details-title">التاريخ</div>
                        <div>${formatArabicDate(o.order_date)}</div>
                    </div>

                    <div class="so-card-overview-item">
                        <div class="so-details-title">الإجمالي</div>
                        <div>${totals.total_amount || 0}</div>
                    </div>
                </div>

                <!-- MODE BUTTONS -->
                <div class="so-mode-buttons" data-context="so" data-id="${o.id}">
                    <button type="button" data-mode="overview"><span class="uie-icon uie-icon-sm" data-icon="pin"></span> نظرة عامة</button>
                    <button type="button" data-mode="items"><span class="uie-icon uie-icon-sm" data-icon="box"></span> الأصناف</button>
                    <button type="button" data-mode="files"><span class="uie-icon uie-icon-sm" data-icon="folder"></span> الملفات</button>
                    <button type="button" data-mode="timeline"><span class="uie-icon uie-icon-sm" data-icon="history"></span> النشاط</button>
                </div>

                <!-- MODE CONTENT -->
                <div class="so-mode-content" id="so_mode_so_${o.id}">
                    ${this.renderSOModeContent(o, items, files, timeline, defaultMode)}
                </div>

                <!-- ACTIONS -->
                <div class="so-expand-actions">
                    <button type="button" class="so-action-btn" data-action="edit" data-type="so" data-id="${o.id}">
                        ✏️ تعديل
                    </button>

                    <button type="button" class="so-action-btn" data-action="delete" data-type="so" data-id="${o.id}">
                        🗑️ حذف
                    </button>

                    <button type="button" class="so-action-btn" data-action="view" data-type="so" data-id="${o.id}">
                        🔍 عرض كامل
                    </button>
                </div>
            </div>
        `;

        // -----------------------------
        //  Mode Events
        // -----------------------------
        this.attachSOModeEvents(o.id, o, items, files, timeline);

        // -----------------------------
        //  Action Buttons
        // -----------------------------
        

    } catch (err) {
        console.error(err);
        box.innerHTML = `
            <div class="so-details-inner so-smart-card">
                <div class="uie-error-box"><span class="uie-icon uie-icon-sm" data-icon="alert-triangle"></span> لم يتم الاتصال بالخادم</div>
            </div>
        `;
    }
};



// =============================
//  MODE CONTENT RENDERER — ENTERPRISE VERSION
// =============================
SOListing.renderSOModeContent = function(o, items, files, timeline, mode) {

    // -----------------------------
    //  OVERVIEW
    // -----------------------------
    if (mode === "overview") {
        return `
            <div class="so-mode-section">
                <div class="so-details-title">ملخص أمر البيع</div>

                <div class="so-summary-line"><span class="uie-icon uie-icon-sm" data-icon="user"></span> العميل: ${o.customer?.name || "-"}</div>
                <div class="so-summary-line"><span class="uie-icon uie-icon-sm" data-icon="store"></span> المستودع: ${o.warehouse?.name || "-"}</div>
                <div class="so-summary-line"><span class="uie-icon uie-icon-sm" data-icon="calendar"></span> التاريخ: ${formatArabicDate(o.order_date)}</div>
                <div class="so-summary-line"><span class="uie-icon uie-icon-sm" data-icon="banknote"></span> الإجمالي: ${o.totals?.total_amount || 0}</div>
                <div class="so-summary-line"><span class="uie-icon uie-icon-sm" data-icon="file-text"></span> ملاحظات: ${o.notes || "-"}</div>
            </div>
        `;
    }

    // -----------------------------
    //  ITEMS
    // -----------------------------
    if (mode === "items") {

        if (!items.length) {
            return `
                <div class="so-mode-section">
                    <div class="so-details-title">الأصناف</div>
                    <div class="so-summary-line">لا توجد أصناف في هذا الطلب.</div>
                </div>
            `;
        }

        // Mobile Cards
        if (this.isMobile()) {
            const cards = items.map(i => `
                <div class="so-sub-row">
                    <div class="so-sub-line1">
                        <span class="so-id-tag">${i.item?.name}</span>
                        <span class="so-total">${i.total_price}</span>
                    </div>

                    <div class="so-sub-line2">
                        <span>الكمية: ${i.quantity}</span>
                        <span>السعر: ${i.unit_price}</span>
                    </div>
                </div>
            `).join("");

            return `
                <div class="so-mode-section">
                    <div class="so-details-title">الأصناف</div>
                    <div class="so-sub-list">${cards}</div>
                </div>
            `;
        }

        // Desktop Table
        const rows = items.map(i => `
            <tr>
                <td>${i.item?.name}</td>
                <td>${i.quantity}</td>
                <td>${i.unit_price}</td>
                <td>${i.total_price}</td>
            </tr>
        `).join("");

        return `
            <div class="so-mode-section">
                <div class="so-details-title">الأصناف</div>
                <table class="so-items-table">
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
                <div class="so-mode-section">
                    <div class="so-details-title">الملفات</div>
                    <div class="so-summary-line">لا يوجد ملفات مرفقة.</div>
                </div>
            `;
        }

        const rows = files.map(f => `
            <div class="so-file">${f.name}</div>
        `).join("");

        return `
            <div class="so-mode-section">
                <div class="so-details-title">الملفات</div>
                <div class="so-files">${rows}</div>
            </div>
        `;
    }

    // -----------------------------
    //  TIMELINE
    // -----------------------------
    if (mode === "timeline") {

        if (!timeline.length) {
            return `
                <div class="so-mode-section">
                    <div class="so-details-title">النشاط</div>
                    <div class="so-summary-line">لا يوجد نشاط مسجل بعد.</div>
                </div>
            `;
        }

        const rows = timeline.map(t => `
            <div class="so-timeline-row">
                <div class="so-timeline-line1">${t.action}</div>
                <div class="so-timeline-line2">
                    <span>${t.created_at}</span>
                    ${t.note ? `<span>— ${t.note}</span>` : ""}
                </div>
            </div>
        `).join("");

        return `
            <div class="so-mode-section">
                <div class="so-details-title">النشاط</div>
                <div class="so-timeline">${rows}</div>
            </div>
        `;
    }

    return "";
};



// =============================
//  MODE EVENTS — ENTERPRISE VERSION
// =============================
SOListing.attachSOModeEvents = function(id, o, items, files, timeline) {

    const container = this.listEl.querySelector(
        `.so-mode-buttons[data-context="so"][data-id="${id}"]`
    );

    if (!container) return;

    const buttons = container.querySelectorAll("button[data-mode]");
    const contentBox = document.getElementById(`so_mode_so_${id}`);

    buttons.forEach(btn => {
        btn.addEventListener("click", (e) => {
            e.stopPropagation();

            const mode = btn.dataset.mode;
            if (!contentBox) return;

            // Active state
            buttons.forEach(b => b.classList.remove("active"));
            btn.classList.add("active");

            // Render mode
            contentBox.innerHTML = this.renderSOModeContent(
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