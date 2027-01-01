// =============================
//  ITEM SMART CARD — FINAL CLEAN MODERN VERSION (NEW FULL API)
// =============================

SOListing.renderItemCard = async function (id) {
    const box = document.getElementById(`so_expand_item_${id}`);
    if (!box) return;

    box.innerHTML = `
        <div class="so-details-inner so-smart-card">
            <div class="so-details-loading">جاري تحميل بيانات الصنف...</div>
        </div>
    `;

    try {
        const res = await fetch(`/items/api/full/${id}`);
        const raw = await res.json();

        if (!raw.ok) {
            box.innerHTML = `
                <div class="so-details-inner so-smart-card">
                    <div class="uie-error-box"><span class="uie-icon uie-icon-sm" data-icon="alert-triangle"></span> تعذر تحميل بيانات الصنف</div>
                </div>
            `;
            return;
        }

        // 🔥 FullView API structure
        const it = raw.item || raw;
        const ov = it.overview || {};

        const defaultMode = "overview";

        box.innerHTML = `
            <div class="so-details-inner so-smart-card">

                <div class="so-card-header">
                    <div class="so-card-title"><span class="uie-icon uie-icon-sm" data-icon="box"></span> ${ov.name || "-"}</div>
                    <div class="so-card-subtitle">الكود: ${ov.code || "-"}</div>
                </div>

                <div class="so-card-overview">
                    <div class="so-card-overview-item">
                        <div class="so-details-title">النوع</div>
                        <div>${ov.type || "-"}</div>
                    </div>
                    <div class="so-card-overview-item">
                        <div class="so-details-title">السلوك</div>
                        <div>${ov.behavior || "-"}</div>
                    </div>
                    <div class="so-card-overview-item">
                        <div class="so-details-title">الحالة</div>
                        <div>${ov.status || "-"}</div>
                    </div>
                </div>

                <div class="so-mode-buttons" data-context="item" data-id="${id}">
                    <button type="button" data-mode="overview"><span class="uie-icon uie-icon-sm" data-icon="pin"></span> نظرة عامة</button>
                    <button type="button" data-mode="units">📏 الوحدات</button>
                    <button type="button" data-mode="attributes"><span class="uie-icon uie-icon-sm" data-icon="tag"></span> الخصائص</button>
                </div>

                <div class="so-mode-content" id="so_mode_item_${id}">
                    ${this.renderItemModeContent(it, defaultMode)}
                </div>

                <div class="so-expand-actions">
                    <button type="button" class="so-action-btn" data-action="view" data-type="item" data-id="${id}">
                        🔍 عرض كامل
                    </button>
                </div>
            </div>
        `;

        this.attachItemModeEvents(id, it);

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
SOListing.renderItemModeContent = function (it, mode) {

    const ov = it.overview || {};

    const modes = {
        overview: () => `
            <div class="so-mode-section">
                <div class="so-details-title">معلومات عامة</div>
                <div class="so-summary-line">الاسم: ${ov.name || "-"}</div>
                <div class="so-summary-line">الكود: ${ov.code || "-"}</div>
                <div class="so-summary-line">السعر الأساسي: ${ov.base_price || "-"}</div>
                <div class="so-summary-line">سعر الكلفة: ${ov.cost_price || "-"}</div>
            </div>
        `,

        units: () => {
            if (!it.units?.length) return `<div class="so-summary-line">لا يوجد وحدات.</div>`;

            const rows = it.units.map(u => `
                <div class="so-sub-row">
                    <div class="so-sub-line1">${u.name}</div>
                    <div class="so-sub-line2">عامل التحويل: ${u.factor}</div>
                </div>
            `).join("");

            return `
                <div class="so-mode-section">
                    <div class="so-details-title">الوحدات</div>
                    <div class="so-sub-list">${rows}</div>
                </div>
            `;
        },

        attributes: () => {
            if (!it.attributes?.length) return `<div class="so-summary-line">لا يوجد خصائص.</div>`;

            const rows = it.attributes.map(a => `
                <div class="so-sub-row">
                    <div class="so-sub-line1">${a.key}</div>
                    <div class="so-sub-line2">${a.value}</div>
                </div>
            `).join("");

            return `
                <div class="so-mode-section">
                    <div class="so-details-title">الخصائص</div>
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
SOListing.attachItemModeEvents = function (id, it) {

    const container = this.listEl.querySelector(
        `.so-mode-buttons[data-context="item"][data-id="${id}"]`
    );

    if (!container) return;

    const buttons = container.querySelectorAll("button[data-mode]");
    const contentBox = document.getElementById(`so_mode_item_${id}`);

    buttons.forEach(btn => {
        btn.addEventListener("click", (e) => {
            e.stopPropagation();

            const mode = btn.dataset.mode;

            buttons.forEach(b => b.classList.remove("active"));
            btn.classList.add("active");

            contentBox.innerHTML = this.renderItemModeContent(it, mode);

            contentBox.classList.remove("active");
            contentBox.getBoundingClientRect();
            contentBox.classList.add("active");
        });
    });

    const defaultBtn = container.querySelector('[data-mode="overview"]');
    if (defaultBtn) defaultBtn.classList.add("active");

    if (contentBox) contentBox.classList.add("active");
};