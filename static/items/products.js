/* ============================================================
   UNIVERSAL ITEMS ENGINE — SMART-LINE
============================================================ */

window.ITEMS = window.ITEMS || [];
window.FILTER_TYPE = "any";
window.FILTER_BEHAVIOR = "any";
let CURRENT_ITEM_ID = null;

/* ============================================================
   CONFIG
============================================================ */

const ITEM_FULLVIEW_URL = id => `/items/details_modal/${id}`;

/* ============================================================
   LOAD ITEMS
============================================================ */

async function loadItems() {
    try {
        const res = await fetch("/items/api/search");
        const data = await res.json();

        // نخزن كل العناصر لكن نستخدم فقط غير المؤرشفة/المحذوفة في العرض
        ITEMS = (data.items || []).filter(
            it => it.status !== "archived" && it.status !== "deleted"
        );

        // التعديل: في الوضع الافتراضي (عند تحميل الصفحة) لا نعرض العناصر
        renderItems([]); 
        fetchKPIs();
    } catch (err) {
        console.error("LOAD ITEMS ERROR:", err);
    }
}

/* ============================================================
   TRANSLATIONS
============================================================ */

function translateType(t) {
    return {
        product: "منتج",
        service: "خدمة",
        raw: "مادة خام",
        asset: "أصل",
        subscription: "اشتراك",
        package: "حزمة"
    }[t] || t;
}

function translateStatus(s) {
    return {
        active: "نشط",
        draft: "مسودة",
        archived: "مؤرشف",
        deleted: "محذوف"
    }[s] || s;
}

/* ============================================================
   SEARCH
============================================================ */

function smartSearchItems() {
    const q = document.getElementById("item-search").value.trim();
    const kpiBox = document.querySelector(".items-kpi-grid");

    // التعديل: إذا كان البحث فارغاً، نخفي النتائج ونظهر العدادات
    if (q.length === 0) {
        if (kpiBox) kpiBox.style.display = "grid";
        renderItems([]); // إخفاء النتائج
        return;
    }

    if (q === "عرض الكل") {
        if (kpiBox) kpiBox.style.display = "none";
        renderItems(ITEMS);
        return;
    }

    // إخفاء العدادات عند بدء البحث
    if (kpiBox) kpiBox.style.display = "none";

    const params = new URLSearchParams({
        q,
        type: FILTER_TYPE,
        behavior: FILTER_BEHAVIOR
    });

    fetch(`/items/api/search?${params}`)
        .then(res => res.json())
        .then(data => {
            const list = (data.items || []).filter(
                it => it.status !== "archived" && it.status !== "deleted"
            );
            renderItems(list);
        });
}

/* ============================================================
   FILTERS
============================================================ */

function setItemTypeFilter(btn) {
    FILTER_TYPE = btn.dataset.type;
    document.querySelectorAll("#item-type-chips .chip").forEach(c => c.classList.remove("active"));
    btn.classList.add("active");
    smartSearchItems();
}

function setItemBehaviorFilter(btn) {
    FILTER_BEHAVIOR = btn.dataset.behavior;
    document.querySelectorAll("#item-behavior-chips .chip").forEach(c => c.classList.remove("active"));
    btn.classList.add("active");
    smartSearchItems();
}

/* ============================================================
   KPI
============================================================ */

async function fetchKPIs() {
    try {
        const res = await fetch("/items/api/kpi/items");
        const data = await res.json();

        document.getElementById("kpi-total-items").innerText = data.total;
        document.getElementById("kpi-types").innerText = data.types;
        document.getElementById("kpi-units").innerText = data.units;
        document.getElementById("kpi-behaviors").innerText = data.behaviors;
    } catch (err) {
        console.error("KPI ERROR:", err);
    }
}

/* ============================================================
   UTILS
============================================================ */

function debounce(fn, delay) {
    let t;
    return (...args) => {
        clearTimeout(t);
        t = setTimeout(() => fn(...args), delay);
    };
}

/* ============================================================
   INIT
============================================================ */

