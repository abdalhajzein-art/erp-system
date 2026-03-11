/* ============================================================
   SMART FEATURES — NORMALIZATION + WARNINGS + AUTOCOMPLETE
============================================================ */

/* ============================================================
   NORMALIZE ARABIC (FRONTEND MIRROR OF BACKEND)
============================================================ */
function normalizeArabic(text) {
    if (!text) return "";

    text = text.trim();

    // إزالة التشكيل
    text = text.replace(/[\u0617-\u061A\u064B-\u0652]/g, "");

    // توحيد الهمزات
    text = text.replace(/أ|إ|آ/g, "ا");

    // توحيد التاء المربوطة
    text = text.replace(/ة/g, "ه");

    // توحيد الياء/الألف المقصورة
    text = text.replace(/ى/g, "ي");

    // إزالة المسافات المكررة
    text = text.replace(/\s+/g, " ");

    return text.toLowerCase();
}

/* ============================================================
   INIT SMART FEATURES INSIDE MODAL
============================================================ */
function initItemModalSmartFeatures() {
    const root = document.querySelector("#uie-modal-body");
    if (!root) return;

    const nameInput = root.querySelector("#item-name");
    const autocompleteBox = root.querySelector("#item-name-autocomplete");

    if (!nameInput) return;

    // إنشاء صندوق تحذيرات إن لم يكن موجودًا
    let warningsBox = root.querySelector("#item-name-warnings");
    if (!warningsBox) {
        warningsBox = document.createElement("div");
        warningsBox.id = "item-name-warnings";
        warningsBox.className = "item-name-warnings";
        nameInput.parentElement.appendChild(warningsBox);
    }

    const handler = debounce(async () => {
        const rawName = nameInput.value;

        await updateNameWarnings(rawName, warningsBox);
        await updateNameAutocomplete(rawName, autocompleteBox, nameInput);
        autoFillTypeAndBehavior(rawName, root);
    }, 250);

    nameInput.oninput = handler;
}

/* ============================================================
   WARNINGS — DUPLICATE / SIMILAR ITEMS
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
   AUTOCOMPLETE — NAME SUGGESTIONS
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
   AUTO FILL TYPE & BEHAVIOR (SIMPLE HEURISTICS)
============================================================ */
function autoFillTypeAndBehavior(name, root) {
    if (!name) return;

    const lower = name.toLowerCase();
    const typeSelect = root.querySelector("#item-type");
    const behaviorInput = root.querySelector("#item-behavior");

    if (!typeSelect || !behaviorInput) return;

    // نوع العنصر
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
        typeSelect.value = "product";
    }

    // سلوك العنصر
    const behaviors = [];
    if (lower.includes("صلاحية") || lower.includes("expiry")) behaviors.push("Expirable");
    if (lower.includes("دفعات") || lower.includes("batch")) behaviors.push("Batch");
    if (lower.includes("تسلسلي") || lower.includes("serial")) behaviors.push("Serial");

    if (behaviors.length && !behaviorInput.value) {
        behaviorInput.value = behaviors.join(" / ");
    }
}