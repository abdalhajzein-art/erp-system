// ===============================
// تحميل قائمة المستودعات داخل الـ MODAL
// ===============================
async function loadSnapshotWarehousesFilter() {
    const select = document.querySelector("#uie-modal #snapshot-filter-warehouse");
    if (!select) return;

    try {
        const res = await fetch("/api/inventory/warehouses");
        const data = await res.json();

        select.innerHTML = `<option value="">كل المستودعات</option>`;
        (data.items || []).forEach(w => {
            const opt = document.createElement("option");
            opt.value = w.id;
            opt.textContent = w.name;
            select.appendChild(opt);
        });
    } catch (e) {
        console.error("Failed to load warehouses for snapshot filter", e);
    }
}

// ===============================
// تحميل Snapshot المخزون
// ===============================
async function loadSnapshotData() {
    const tbody = document.querySelector("#uie-modal #snapshot-table-body");
    if (!tbody) return;

    tbody.innerHTML = `
        <tr><td colspan="5" style="text-align:center; padding:12px;">جاري التحميل...</td></tr>
    `;

    const warehouse = document.querySelector("#uie-modal #snapshot-filter-warehouse")?.value || "";
    const item = document.querySelector("#uie-modal #snapshot-filter-item")?.value || "";

    const params = new URLSearchParams({ warehouse, item });

    const res = await fetch(`/inventory-hub/api/inventory/snapshot?${params.toString()}`);
    const data = await res.json();

    tbody.innerHTML = "";

    (data.items || []).forEach(row => {
        const tr = document.createElement("tr");

        tr.innerHTML = `
            <td>${row.item_name}</td>
            <td>${row.warehouse_name}</td>
            <td>${row.on_hand}</td>
            <td>${row.reserved}</td>
            <td>${row.available_to_reserve}</td>
        `;

        tbody.appendChild(tr);
    });

    if (!data.items || data.items.length === 0) {
        tbody.innerHTML = `
            <tr><td colspan="5" style="text-align:center; padding:12px;">لا توجد بيانات.</td></tr>
        `;
    }
}

// ===============================
// Debounce
// ===============================
function debounce(func, delay = 300) {
    let timer;
    return (...args) => {
        clearTimeout(timer);
        timer = setTimeout(() => func(...args), delay);
    };
}

const loadSnapshotDebounced = debounce(loadSnapshotData, 300);

// ===============================
// تهيئة الـ MODAL عند فتحه
// ===============================
function initSnapshotModal() {

    loadSnapshotWarehousesFilter();

    const filterIds = [
        "snapshot-filter-warehouse",
        "snapshot-filter-item"
    ];

    filterIds.forEach(id => {
        const el = document.querySelector(`#uie-modal #${id}`);
        if (!el) return;

        el.addEventListener("input", loadSnapshotDebounced);
        el.addEventListener("change", loadSnapshotDebounced);
    });

    loadSnapshotData();
}

// ===============================
// فتح نافذة Snapshot
// ===============================
function openSnapshotModal() {
    const content = document.getElementById("inventory-snapshot-modal-content");
    if (!content) return;

    UIEModal.open({
        title: "Snapshot المخزون",
        size: "xl",
        cls: "inventory-snapshot-modal",
        body: content.innerHTML,
        footer: [
            { label: "إغلاق", type: "light", action: "close" }
        ],
        onOpen: () => {
            initSnapshotModal();
        }
    });
}