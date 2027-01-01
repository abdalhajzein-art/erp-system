// =============================
//  WAREHOUSE SMART CARD — PURCHASE ORDERS VERSION
// =============================

POListing.renderWarehouseCard = async function (id) {
    const box = document.getElementById(`po_expand_warehouse_${id}`);
    if (!box) return;

    box.innerHTML = `
        <div class="po-details-inner po-smart-card">
            <div class="po-details-loading">جاري تحميل بيانات المستودع...</div>
        </div>
    `;

    try {
        const res = await fetch(`/api/warehouses/${id}/full`);
        const raw = await res.json();

        if (!raw.ok) {
            box.innerHTML = `
                <div class="po-details-inner po-smart-card">
                    <div class="uie-error-box"><span class="uie-icon uie-icon-sm" data-icon="alert-triangle"></span> تعذر تحميل بيانات المستودع</div>
                </div>
            `;
            return;
        }

        const w = raw.data || raw;

        // 🔥 التطبيع (نفس FullView)
        const warehouse = w.overview ? {
            ...w.overview,
            stats: w.stats || {},
            relations: w.relations || {},
            advanced: w.advanced || {},
        } : w;

        const stats = warehouse.stats || {};
        const rel   = warehouse.relations || {};

        // 🔥 أوامر الشراء المرتبطة
        const pos = rel.last_orders || [];

        box.innerHTML = `
            <div class="po-details-inner po-smart-card">

                <div class="po-card-header">
                    <div class="po-card-title"><span class="uie-icon uie-icon-sm" data-icon="store"></span> ${warehouse.name}</div>
                    <div class="po-card-subtitle">${warehouse.location || "-"}</div>
                </div>

                <div class="po-card-overview">
                    <div class="po-card-overview-item">
                        <div class="po-details-title">عدد الأصناف</div>
                        <div>${stats.items_count}</div>
                    </div>
                    <div class="po-card-overview-item">
                        <div class="po-details-title">إجمالي الكميات</div>
                        <div>${stats.total_items_qty}</div>
                    </div>
                    <div class="po-card-overview-item">
                        <div class="po-details-title">عدد أوامر الشراء</div>
                        <div>${stats.total_orders}</div>
                    </div>
                </div>

                <div class="po-mode-buttons" data-context="warehouse" data-id="${id}">
                    <button type="button" data-mode="overview"><span class="uie-icon uie-icon-sm" data-icon="pin"></span> نظرة عامة</button>
                    <button type="button" data-mode="pos"><span class="uie-icon uie-icon-sm" data-icon="receipt"></span> أوامر الشراء</button>
                </div>

                <div class="po-mode-content" id="po_mode_warehouse_${id}">
                    ${this.renderWarehouseModeContent(warehouse, stats, pos, "overview")}
                </div>

                <div class="po-expand-actions">
                    <button type="button" class="po-action-btn" data-action="view" data-type="warehouse" data-id="${id}">
                        🔍 عرض كامل
                    </button>
                </div>
            </div>
        `;

        this.attachWarehouseModeEvents(id, warehouse, stats, pos);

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
//  MODE CONTENT RENDERER
// =============================
POListing.renderWarehouseModeContent = function (w, stats, pos, mode) {

    const modes = {

        overview: () => `
            <div class="po-mode-section">
                <div class="po-details-title">معلومات عامة</div>
                <div class="po-summary-line">الاسم: ${w.name}</div>
                <div class="po-summary-line">الموقع: ${w.location || "-"}</div>
                <div class="po-summary-line">عدد الأصناف: ${stats.items_count}</div>
                <div class="po-summary-line">عدد أوامر الشراء: ${stats.total_orders}</div>
            </div>
        `,

        pos: () => {
            if (!pos.length) return `<div class="po-summary-line">لا يوجد أوامر شراء.</div>`;

            const rows = pos.map(p => `
                <div class="po-sub-row">
                    <div class="po-sub-line1">#${p.po_id}</div>
                    <div class="po-sub-line2">
                        <span>${p.total_amount}</span>
                        <span>${formatArabicDate(p.order_date)}</span>
                    </div>
                </div>
            `).join("");

            return `
                <div class="po-mode-section">
                    <div class="po-details-title">أوامر الشراء</div>
                    <div class="po-sub-list">${rows}</div>
                </div>
            `;
        }
    };

    return modes[mode]?.() || "";
};



// =============================
//  MODE EVENTS
// =============================
POListing.attachWarehouseModeEvents = function (id, w, stats, pos) {

    const container = this.listEl.querySelector(
        `.po-mode-buttons[data-context="warehouse"][data-id="${id}"]`
    );

    if (!container) return;

    const buttons = container.querySelectorAll("button[data-mode]");
    const contentBox = document.getElementById(`po_mode_warehouse_${id}`);

    buttons.forEach(btn => {
        btn.addEventListener("click", (e) => {
            e.stopPropagation();

            const mode = btn.dataset.mode;

            buttons.forEach(b => b.classList.remove("active"));
            btn.classList.add("active");

            contentBox.innerHTML = this.renderWarehouseModeContent(w, stats, pos, mode);

            contentBox.classList.remove("active");
            contentBox.getBoundingClientRect();
            contentBox.classList.add("active");
        });
    });

    const defaultBtn = container.querySelector('[data-mode="overview"]');
    if (defaultBtn) defaultBtn.classList.add("active");

    if (contentBox) contentBox.classList.add("active");
};