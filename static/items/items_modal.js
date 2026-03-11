/* ============================================================
   ITEMS MODAL — OPEN / EDIT / SAVE / SECTIONS
============================================================ */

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
   OPEN MODAL (NEW)
============================================================ */
function openItemModal() {
    const template = document.getElementById("item-modal-content");

    // 🔥 الحل الصحيح: DocumentFragment → HTMLElement
    const fragment = template.content.cloneNode(true);
    const wrapper = document.createElement("div");
    wrapper.appendChild(fragment);

    UIEModal.open({
        title: "عنصر جديد",
        body: wrapper,   // ← الآن HTMLElement وليس DocumentFragment
        size: "xl",
        mode: "center",
        footer: [
            { label: "إلغاء", type: "light", action: "close" },
            { label: "💾 حفظ", type: "primary", action: "submit" }
        ],
        onSubmit: saveItem
    });

    // ميزات ذكية إضافية
    setTimeout(() => {
        if (typeof initItemModalSmartFeatures === "function") {
            initItemModalSmartFeatures();
        }
    }, 50);
}

/* ============================================================
   OPEN MODAL FOR NEW ITEM
============================================================ */
function openNewItem() {
    openItemModal();
}

/* ============================================================
   OPEN MODAL FOR EDIT
============================================================ */
async function openItemForEdit(id) {
    const res = await fetch(`/items/api/full/${id}`);
    const data = await res.json();
    const item = data.item;

    openItemModal();

    setTimeout(() => {
        const root = document.querySelector("#uie-modal-body");

        root.querySelector("#item-name").value = item.name || "";
        root.querySelector("#item-code").value = item.code || "";
        root.querySelector("#item-type").value = item.type || "product";
        root.querySelector("#item-status").value = item.status || "active";
        root.querySelector("#item-behavior").value = item.behavior || "";

        if (typeof loadUnitsIntoModal === "function") {
            loadUnitsIntoModal(item.units || []);
        }

        if (typeof loadAttributesIntoModal === "function") {
            loadAttributesIntoModal(item.attributes || []);
        }

        if (typeof initItemModalSmartFeatures === "function") {
            initItemModalSmartFeatures();
        }
    }, 50);
}

/* ============================================================
   SAVE ITEM (BASIC INFO ONLY)
============================================================ */
async function saveItem() {
    const root = document.querySelector("#uie-modal-body");

    const payload = {
        name: root.querySelector("#item-name").value,
        code: root.querySelector("#item-code").value,
        type: root.querySelector("#item-type").value,
        status: root.querySelector("#item-status").value,
        behavior: root.querySelector("#item-behavior").value
    };

    const res = await fetch("/items/api/create", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
    });

    const data = await res.json();
    const itemId = data.item;

    if (typeof saveUnits === "function") {
        await saveUnits(itemId);
    }

    if (typeof saveAttributes === "function") {
        await saveAttributes(itemId);
    }

    UIE.toast.success("تم حفظ المنتج بنجاح");
    UIEModal.close();
    loadItems();
}