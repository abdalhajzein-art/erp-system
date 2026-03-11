// =============================
//  ITEM SMART CARD (FINAL VERSION)
// =============================

POListing.renderItemCard = async function(id) {
    const box = document.getElementById(`po_expand_item_${id}`);
    if (!box) return;

    box.innerHTML = `
        <div class="po-details-inner po-smart-card">
            <div class="po-details-loading">جاري تحميل بيانات الصنف...</div>
        </div>
    `;

    try {
        const res = await fetch(`/items/api/full/${id}`);
        const data = await res.json();

        if (!data || !data.item || !data.item.overview) {
            box.innerHTML = `
                <div class="po-details-inner po-smart-card">
                    <div class="uie-error-box">⚠️ تعذر تحميل بيانات الصنف</div>
                </div>
            `;
            return;
        }

        const it = data.item.overview;
        const defaultMode = "overview";

        box.innerHTML = `
            <div class="po-details-inner po-smart-card">

                <div class="po-card-header">
                    <div class="po-card-title">📦 ${it.name}</div>
                    <div class="po-card-subtitle">الكود: ${it.code || "-"}</div>
                </div>

                <div class="po-card-overview">
                    <div class="po-card-overview-item">
                        <div class="po-details-title">النوع</div>
                        <div>${it.type || "-"}</div>
                    </div>
                    <div class="po-card-overview-item">
                        <div class="po-details-title">السلوك</div>
                        <div>${it.behavior || "-"}</div>
                    </div>
                    <div class="po-card-overview-item">
                        <div class="po-details-title">الوحدة الأساسية</div>
                        <div>${it.base_unit || "-"}</div>
                    </div>
                </div>

                <div class="po-mode-buttons" data-context="item" data-id="${id}">
                    <button type="button" data-mode="overview">📌 نظرة عامة</button>
                    <button type="button" data-mode="units">📏 الوحدات</button>
                    <button type="button" data-mode="attributes">🏷️ الخصائص</button>
                </div>

                <div class="po-mode-content" id="po_mode_item_${id}">
                    ${this.renderItemModeContent(it, defaultMode)}
                </div>

                <div class="po-expand-actions">
                    <button type="button" class="po-action-btn" data-action="edit" data-type="item" data-id="${id}">
                        ✏️ تعديل
                    </button>

                    <button type="button" class="po-action-btn" data-action="delete" data-type="item" data-id="${id}">
                        🗑️ حذف
                    </button>

                    <button type="button" class="po-action-btn" data-action="view" data-type="item" data-id="${id}">
                        🔍 عرض كامل
                    </button>
                </div>
            </div>
        `;

        this.attachItemModeEvents(id, it);
        this.attachActionButtons();

    } catch (err) {
        box.innerHTML = `
            <div class="po-details-inner po-smart-card">
                <div class="uie-error-box">⚠️ لم يتم الاتصال بالخادم</div>
            </div>
        `;
    }
};

POListing.renderItemModeContent = function(it, mode) {
    if (mode === "overview") {
        return `
            <div class="po-mode-section">
                <div class="po-details-title">معلومات عامة</div>
                <div class="po-summary-line">الاسم: ${it.name}</div>
                <div class="po-summary-line">الكود: ${it.code || "-"}</div>
                <div class="po-summary-line">SKU: ${it.sku || "-"}</div>
            </div>
        `;
    }

    if (mode === "units") {
        if (!it.units || !it.units.length) {
            return `<div class="po-summary-line">لا يوجد وحدات.</div>`;
        }

        const rows = it.units.map(u => `
            <div class="po-sub-row">
                <div class="po-sub-line1">${u.name}</div>
                <div class="po-sub-line2">عامل التحويل: ${u.factor}</div>
            </div>
        `).join("");

        return `
            <div class="po-mode-section">
                <div class="po-details-title">الوحدات</div>
                <div class="po-sub-list">${rows}</div>
            </div>
        `;
    }

    if (mode === "attributes") {
        if (!it.attributes || !it.attributes.length) {
            return `<div class="po-summary-line">لا يوجد خصائص.</div>`;
        }

        const rows = it.attributes.map(a => `
            <div class="po-sub-row">
                <div class="po-sub-line1">${a.key}</div>
                <div class="po-sub-line2">${a.value}</div>
            </div>
        `).join("");

        return `
            <div class="po-mode-section">
                <div class="po-details-title">الخصائص</div>
                <div class="po-sub-list">${rows}</div>
            </div>
        `;
    }

    return "";
};

POListing.attachItemModeEvents = function(id, it) {
    const container = this.listEl.querySelector(`.po-mode-buttons[data-context="item"][data-id="${id}"]`);
    if (!container) return;

    const buttons = container.querySelectorAll("button[data-mode]");
    buttons.forEach(btn => {
        btn.addEventListener("click", (e) => {
            e.stopPropagation();

            const mode = btn.getAttribute("data-mode");
            const contentBox = document.getElementById(`po_mode_item_${id}`);
            if (!contentBox) return;

            buttons.forEach(b => b.classList.remove("active"));
            btn.classList.add("active");

            contentBox.innerHTML = this.renderItemModeContent(it, mode);

            contentBox.classList.remove("active");
            void contentBox.offsetWidth;
            contentBox.classList.add("active");
        });
    });

    const defaultBtn = container.querySelector('button[data-mode="overview"]');
    if (defaultBtn) defaultBtn.classList.add("active");

    const contentBox = document.getElementById(`po_mode_item_${id}`);
    if (contentBox) contentBox.classList.add("active");
};