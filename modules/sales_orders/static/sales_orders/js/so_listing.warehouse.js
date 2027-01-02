// =============================
//  WAREHOUSE SMART CARD — FINAL FIXED VERSION
// =============================

SOListing.renderWarehouseCard = async function (id) {
    const box = document.getElementById(`so_expand_warehouse_${id}`);
    if (!box) return;

    box.innerHTML = `
        <div class="so-details-inner so-smart-card">
            <div class="so-details-loading">جاري تحميل بيانات المستودع...</div>
        </div>
    `;

    try {
        const res = await fetch(`/api/warehouses/${id}/full`);
        const raw = await res.json();

        if (!raw.ok) {
            box.innerHTML = `
                <div class="so-details-inner so-smart-card">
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

        const sos = rel.last_orders || [];

        box.innerHTML = `
            <div class="so-details-inner so-smart-card">

                <div class="so-card-header">
                    <div class="so-card-title"><span class="uie-icon uie-icon-sm" data-icon="store"></span> ${warehouse.name}</div>
                    <div class="so-card-subtitle">${warehouse.location || "-"}</div>
                </div>

                <div class="so-card-overview">
                    <div class="so-card-overview-item">
                        <div class="so-details-title">عدد الأصناف</div>
                        <div>${stats.items_count}</div>
                    </div>
                    <div class="so-card-overview-item">
                        <div class="so-details-title">إجمالي الكميات</div>
                        <div>${stats.total_items_qty}</div>
                    </div>
                    <div class="so-card-overview-item">
                        <div class="so-details-title">عدد أوامر البيع</div>
                        <div>${stats.total_orders}</div>
                    </div>
                </div>

                <div class="so-mode-buttons" data-context="warehouse" data-id="${id}">
                    <button type="button" data-mode="overview"><span class="uie-icon uie-icon-sm" data-icon="pin"></span> نظرة عامة</button>
                    <button type="button" data-mode="sos"><span class="uie-icon uie-icon-sm" data-icon="receipt"></span> أوامر البيع</button>
                </div>

                <div class="so-mode-content" id="so_mode_warehouse_${id}">
                    ${this.renderWarehouseModeContent(warehouse, stats, sos, "overview")}
                </div>

                <div class="so-expand-actions">
                    <button type="button" class="so-action-btn" data-action="view" data-type="warehouse" data-id="${id}">
                        🔍 عرض كامل
                    </button>
                </div>
            </div>
        `;

        this.attachWarehouseModeEvents(id, warehouse, stats, sos);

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
//  MODE CONTENT RENDERER
// =============================
SOListing.renderWarehouseModeContent = function (w, stats, sos, mode) {

    const modes = {

        overview: () => `
            <div class="so-mode-section">
                <div class="so-details-title">معلومات عامة</div>
                <div class="so-summary-line">الاسم: ${w.name}</div>
                <div class="so-summary-line">الموقع: ${w.location || "-"}</div>
                <div class="so-summary-line">عدد الأصناف: ${stats.items_count}</div>
                <div class="so-summary-line">عدد أوامر البيع: ${stats.total_orders}</div>
            </div>
        `,

        sos: () => {
            if (!sos.length) return `<div class="so-summary-line">لا يوجد أوامر بيع.</div>`;

            const rows = sos.map(s => `
                <div class="so-sub-row">
                    <div class="so-sub-line1">#${s.so_id}</div>
                    <div class="so-sub-line2">
                        <span>${s.total_amount}</span>
                        <span>${formatArabicDate(s.order_date)}</span>
                    </div>
                </div>
            `).join("");

            return `
                <div class="so-mode-section">
                    <div class="so-details-title">أوامر البيع</div>
                    <div class="so-sub-list">${rows}</div>
                </div>
            `;
        }
    };

    return modes[mode]?.() || "";
};



// =============================
//  MODE EVENTS
// =============================
SOListing.attachWarehouseModeEvents = function (id, w, stats, sos) {

    const container = this.listEl.querySelector(
        `.so-mode-buttons[data-context="warehouse"][data-id="${id}"]`
    );

    if (!container) return;

    const buttons = container.querySelectorAll("button[data-mode]");
    const contentBox = document.getElementById(`so_mode_warehouse_${id}`);

    buttons.forEach(btn => {
        btn.addEventListener("click", (e) => {
            e.stopPropagation();

            const mode = btn.dataset.mode;

            buttons.forEach(b => b.classList.remove("active"));
            btn.classList.add("active");

            contentBox.innerHTML = this.renderWarehouseModeContent(w, stats, sos, mode);

            contentBox.classList.remove("active");
            contentBox.getBoundingClientRect();
            contentBox.classList.add("active");
        });
    });

    const defaultBtn = container.querySelector('[data-mode="overview"]');
    if (defaultBtn) defaultBtn.classList.add("active");

    if (contentBox) contentBox.classList.add("active");
};