document.addEventListener("DOMContentLoaded", () => {
    // ما منادي loadItems إلا في الصفحة الرئيسية
    if (document.getElementById("items-list")) {
        loadItems();
    }
});

/* ============================================================
   OPEN MODAL — ADD / EDIT
============================================================ */

function openItemModal() {
    const template = document.getElementById("item-modal-content");
    if (!template) return;

    const fragment = template.content.cloneNode(true);
    const wrapper = document.createElement("div");
    wrapper.appendChild(fragment);

    const isEdit = CURRENT_ITEM_ID !== null;

    UIEModal.open({
        title: isEdit ? "تعديل عنصر" : "عنصر جديد",
        body: wrapper,
        size: "xl",
        mode: "center",
        footer: [
            { label: "إلغاء", type: "light", action: "close" },
            { label: "💾 حفظ", type: "primary", action: "submit" }
        ],
        onSubmit: saveItem
    });

    setTimeout(() => {
        if (typeof initItemModalSmartFeatures === "function") {
            initItemModalSmartFeatures();
        }
    }, 30);
}

function openNewItem() {
    CURRENT_ITEM_ID = null;
    openItemModal();
}

/* ============================================================
   OPEN ITEM FOR EDIT
============================================================ */

async function openItemForEdit(id) {
    try {
        const res = await fetch(`/items/api/get/${id}`);
        const data = await res.json();
        const item = data.item;

        CURRENT_ITEM_ID = id;

        openItemModal();

        setTimeout(() => {
            const root = document.querySelector("#uie-modal-body");
            if (!root) return;

            root.querySelector("#item-name").value = item.name;
            root.querySelector("#item-code").value = item.code || "";
            root.querySelector("#item-type").value = item.type || "product";
            root.querySelector("#item-status").value = item.status || "active";
            root.querySelector("#item-behavior").value = item.behavior || "";

            loadUnitsIntoModal(item.units || []);
            loadAttributesIntoModal(item.attributes || []);

            initItemModalSmartFeatures();
        }, 50);
    } catch (err) {
        console.error("OPEN ITEM ERROR:", err);
    }
}

/* ============================================================
   SECTION SWITCHER
============================================================ */

function switchItemSection(btn, section) {
    const root = document.querySelector("#uie-modal-body");
    if (!root) return;

    root.querySelectorAll(".item-tab-btn").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");

    root.querySelectorAll(".item-section").forEach(sec => sec.classList.add("hidden"));

    const target = root.querySelector("#item-section-" + section);
    if (target) target.classList.remove("hidden");

    root.scrollTop = 0;
}

/* ============================================================
   UNITS
============================================================ */

function addUnitRow(unit = null) {
    const list = document.getElementById("units-list");
    if (!list) return;

    const row = document.createElement("div");
    row.className = "unit-row";

    row.innerHTML = `
        <input class="unit-name" placeholder="اسم الوحدة" value="${unit?.name || ""}">
        <input class="unit-factor" placeholder="معامل" type="number" value="${unit?.factor || ""}">
        <button class="btn-delete-unit">حذف</button>
    `;

    row.querySelector(".btn-delete-unit").onclick = () => row.remove();

    list.appendChild(row);
}

function loadUnitsIntoModal(units) {
    const list = document.getElementById("units-list");
    if (!list) return;

    list.innerHTML = "";
    units.forEach(u => addUnitRow(u));
}

/* ============================================================
   ATTRIBUTES
============================================================ */

function addAttributeRow(attr = null) {
    const list = document.getElementById("attributes-list");
    if (!list) return;

    const row = document.createElement("div");
    row.className = "attr-row";

    row.innerHTML = `
        <input class="attr-key" placeholder="الاسم" value="${attr?.key || ""}">
        <input class="attr-value" placeholder="القيمة" value="${attr?.value || ""}">
        <select class="attr-type">
            <option value="text" ${attr?.type === "text" ? "selected" : ""}>نص</option>
            <option value="number" ${attr?.type === "number" ? "selected" : ""}>رقم</option>
            <option value="select" ${attr?.type === "select" ? "selected" : ""}>اختيار</option>
        </select>
        <button class="btn-delete-attr">حذف</button>
    `;

    row.querySelector(".btn-delete-attr").onclick = () => row.remove();

    list.appendChild(row);
}

