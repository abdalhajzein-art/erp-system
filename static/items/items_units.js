/* ============================================================
   ITEMS UNITS & ATTRIBUTES — ADD / LOAD / SAVE
============================================================ */

/* ============================================================
   UNITS — ADD ROW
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

/* ============================================================
   UNITS — LOAD INTO MODAL
============================================================ */
function loadUnitsIntoModal(units) {
    const list = document.getElementById("units-list");
    if (!list) return;

    list.innerHTML = "";
    units.forEach(u => addUnitRow(u));
}

/* ============================================================
   UNITS — SAVE TO BACKEND
============================================================ */
async function saveUnits(itemId) {
    const rows = [...document.querySelectorAll(".unit-row")];

    for (const r of rows) {
        const payload = {
            name: r.querySelector(".unit-name").value,
            factor: r.querySelector(".unit-factor").value
        };

        await fetch(`/items/api/unit/add/${itemId}`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        });
    }
}

/* ============================================================
   ATTRIBUTES — ADD ROW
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

/* ============================================================
   ATTRIBUTES — LOAD INTO MODAL
============================================================ */
function loadAttributesIntoModal(attrs) {
    const list = document.getElementById("attributes-list");
    if (!list) return;

    list.innerHTML = "";
    attrs.forEach(a => addAttributeRow(a));
}

/* ============================================================
   ATTRIBUTES — SAVE TO BACKEND
============================================================ */
async function saveAttributes(itemId) {
    const rows = [...document.querySelectorAll(".attr-row")];

    for (const r of rows) {
        const payload = {
            key: r.querySelector(".attr-key").value,
            type: r.querySelector(".attr-type").value,
            value: r.querySelector(".attr-value").value
        };

        await fetch(`/items/api/attribute/add/${itemId}`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        });
    }
}