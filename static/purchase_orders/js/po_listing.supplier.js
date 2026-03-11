// =============================
//  SUPPLIER SMART CARD (FINAL VERSION)
// =============================

POListing.renderSupplierCard = function(id) {
    const box = document.getElementById(`po_expand_supplier_${id}`);
    const supplier = this.suppliersMap[id];
    if (!box || !supplier) return;

    const orders = supplier.orders || [];
    const defaultMode = "overview";

    box.innerHTML = `
        <div class="po-details-inner po-smart-card">
            <div class="po-card-header">
                <div class="po-card-title">👤 ${supplier.name}</div>
                <div class="po-card-subtitle">${supplier.company || ""}</div>
            </div>

            <div class="po-card-overview">
                <div class="po-card-overview-item">
                    <div class="po-details-title">الهاتف</div>
                    <div>${supplier.phone || "-"}</div>
                </div>
                <div class="po-card-overview-item">
                    <div class="po-details-title">عدد أوامر الشراء</div>
                    <div>${orders.length}</div>
                </div>
                <div class="po-card-overview-item">
                    <div class="po-details-title">آخر أمر شراء</div>
                    <div>${orders.length ? orders[0].po_number : "-"}</div>
                </div>
            </div>

            <div class="po-mode-buttons" data-context="supplier" data-id="${id}">
                <button type="button" data-mode="overview">📌 نظرة عامة</button>
                <button type="button" data-mode="pos">🧾 أوامر الشراء</button>
            </div>

            <div class="po-mode-content" id="po_mode_supplier_${id}">
                ${this.renderSupplierModeContent(supplier, defaultMode)}
            </div>

            <div class="po-expand-actions">
                <button type="button" class="po-action-btn" data-action="edit" data-type="supplier" data-id="${id}">
                    ✏️ تعديل
                </button>

                <button type="button" class="po-action-btn" data-action="delete" data-type="supplier" data-id="${id}">
                    🗑️ حذف
                </button>

                <button type="button" class="po-action-btn" data-action="view" data-type="supplier" data-id="${id}">
                    🔍 عرض كامل
                </button>
            </div>
        </div>
    `;

    this.attachSupplierModeEvents(id);
    this.attachActionButtons();
};

POListing.renderSupplierModeContent = function(supplier, mode) {
    const orders = supplier.orders || [];

    if (mode === "overview") {
        return `
            <div class="po-mode-section">
                <div class="po-details-title">ملخص المورد</div>
                <div class="po-summary-line">🧾 عدد أوامر الشراء: ${orders.length}</div>
                ${orders.length ? `
                    <div class="po-summary-line">📅 آخر طلب: ${formatArabicDate(orders[0].date)}</div>
                    <div class="po-summary-line">💰 آخر إجمالي: ${orders[0].grand_total} ${orders[0].currency}</div>
                ` : `
                    <div class="po-summary-line">لا توجد أوامر شراء مسجلة لهذا المورد بعد.</div>
                `}
            </div>
        `;
    }

    if (mode === "pos") {
        if (!orders.length) {
            return `
                <div class="po-mode-section">
                    <div class="po-details-title">أوامر الشراء</div>
                    <div class="po-summary-line">لا توجد أوامر شراء لهذا المورد.</div>
                </div>
            `;
        }

        const rows = orders.map(po => {
            const statusClass = `po-status-${(po.status || "").toLowerCase()}`;
            return `
                <div class="po-sub-row">
                    <div class="po-sub-line1">
                        <span class="po-id-tag">${po.po_number}</span>
                        <span class="po-sub-warehouse">${po.warehouse_name || "-"}</span>
                    </div>
                    <div class="po-sub-line2">
                        <span class="po-status ${statusClass}">
                            ${po.status_label || po.status || "-"}
                        </span>
                        <span class="po-total">
                            ${po.grand_total} ${po.currency}
                        </span>
                        <span class="po-date">
                            ${formatArabicDate(po.date)}
                        </span>
                    </div>
                </div>
            `;
        }).join("");

        return `
            <div class="po-mode-section">
                <div class="po-details-title">أوامر الشراء</div>
                <div class="po-sub-list">
                    ${rows}
                </div>
            </div>
        `;
    }

    return "";
};

POListing.attachSupplierModeEvents = function(id) {
    const container = this.listEl.querySelector(`.po-mode-buttons[data-context="supplier"][data-id="${id}"]`);
    if (!container) return;

    const buttons = container.querySelectorAll("button[data-mode]");
    buttons.forEach(btn => {
        btn.addEventListener("click", (e) => {
            e.stopPropagation();

            const mode = btn.getAttribute("data-mode");
            const supplier = this.suppliersMap[id];
            const contentBox = document.getElementById(`po_mode_supplier_${id}`);
            if (!supplier || !contentBox) return;

            buttons.forEach(b => b.classList.remove("active"));
            btn.classList.add("active");

            contentBox.innerHTML = this.renderSupplierModeContent(supplier, mode);

            contentBox.classList.remove("active");
            void contentBox.offsetWidth;
            contentBox.classList.add("active");
        });
    });

    const defaultBtn = container.querySelector('button[data-mode="overview"]');
    if (defaultBtn) defaultBtn.classList.add("active");

    const contentBox = document.getElementById(`po_mode_supplier_${id}`);
    if (contentBox) contentBox.classList.add("active");
};