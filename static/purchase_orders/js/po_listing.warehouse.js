// =============================
//  WAREHOUSE SMART CARD (FINAL VERSION)
// =============================

POListing.renderWarehouseCard = async function(id) {
    const box = document.getElementById(`po_expand_warehouse_${id}`);
    if (!box) return;

    box.innerHTML = `
        <div class="po-details-inner po-smart-card">
            <div class="po-details-loading">جاري تحميل بيانات المستودع...</div>
        </div>
    `;

    try {
        const res = await fetch(`/purchase-orders/api/warehouse-details/${id}`);
        const data = await res.json();

        if (!data || !data.ok) {
            box.innerHTML = `
                <div class="po-details-inner po-smart-card">
                    <div class="uie-error-box">⚠️ تعذر تحميل بيانات المستودع</div>
                </div>
            `;
            return;
        }

        const w = data.warehouse;
        const stats = data.stats;
        const pos = data.purchase_orders || [];
        const defaultMode = "overview";

        box.innerHTML = `
            <div class="po-details-inner po-smart-card">

                <div class="po-card-header">
                    <div class="po-card-title">🏬 ${w.name}</div>
                    <div class="po-card-subtitle">${w.location || "-"}</div>
                </div>

                <div class="po-card-overview">
                    <div class="po-card-overview-item">
                        <div class="po-details-title">عدد أوامر الشراء</div>
                        <div>${stats.po_count}</div>
                    </div>
                    <div class="po-card-overview-item">
                        <div class="po-details-title">آخر أمر شراء</div>
                        <div>${stats.last_po_number || "-"}</div>
                    </div>
                    <div class="po-card-overview-item">
                        <div class="po-details-title">إجمالي المشتريات</div>
                        <div>${stats.total_purchases}</div>
                    </div>
                </div>

                <div class="po-mode-buttons" data-context="warehouse" data-id="${id}">
                    <button type="button" data-mode="overview">📌 نظرة عامة</button>
                    <button type="button" data-mode="pos">🧾 أوامر الشراء</button>
                </div>

                <div class="po-mode-content" id="po_mode_warehouse_${id}">
                    ${this.renderWarehouseModeContent(w, stats, pos, defaultMode)}
                </div>

                <div class="po-expand-actions">
                    <button type="button" class="po-action-btn" data-action="edit" data-type="warehouse" data-id="${id}">
                        ✏️ تعديل
                    </button>

                    <button type="button" class="po-action-btn" data-action="delete" data-type="warehouse" data-id="${id}">
                        🗑️ حذف
                    </button>

                    <button type="button" class="po-action-btn" data-action="view" data-type="warehouse" data-id="${id}">
                        🔍 عرض كامل
                    </button>
                </div>
            </div>
        `;

        this.attachWarehouseModeEvents(id, w, stats, pos);
        this.attachActionButtons();

    } catch (err) {
        box.innerHTML = `
            <div class="po-details-inner po-smart-card">
                <div class="uie-error-box">⚠️ لم يتم الاتصال بالخادم</div>
            </div>
        `;
    }
};

POListing.renderWarehouseModeContent = function(w, stats, pos, mode) {
    if (mode === "overview") {
        return `
            <div class="po-mode-section">
                <div class="po-details-title">معلومات عامة</div>
                <div class="po-summary-line">الاسم: ${w.name}</div>
                <div class="po-summary-line">الموقع: ${w.location || "-"}</div>
                <div class="po-summary-line">عدد أوامر الشراء: ${stats.po_count}</div>
            </div>
        `;
    }

    if (mode === "pos") {
        if (!pos.length) {
            return `<div class="po-summary-line">لا يوجد أوامر شراء.</div>`;
        }

        const rows = pos.map(p => `
            <div class="po-sub-row">
                <div class="po-sub-line1">${p.po_number}</div>
                <div class="po-sub-line2">
                    <span>${p.total}</span>
                    <span>${formatArabicDate(p.date)}</span>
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

    return "";
};

POListing.attachWarehouseModeEvents = function(id, w, stats, pos) {
    const container = this.listEl.querySelector(`.po-mode-buttons[data-context="warehouse"][data-id="${id}"]`);
    if (!container) return;

    const buttons = container.querySelectorAll("button[data-mode]");
    buttons.forEach(btn => {
        btn.addEventListener("click", (e) => {
            e.stopPropagation();

            const mode = btn.getAttribute("data-mode");
            const contentBox = document.getElementById(`po_mode_warehouse_${id}`);
            if (!contentBox) return;

            buttons.forEach(b => b.classList.remove("active"));
            btn.classList.add("active");

            contentBox.innerHTML = this.renderWarehouseModeContent(w, stats, pos, mode);

            contentBox.classList.remove("active");
            void contentBox.offsetWidth;
            contentBox.classList.add("active");
        });
    });

    const defaultBtn = container.querySelector('button[data-mode="overview"]');
    if (defaultBtn) defaultBtn.classList.add("active");

    const contentBox = document.getElementById(`po_mode_warehouse_${id}`);
    if (contentBox) contentBox.classList.add("active");
};