// =============================
//  SUPPLIER SMART CARD — ENTERPRISE FINAL VERSION
// =============================

POListing.renderSupplierCard = async function (id) {
    const box = document.getElementById(`po_expand_supplier_${id}`);
    if (!box) return;

    const res = await fetch(`/api/suppliers/${id}/full`);
    const raw = await res.json();
    if (!raw.ok) return;

    const supplier = raw.data;
    POListing.suppliersMap[id] = supplier;

    const orders = supplier.orders || [];
    const defaultMode = "overview";

    box.innerHTML = `
        <div class="po-details-inner po-smart-card">

            <div class="po-card-header">
                <div class="po-card-title"><span class="uie-icon uie-icon-sm" data-icon="user"></span> ${supplier.name}</div>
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
                <button type="button" data-mode="overview"><span class="uie-icon uie-icon-sm" data-icon="pin"></span> نظرة عامة</button>
                <button type="button" data-mode="pos"><span class="uie-icon uie-icon-sm" data-icon="receipt"></span> أوامر الشراء</button>
            </div>

            <div class="po-mode-content" id="po_mode_supplier_${id}">
                ${this.renderSupplierModeContent(supplier, defaultMode)}
            </div>

            <div class="po-expand-actions">
                <button type="button" class="po-action-btn" data-action="view" data-type="supplier" data-id="${id}">
                    🔍 عرض كامل
                </button>
            </div>
        </div>
    `;

    this.attachSupplierModeEvents(id);
};


// =============================
//  SUPPLIER MODE CONTENT
// =============================
POListing.renderSupplierModeContent = function (supplier, mode) {

    const orders = supplier.orders || [];

    const modes = {
        overview: () => `
            <div class="po-mode-section">
                <div class="po-details-title">معلومات عامة</div>
                <div class="po-summary-line">الاسم: ${supplier.name || "-"}</div>
                <div class="po-summary-line">الشركة: ${supplier.company || "-"}</div>
                <div class="po-summary-line">الهاتف: ${supplier.phone || "-"}</div>
                <div class="po-summary-line">عدد الطلبات: ${orders.length}</div>
            </div>
        `,

        pos: () => {
            if (!orders.length)
                return `<div class="po-summary-line">لا يوجد أوامر شراء.</div>`;

            const rows = orders.map(o => `
                <div class="po-sub-row">
                    <div class="po-sub-line1">رقم الأمر: ${o.po_number}</div>
                    <div class="po-sub-line2">التاريخ: ${o.order_date}</div>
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
//  SUPPLIER MODE EVENTS
// =============================
POListing.attachSupplierModeEvents = function (id) {

    const container = this.listEl.querySelector(
        `.po-mode-buttons[data-context="supplier"][data-id="${id}"]`
    );

    if (!container) return;

    const supplier = this.suppliersMap[id];
    const buttons = container.querySelectorAll("button[data-mode]");
    const contentBox = document.getElementById(`po_mode_supplier_${id}`);

    buttons.forEach(btn => {
        btn.addEventListener("click", (e) => {
            e.stopPropagation();

            const mode = btn.dataset.mode;

            buttons.forEach(b => b.classList.remove("active"));
            btn.classList.add("active");

            contentBox.innerHTML = this.renderSupplierModeContent(supplier, mode);

            contentBox.classList.remove("active");
            contentBox.getBoundingClientRect();
            contentBox.classList.add("active");
        });
    });

    const defaultBtn = container.querySelector('[data-mode="overview"]');
    if (defaultBtn) defaultBtn.classList.add("active");

    if (contentBox) contentBox.classList.add("active");
};