function loadAttributesIntoModal(attrs) {
    const list = document.getElementById("attributes-list");
    if (!list) return;

    list.innerHTML = "";
    attrs.forEach(a => addAttributeRow(a));
}

/* ============================================================
   SMART FEATURES INIT
============================================================ */

function initItemModalSmartFeatures() {
    const root = document.querySelector("#uie-modal-body");
    if (!root) return;

    const nameInput = root.querySelector("#item-name");
    const autocompleteBox = root.querySelector("#item-name-autocomplete");

    if (!nameInput) return;

    let warningsBox = root.querySelector("#item-name-warnings");
    if (!warningsBox) {
        warningsBox = document.createElement("div");
        warningsBox.id = "item-name-warnings";
        warningsBox.className = "item-name-warnings";
        nameInput.parentElement.appendChild(warningsBox);
    }

    const debouncedHandler = debounce(async () => {
        const rawName = nameInput.value;

        await updateNameWarnings(rawName, warningsBox);
        await updateNameAutocomplete(rawName, autocompleteBox, nameInput);
        autoFillTypeAndBehavior(rawName, root);
    }, 250);

    nameInput.oninput = debouncedHandler;
}

/* ============================================================
   WARNINGS
============================================================ */

async function updateNameWarnings(name, box) {
    box.innerHTML = "";
    if (!name || name.trim().length < 2) return;

    try {
        const params = new URLSearchParams({ name });
        const res = await fetch(`/items/api/check_duplicate?${params}`);
        const data = await res.json();

        const matches = data.matches || data || [];
        if (!matches.length) return;

        const title = document.createElement("div");
        title.className = "warning-title";
        title.textContent = "تحذير: يوجد عناصر مشابهة:";
        box.appendChild(title);

        matches.slice(0, 5).forEach(m => {
            const row = document.createElement("div");
            row.className = "warning-row";
            row.textContent = `• ${m.name} (تشابه ${(m.similarity * 100).toFixed(0)}%)`;
            box.appendChild(row);
        });
    } catch (err) {
        console.warn("NAME WARNINGS ERROR:", err);
    }
}

/* ============================================================
   AUTOCOMPLETE
============================================================ */

async function updateNameAutocomplete(q, box, inputEl) {
    box.innerHTML = "";
    if (!q || q.trim().length < 2) return;

    try {
        const params = new URLSearchParams({ q });
        const res = await fetch(`/items/api/autocomplete?${params}`);
        const data = await res.json();

        const items = data.items || [];
        if (!items.length) return;

        items.slice(0, 8).forEach(it => {
            const row = document.createElement("div");
            row.className = "autocomplete-row";
            row.textContent = it.name;
            row.onclick = () => {
                inputEl.value = it.name;
                box.innerHTML = "";
            };
            box.appendChild(row);
        });
    } catch (err) {
        console.warn("AUTOCOMPLETE ERROR:", err);
    }
}

/* ============================================================
   AUTO FILL TYPE & BEHAVIOR
============================================================ */

function autoFillTypeAndBehavior(name, root) {
    if (!name) return;
    const lower = name.toLowerCase();

    const typeSelect = root.querySelector("#item-type");
    const behaviorInput = root.querySelector("#item-behavior");

    if (!typeSelect || !behaviorInput) return;

    if (lower.includes("خدمه") || lower.includes("service")) {
        typeSelect.value = "service";
    } else if (lower.includes("اشتراك") || lower.includes("subscription")) {
        typeSelect.value = "subscription";
    } else if (lower.includes("ماده خام") || lower.includes("raw")) {
        typeSelect.value = "raw";
    } else if (lower.includes("اصل") || lower.includes("asset")) {
        typeSelect.value = "asset";
    } else if (lower.includes("حزمه") || lower.includes("package")) {
        typeSelect.value = "package";
    } else {
        typeSelect.value = typeSelect.value || "product";
    }

    const behaviors = [];
    if (lower.includes("منتهي") || lower.includes("صلاحية") || lower.includes("expiry")) {
        behaviors.push("Expirable");
    }
    if (lower.includes("دفعات") || lower.includes("batch")) {
        behaviors.push("Batch");
    }
    if (lower.includes("تسلسلي") || lower.includes("serial")) {
        behaviors.push("Serial");
    }

    if (behaviors.length && !behaviorInput.value) {
        behaviorInput.value = behaviors.join(" / ");
    }
}

