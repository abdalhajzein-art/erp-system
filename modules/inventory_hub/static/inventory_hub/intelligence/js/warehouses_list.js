// ===============================
// تحميل قائمة المستودعات داخل الـ MODAL
// ===============================
async function loadWarehouses(filter = "active") {
    const container = document.querySelector("#uie-modal #hub-warehouse-list");
    if (!container) return;

    try {
        const items = await WarehouseService.getAll();
        container.innerHTML = "";

        let list = items || [];

        // فلترة حسب الزر
        if (filter === "active") {
            list = list.filter(w => !w.is_archived);
        } else if (filter === "archived") {
            list = list.filter(w => w.is_archived);
        }

        if (!list.length) {
            container.innerHTML = `
                <div class="warehouse-row">
                    <div class="warehouse-box">
                        <div class="warehouse-header">
                            <div class="warehouse-name">لا يوجد مستودعات</div>
                            <div class="warehouse-icon"><span class="uie-icon uie-icon-sm" data-icon="factory"></span></div>
                        </div>
                    </div>
                </div>
            `;
            return;
        }

        list.forEach(w => {
            const row = document.createElement("div");
            row.className = "warehouse-row";

            row.innerHTML = `
                <div class="warehouse-box">

                    <div class="warehouse-header">
                        <div class="warehouse-name">${w.name}</div>
                        <div class="warehouse-icon"><span class="uie-icon uie-icon-sm" data-icon="factory"></span></div>
                    </div>

                    <div class="warehouse-actions">

                        <button class="uie-btn small" onclick="WarehouseModal.openProfile(${w.id})">
                            عرض
                        </button>

                        ${!w.is_archived ? `
                            <button class="uie-btn small primary" onclick="WarehouseModal.openEdit(${w.id})">
                                تعديل
                            </button>

                            <button class="uie-btn small danger" onclick="WarehouseModal.archive(${w.id})">
                                أرشفة
                            </button>
                        ` : `
                            <button class="uie-btn small success" onclick="WarehouseModal.restore(${w.id})">
                                استعادة
                            </button>
                        `}
                    </div>

                </div>
            `;

            container.appendChild(row);
        });

    } catch (e) {
        console.error("Failed to load warehouses list", e);
    }
}

// ===============================
// تهيئة نافذة المستودعات عند فتحها
// ===============================
function initWarehousesModal() {

    // ربط أزرار الفلاتر داخل النافذة
    const actions = [
        { id: "btn-warehouses-active", filter: "active" },
        { id: "btn-warehouses-archived", filter: "archived" },
        { id: "btn-warehouses-all", filter: "all" }
    ];

    actions.forEach(a => {
        const el = document.querySelector(`#uie-modal #${a.id}`);
        if (el) {
            el.onclick = () => loadWarehouses(a.filter);
        }
    });

    // تحميل النشطين أول مرة
    loadWarehouses("active");
}

// ===============================
// فتح نافذة إدارة المستودعات
// ===============================
function openWarehousesModal() {
    const content = document.getElementById("warehouses-modal-content");
    if (!content) return;

    UIEModal.open({
        title: "إدارة المستودعات",
        size: "xl",
        cls: "warehouses-modal",
        body: content.innerHTML,
        footer: [
            { label: "إغلاق", type: "light", action: "close" }
        ],
        onOpen: () => {
            initWarehousesModal();
        }
    });
}