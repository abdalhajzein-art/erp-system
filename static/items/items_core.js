/* ============================================================
   ITEMS CORE — LISTING + SEARCH + FILTERS + KPI
============================================================ */

window.ITEMS = window.ITEMS || [];
window.FILTER_TYPE = window.FILTER_TYPE || "any";
window.FILTER_BEHAVIOR = window.FILTER_BEHAVIOR || "any";

/* ============================================================
   LOAD ITEMS
============================================================ */

async function loadItems() {
    try {
        const res = await fetch("/items/api/search");
        const data = await res.json();
        ITEMS = data.items || [];
        renderItems(ITEMS);
        fetchKPIs();
    } catch (err) {
        console.error("LOAD ITEMS ERROR:", err);
    }
}

/* ============================================================
   RENDER ITEMS
============================================================ */

function renderItems(items) {
    const list = document.getElementById("items-list");
    if (!list) return;

    list.innerHTML = "";

    if (!items.length) {
        list.innerHTML = `<div class="empty-state">لا توجد أصناف مطابقة للبحث</div>`;
        return;
    }

    items.forEach(item => {
        const row = document.createElement("div");
        row.className = "item-row";
        row.onclick = () => openItemForEdit(item.id);

        row.innerHTML = `
            <div class="item-name">${item.name}</div>
            <div class="item-code">${item.code || "-"}</div>
            <div class="item-type">${translateType(item.type)}</div>
            <div class="item-status ${item.status}">${translateStatus(item.status)}</div>
        `;

        list.appendChild(row);
    });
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
        archived: "مؤرشف"
    }[s] || s;
}

/* ============================================================
   SEARCH
============================================================ */

function smartSearchItems() {
    const input = document.getElementById("item-search");
    if (!input) return;

    const q = input.value;

    const params = new URLSearchParams({
        q,
        type: FILTER_TYPE,
        behavior: FILTER_BEHAVIOR
    });

    fetch(`/items/api/search?${params}`)
        .then(res => res.json())
        .then(data => renderItems(data.items || []))
        .catch(err => console.error("SEARCH ERROR:", err));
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

        const totalEl = document.getElementById("kpi-total-items");
        const typesEl = document.getElementById("kpi-types");
        const unitsEl = document.getElementById("kpi-units");
        const behaviorsEl = document.getElementById("kpi-behaviors");

        if (totalEl) totalEl.innerText = data.total;
        if (typesEl) typesEl.innerText = data.types;
        if (unitsEl) unitsEl.innerText = data.units;
        if (behaviorsEl) behaviorsEl.innerText = data.behaviors;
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
    loadItems();
});