/* ============================================================
   SMART-LINE RENDERING + ACCORDION
============================================================ */

let OPEN_ITEM_ROW = null;

function renderItems(items) {
    const list = document.getElementById("items-list");
    if (!list) return;

    // تأكيد إضافي: لا نعرض المؤرشف أو المحذوف
    items = (items || []).filter(
        it => it.status !== "archived" && it.status !== "deleted"
    );

    list.innerHTML = "";

    if (!items.length) {
        // التعديل: لا نعرض رسالة "لا توجد نتائج" إلا إذا كان هناك نص في البحث
        const q = document.getElementById("item-search")?.value.trim();
        if (q && q.length > 0) {
            list.innerHTML = `<div class="empty-state">لا توجد أصناف مطابقة للبحث</div>`;
        }
        return;
    }

    items.forEach(item => {
        const row = document.createElement("div");
        row.className = "item-row smart-line";
        row.dataset.id = item.id;

        row.innerHTML = `
            <div class="item-line-main">
                <div class="item-main">
                    <div class="item-name">${item.name}</div>
                    <div class="item-code">${item.code || "-"}</div>
                </div>

                <div class="item-meta">
                    <div class="item-type">${translateType(item.type)}</div>
                    <div class="item-status ${item.status}">${translateStatus(item.status)}</div>
                </div>
            </div>

            <div class="item-details-box" style="display:none;">
                <div class="detail-row">
                    <strong>السلوك:</strong>
                    <span>${item.behavior || "—"}</span>
                </div>

                <div class="detail-row">
                    <strong>الوحدات:</strong>
                    <span>${(item.units || []).map(u => u.name).join("، ") || "—"}</span>
                </div>

                <div class="detail-row">
                    <strong>الخصائص:</strong>
                    <span>${(item.attributes || []).map(a => a.key).join("، ") || "—"}</span>
                </div>

                <div class="details-actions">
                    <button class="uie-btn light btn-view-full">🔍 عرض كامل</button>
                    <button class="uie-btn primary btn-edit">✏️ تعديل</button>
                    <button class="uie-btn danger btn-delete">🗑️ أرشفة</button>
                </div>
            </div>
        `;

        const mainLine = row.querySelector(".item-line-main");
        const detailsBox = row.querySelector(".item-details-box");
        const btnViewFull = row.querySelector(".btn-view-full");
        const btnEdit = row.querySelector(".btn-edit");
        const btnDelete = row.querySelector(".btn-delete");

        mainLine.addEventListener("click", () => {
            const isOpen = detailsBox.style.display === "block";

            if (OPEN_ITEM_ROW && OPEN_ITEM_ROW !== row) {
                const prevDetails = OPEN_ITEM_ROW.querySelector(".item-details-box");
                if (prevDetails) prevDetails.style.display = "none";
                OPEN_ITEM_ROW.classList.remove("open");
            }

            if (isOpen) {
                detailsBox.style.display = "none";
                row.classList.remove("open");
                OPEN_ITEM_ROW = null;
            } else {
                detailsBox.style.display = "block";
                row.classList.add("open");
                OPEN_ITEM_ROW = row;
            }
        });

        btnViewFull.addEventListener("click", e => {
            e.stopPropagation();
            openItemFullView(item.id);
        });

        btnEdit.addEventListener("click", e => {
            e.stopPropagation();
            openItemForEdit(item.id);
        });

        btnDelete.addEventListener("click", async e => {
            e.stopPropagation();
            if (!confirm("هل أنت متأكد من أرشفة هذا العنصر؟")) return;

            try {
                await fetch(`/items/archive/${item.id}`, { method: "POST" });
                // نعيد تحميل العناصر (لن يظهر المؤرشف)
                loadItems();
            } catch (err) {
                console.error("ARCHIVE ITEM ERROR:", err);
            }
        });

        list.appendChild(row);
    });
}

