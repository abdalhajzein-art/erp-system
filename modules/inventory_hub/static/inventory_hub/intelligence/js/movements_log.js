// ===============================
// تحميل قائمة المستودعات داخل الـ MODAL
// ===============================
async function loadMovementWarehousesFilter() {
    const select = document.querySelector("#uie-modal #mv-filter-warehouse");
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
        console.error("Failed to load warehouses for movements filter", e);
    }
}

// ===============================
// تعريب نوع الحركة
// ===============================
function mapMovementTypeToArabic(type) {
    switch (type) {
        case "IN":  return "إدخال";
        case "OUT": return "إخراج";
        case "RSV": return "حجز";
        case "URS": return "إلغاء حجز";
        case "COM": return "تجميع";
    }
    if (type && type.startsWith("TR_")) return "تحويل مستودعات";
    if (type && type.startsWith("REV")) return "عكس حركة";
    return type || "-";
}

// ===============================
// تعريب المرجع + أيقونات + رقم المرجع
// ===============================
function mapReferenceToArabic(refType, refId) {
    if (!refType) return "-";

    const idPart = refId ? ` #${refId}` : "";

    const icon = {
        "manual": "✏️",
        "receiving": "📥",
        "shipment": "📤",
        "expiry_damage": "⚠️",
        "reservation": "🔒",
        "unreservation": "🔓",
        "adjustment": "🛠️",
        "correction": "♻️",
        "cycle_count": "📊",
        "TRANSFER": "🔄",
        "SO": "🛒",
        "PO": "🧾"
    }[refType] || "📌";

    const label = {
        "manual": "إدخال يدوي",
        "receiving": "استلام",
        "shipment": "صرف",
        "expiry_damage": "تلف / انتهاء",
        "reservation": "حجز",
        "unreservation": "إلغاء حجز",
        "adjustment": "تعديل",
        "correction": "تصحيح",
        "cycle_count": "جرد جزئي",
        "TRANSFER": "تحويل",
        "SO": "أمر بيع",
        "PO": "أمر شراء"
    }[refType] || refType;

    return `<div class="mv-ref"><i>${icon}</i>${label}${idPart}</div>`;
}

// ===============================
// ألوان الصفوف حسب نوع الحركة
// ===============================
function mapMovementTypeToClass(type) {
    if (!type) return "";
    if (type.startsWith("REV")) return "mv-row-REV";
    if (type.startsWith("TR_")) return "mv-row-TR";

    return {
        "IN": "mv-row-IN",
        "OUT": "mv-row-OUT",
        "RSV": "mv-row-RSV",
        "URS": "mv-row-URS",
        "COM": "mv-row-COM"
    }[type] || "";
}

// ===============================
// زر عكس الحركة — النسخة المحمية
// ===============================
async function reverseMovement(id, btn) {
    if (!id) return;

    if (!(window.UIE && window.UIE.confirm ? await window.UIE.confirm({ message: "هل تريد عكس هذه الحركة؟", danger: true }) : window.confirm("هل تريد عكس هذه الحركة؟"))) return;

    btn.disabled = true;
    const originalText = btn.textContent;
    btn.textContent = "جارٍ العكس...";

    try {
        const res = await fetch("/api/inventory/movements/reverse", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ id })
        });

        const data = await res.json();

        if (!data.ok) {
            (window.UIE && window.UIE.notify ? window.UIE.notify.info(data.error || "فشل عكس الحركة") : console.info(data.error || "فشل عكس الحركة"));
            btn.disabled = false;
            btn.textContent = originalText;
            return;
        }

        (window.UIE && window.UIE.notify ? window.UIE.notify.info("تم عكس الحركة بنجاح") : console.info("تم عكس الحركة بنجاح"));
        loadMovementsLog();

    } catch (err) {
        (window.UIE && window.UIE.notify ? window.UIE.notify.info("حدث خطأ غير متوقع") : console.info("حدث خطأ غير متوقع"));
        btn.disabled = false;
        btn.textContent = originalText;
    }
}

// ===============================
// تحميل سجل العمليات داخل الـ MODAL
// ===============================
async function loadMovementsLog() {
    const tbody = document.querySelector("#uie-modal #movements-table-body");
    if (!tbody) return;

    tbody.innerHTML = `
        <tr><td colspan="9" style="text-align:center; padding:12px;">جاري التحميل...</td></tr>
    `;

    const res = await fetch("/api/inventory/movements?limit=50");
    const data = await res.json();

    tbody.innerHTML = "";

    (data.items || []).forEach(mv => {
        const tr = document.createElement("tr");
        tr.className = "mv-row " + mapMovementTypeToClass(mv.movement_type);

        tr.innerHTML = `
            <td>${mv.id}</td>
            <td><span class="mv-date">${mv.created_at}</span></td>
            <td><span class="mv-badge ${mv.movement_type}">${mapMovementTypeToArabic(mv.movement_type)}</span></td>
            <td>${mv.quantity}</td>
            <td>${mv.warehouse_name}</td>
            <td>${mv.item_name}</td>
            <td>${mv.note || "-"}</td>
            <td>${mapReferenceToArabic(mv.reference, mv.reference_id)}</td>
            <td>
                ${
                    mv.can_reverse
                        ? `<button class="btn-mini mv-reverse-btn" data-id="${mv.id}">عكس</button>`
                        : `<span class="mv-locked" title="هذه الحركة غير قابلة للعكس"><span class="uie-icon uie-icon-sm" data-icon="lock"></span></span>`
                }
            </td>
        `;

        tbody.appendChild(tr);
    });

    document.querySelectorAll(".mv-reverse-btn").forEach(btn => {
        btn.addEventListener("click", () => {
            const id = btn.dataset.id;
            reverseMovement(id, btn);
        });
    });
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

const loadMovementsDebounced = debounce(loadMovementsLog, 300);

// ===============================
// تهيئة الـ MODAL عند فتحه
// ===============================
function initMovementsModal() {

    loadMovementWarehousesFilter();

    const filterIds = [
        "mv-filter-operation",
        "mv-filter-warehouse",
        "mv-filter-item",
        "mv-filter-date-from",
        "mv-filter-date-to"
    ];

    filterIds.forEach(id => {
        const el = document.querySelector(`#uie-modal #${id}`);
        if (!el) return;

        el.addEventListener("input", loadMovementsDebounced);
        el.addEventListener("change", loadMovementsDebounced);
    });

    loadMovementsLog();
}

// ===============================
// فتح نافذة سجل العمليات
// ===============================
function openMovementsModal() {
    const content = document.getElementById("inventory-movements-modal-content");
    if (!content) return;

    UIEModal.open({
        title: "سجل العمليات",
        size: "xl",
        cls: "inventory-movements-modal",
        body: content.innerHTML,
        footer: [
            { label: "إغلاق", type: "light", action: "close" }
        ],
        onOpen: () => {
            initMovementsModal();
        }
    });
}