/* ============================================================
   FULL VIEW
============================================================ */

async function openItemFullView(id) {
    try {
        const res = await fetch(ITEM_FULLVIEW_URL(id));
        const html = await res.text();

        UIEModal.open({
            title: "عرض كامل للعنصر",
            body: html,
            size: "xl",
            mode: "center",
            footer: [{ label: "إغلاق", type: "light", action: "close" }]
        });
    } catch (err) {
        console.error("FULL VIEW ERROR:", err);
    }
}

/* ============================================================
   SAVE ITEM
============================================================ */

async function saveItem() {
    const root = document.querySelector("#uie-modal-body");
    if (!root) return;

    const payload = {
        name: root.querySelector("#item-name").value,
        code: root.querySelector("#item-code").value,
        type: root.querySelector("#item-type").value,
        status: root.querySelector("#item-status").value,
        behavior: root.querySelector("#item-behavior").value
    };

    const units = [...document.querySelectorAll(".unit-row")].map(r => ({
        name: r.querySelector(".unit-name").value,
        factor: r.querySelector(".unit-factor").value
    }));

    const attrs = [...document.querySelectorAll(".attr-row")].map(r => ({
        key: r.querySelector(".attr-key").value,
        type: r.querySelector(".attr-type").value,
        value: r.querySelector(".attr-value").value
    }));

    if (CURRENT_ITEM_ID === null) {
        // إضافة جديدة
        const res = await fetch("/items/api/create", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        });

        const data = await res.json();
        const itemId = data.item;

        for (const u of units) {
            await fetch(`/items/api/unit/add/${itemId}`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(u)
            });
        }

        for (const a of attrs) {
            await fetch(`/items/api/attribute/add/${itemId}`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(a)
            });
        }
    } else {
        // تعديل عنصر موجود
        const formData = new FormData();
        formData.append("name", payload.name);
        formData.append("code", payload.code);
        formData.append("type", payload.type);
        formData.append("status", payload.status);
        formData.append("behavior", payload.behavior);

        await fetch(`/items/edit/${CURRENT_ITEM_ID}`, {
            method: "POST",
            body: formData
        });
        // لو حاب نضيف تحديث للوحدات/الخصائص في التعديل، نقدر نوسّع هنا لاحقًا
    }

    UIEModal.close();
    loadItems();
}

/* ============================================================
   ARCHIVE PAGE HELPERS (اختياري لو حاب JS هناك)
============================================================ */

async function restoreFromArchive(id) {
    if (!confirm("استعادة هذا العنصر إلى المحرك؟")) return;
    await fetch(`/items/archive/restore/${id}`, { method: "POST" });
    location.reload();
}

async function moveToRecycle(id) {
    if (!confirm("نقل هذا العنصر إلى سلة المحذوفات؟")) return;
    await fetch(`/items/archive/move_to_recycle/${id}`, { method: "POST" });
    location.reload();
}

async function archiveSendAllToRecycle() {
    if (!confirm("إرسال جميع العناصر المؤرشفة إلى سلة المحذوفات؟")) return;
    await fetch(`/items/archive/move_all_to_recycle`, { method: "POST" });
    location.reload();
}

/* ============================================================
   RECYCLE PAGE HELPERS
============================================================ */

async function restoreFromRecycle(id) {
    if (!confirm("استعادة هذا العنصر من سلة المحذوفات؟")) return;
    await fetch(`/items/recycle/restore/${id}`, { method: "POST" });
    location.reload();
}

async function purgeItem(id) {
    if (!confirm("حذف نهائي لهذا العنصر؟ لا يمكن التراجع.")) return;
    await fetch(`/items/recycle/purge/${id}`, { method: "POST" });
    location.reload();
}

async function recycleDeleteAllForever() {
    if (!confirm("حذف جميع العناصر نهائيًا؟ لا يمكن التراجع.")) return;
    await fetch(`/items/recycle/purge_all`, { method: "POST" });
    location.reload();
}
