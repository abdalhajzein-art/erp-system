/* ============================================================
   FullView — Unified Smart Modal (Refactored Version)
   Designed for Abd — ERP Purchasing System
   ============================================================ */

window.FullView = window.FullView || {};

(function () {

    /* ============================
       State
       ============================ */
    const state = {
        type: null,
        id: null,
        data: null,
        activeTab: "overview",
        isOpen: false,
        cache: {},
    };

    /* ============================
       Public API
       ============================ */
    FullView.open = async function (type, id) {
        try {
            state.type = type;
            state.id = id;
            state.activeTab = "overview";

            await loadData(type, id);
            renderHeader();
            renderTabs();
            renderContent();
            openModal();
        } catch (e) {
            console.error(e);
            showError("حدث خطأ أثناء تحميل البيانات");
        }
    };

    /* ============================
       NEW — Invalidate Cache
       ============================ */
    FullView.invalidate = function (type, id) {
        const key = `${type}_${id}`;
        delete state.cache[key];
        console.log("FullView cache cleared for:", key);
    };

    /* ============================
       DOM Elements
       ============================ */
    const panel          = document.getElementById("fullview-panel");
    const overlay        = document.getElementById("fullview-overlay");
    const tabsContainer  = document.querySelector(".fv-tabs");
    const content        = document.querySelector(".fv-tab-content");
    const headerTitle    = document.querySelector(".fv-header-title");
    const headerSubtitle = document.querySelector(".fv-header-subtitle");

    if (!panel || !overlay || !tabsContainer || !content) {
        console.warn("FullView: required DOM elements not found.");
        return;
    }

    /* ============================
       Modal Controls
       ============================ */
    function openModal() {
        overlay.classList.add("active");
        panel.classList.add("active");
        state.isOpen = true;
    }

    function closeModal() {
        overlay.classList.remove("active");
        panel.classList.remove("active");
        state.isOpen = false;
    }

    document.addEventListener("click", (e) => {
        if (e.target.closest(".fv-close")) closeModal();
    });

    overlay.addEventListener("click", (e) => {
        if (e.target === overlay) closeModal();
    });

    /* ============================
       Trigger via data-fullview
       ============================ */
    document.addEventListener("click", (e) => {
        const el = e.target.closest("[data-fullview]");
        if (!el) return;

        const type = el.dataset.type;
        const id   = el.dataset.id;
        if (!type || !id) return;

        FullView.open(type, id);
    });

    /* ============================================================
       Data Loading — النسخة المعدّلة بالكامل
       ============================================================ */
    async function loadData(type, id) {
        const key = `${type}_${id}`;

        // 1) الكاش
        if (state.cache[key]) {
            state.data = state.cache[key];
            return;
        }

        showLoading();
        let result = {};

        /* ============================================================
           1) أمر شراء — PO
           ============================================================ */
        if (type === "po") {
            const det = await fetchJSON(`/purchase-orders/api/details/${id}`);

            result.details = {
                order: det.order,
                items: det.items,
                files: det.files,
                timeline: det.timeline
            };

            result.stats    = det.stats;
            result.extra    = det.extra;
            result.files    = { files: det.files };
            result.timeline = { timeline: det.timeline };
        }

        /* ============================================================
           2) مستودع — Warehouse
           ============================================================ */
        else if (type === "warehouse") {
            const wDet = await fetchJSON(`/purchase-orders/api/warehouse-details/${id}`);

            result.details = { warehouse: wDet.warehouse };
            result.stats   = wDet.stats;
            result.purchase_orders = wDet.purchase_orders;

            try {
                result.topSuppliers = await fetchJSON(`/purchase-orders/api/warehouse-suppliers/${id}`);
                result.topItems     = await fetchJSON(`/purchase-orders/api/warehouse-items/${id}`);
            } catch(e) {
                console.warn("بعض تقارير المستودع الإضافية غير متوفرة حالياً");
            }
        }

        /* ============================================================
           3) المورد + الصنف — Unified View
           ============================================================ */
        else {
            const res = await fetchJSON(`/purchase-orders/unified-view?type=${type}&id=${id}&json=1`);

            // دمج البيانات كما يتوقع FullView.js
            result.details     = res.details || {};
            result.stats       = res.stats || {};
            result.lastOrders  = res.lastOrders || {};

            // المورد أو الصنف
            result.suppliers   = res.suppliers || res.topItems || {};
            result.warehouses  = res.warehouses || {};
            result.prices      = res.prices || [];

            // علاقات إضافية
            result.relations   = res.relations || {};
        }

        state.cache[key] = result;
        state.data = result;
    }

    async function fetchJSON(url) {
        console.log("FullView Fetching:", url);
        const res = await fetch(url);
        if (!res.ok) throw new Error(`HTTP Error: ${res.status} on ${url}`);
        return await res.json();
    }
/* ============================
       Header Renderer
       ============================ */
    function renderHeader() {
        const t = state.type;
        const d = state.data;

        let title = "";
        let subtitle = "";

        if (t === "po" && d.details?.order) {
            const o = d.details.order;
            title    = `أمر شراء #${o.po_number}`;
            subtitle = `${o.supplier?.name || "-"} — ${o.warehouse?.name || "-"}`;
        }

        else if (t === "supplier" && d.details?.supplier) {
            title    = d.details.supplier.name;
            subtitle = d.details.supplier.company || d.details.supplier.phone || "";
        }

        else if (t === "item" && d.details?.item) {
            title    = d.details.item.name;
            subtitle = d.details.item.code || d.details.item.sku || "";
        }

        else if (t === "warehouse" && d.details?.warehouse) {
            title    = d.details.warehouse.name;
            subtitle = d.details.warehouse.location || "";
        }

        headerTitle.textContent    = title;
        headerSubtitle.textContent = subtitle;
    }

    /* ============================
       Tabs Renderer
       ============================ */
    function renderTabs() {
        const t = state.type;
        const tabs = [
            { id: "overview",  label: "نظرة عامة" },
            { id: "relations", label: "العلاقات" },
        ];

        if (t === "po") {
            tabs.push({ id: "activity", label: "النشاط" });
            tabs.push({ id: "files",    label: "الملفات" });
        }

        if (t === "item") {
            tabs.push({ id: "prices",   label: "الأسعار" });
        }

        tabsContainer.innerHTML = tabs.map(tab => `
            <div class="fv-tab ${state.activeTab === tab.id ? "active" : ""}"
                 data-tab="${tab.id}">
                ${tab.label}
            </div>
        `).join("");

        tabsContainer.querySelectorAll(".fv-tab").forEach(el => {
            el.addEventListener("click", () => {
                state.activeTab = el.dataset.tab;
                renderTabs();
                renderContent();
            });
        });
    }

    /* ============================
       Content Router
       ============================ */
    function renderContent() {
        const tab = state.activeTab;

        if (tab === "overview")   return renderOverview();
        if (tab === "relations")  return renderRelations();
        if (tab === "activity")   return renderActivity();
        if (tab === "files")      return renderFiles();
        if (tab === "prices")     return renderPrices();

        content.innerHTML = `<div class="fv-empty">لا توجد بيانات</div>`;
    }

    /* ============================
       Overview Renderer
       ============================ */
    function renderOverview() {
        const t = state.type;
        const d = state.data;
        let html = "";

        /* -------------------------
           أمر شراء
        ------------------------- */
        if (t === "po" && d.details?.order) {
            const o = d.details.order;

            html = `
                <div class="fv-section">
                    <h3>بيانات أمر الشراء</h3>
                    <div class="fv-grid">
                        ${kv("رقم الطلب", o.po_number)}
                        ${kv("الحالة", o.status_label)}
                        ${kv("تاريخ الطلب", o.order_date)}
                        ${kv("المورد", o.supplier?.name)}
                        ${kv("المستودع", o.warehouse?.name)}
                        ${kv("الإجمالي النهائي", `${o.grand_total} ${o.currency}`)}
                    </div>
                </div>

                <div class="fv-section">
                    <h3>الأصناف</h3>
                    ${renderTable(
                        ["الصنف", "الكمية", "الوحدة", "السعر", "الإجمالي"],
                        (d.details.items || []).map(i => [
                            i.name,
                            i.quantity,
                            i.unit,
                            i.unit_price,
                            i.total_price
                        ])
                    )}
                </div>
            `;
        }

        /* -------------------------
           المورد
        ------------------------- */
        else if (t === "supplier" && d.details?.supplier) {
            const s = d.details.supplier;
            const st = d.stats || {};

            html = `
                <div class="fv-section">
                    <h3>بيانات المورد</h3>
                    <div class="fv-grid">
                        ${kv("الاسم", s.name)}
                        ${kv("الشركة", s.company)}
                        ${kv("الهاتف", s.phone)}
                        ${kv("البريد", s.email)}
                        ${kv("العنوان", s.address)}
                    </div>
                </div>

                <div class="fv-section">
                    <h3>إحصائيات المورد</h3>
                    <div class="fv-grid">
                        ${kv("عدد أوامر الشراء", st.po_count)}
                        ${kv("إجمالي المشتريات", st.total_purchases)}
                        ${kv("آخر عملية شراء", st.last_order_date)}
                    </div>
                </div>
            `;
        }

        /* -------------------------
           الصنف
        ------------------------- */
        else if (t === "item" && d.details?.item) {
            const it = d.details.item;
            const st = d.stats || {};

            html = `
                <div class="fv-section">
                    <h3>بيانات الصنف</h3>
                    <div class="fv-grid">
                        ${kv("الاسم", it.name)}
                        ${kv("الكود", it.code)}
                        ${kv("SKU", it.sku)}
                        ${kv("الوحدة الأساسية", it.base_unit)}
                        ${kv("السعر الأساسي", it.base_price)}
                        ${kv("سعر الكلفة", it.cost_price)}
                    </div>
                </div>

                <div class="fv-section">
                    <h3>إحصائيات الصنف</h3>
                    <div class="fv-grid">
                        ${kv("عدد مرات الشراء", st.purchase_count)}
                        ${kv("إجمالي الكمية", st.total_qty)}
                        ${kv("متوسط السعر", st.avg_price)}
                        ${kv("آخر سعر شراء", st.last_price)}
                        ${kv("عدد الموردين", st.suppliers_count)}
                        ${kv("عدد المستودعات", st.warehouses_count)}
                    </div>
                </div>
            `;
        }

        /* -------------------------
           المستودع
        ------------------------- */
        else if (t === "warehouse" && d.details?.warehouse) {
            const w = d.details.warehouse;
            const st = d.stats || {};

            html = `
                <div class="fv-section">
                    <h3>بيانات المستودع</h3>
                    <div class="fv-grid">
                        ${kv("الاسم", w.name)}
                        ${kv("الموقع", w.location)}
                    </div>
                </div>

                <div class="fv-section">
                    <h3>إحصائيات المستودع</h3>
                    <div class="fv-grid">
                        ${kv("عدد أوامر الشراء", st.po_count)}
                        ${kv("إجمالي المشتريات", st.total_purchases)}
                        ${kv("آخر عملية شراء", st.last_po_date)}
                    </div>
                </div>
            `;
        }

        content.innerHTML = html;
    }
/* ============================
       Relations Renderer
       ============================ */
    function renderRelations() {
        const t = state.type;
        const d = state.data;

        let html = `<div class="fv-section"><h3>العلاقات</h3>`;

        /* -------------------------
           المورد
        ------------------------- */
        if (t === "supplier") {
            html += renderSimpleList("آخر أوامر الشراء", d.lastOrders?.orders || [], o =>
                `${o.po_number} — ${o.date} — ${o.grand_total}`
            );

            html += renderSimpleList("أهم الأصناف", d.topItems?.items || [], i =>
                `${i.name} — ${i.total_qty} كمية — آخر سعر: ${i.last_price || "-"}`
            );

            html += renderSimpleList("المستودعات", d.warehouses?.warehouses || [], w =>
                `${w.name} — ${w.po_count} أوامر — ${w.total_amount}`
            );
        }

        /* -------------------------
           الصنف
        ------------------------- */
        else if (t === "item") {
            html += renderSimpleList("آخر أوامر الشراء", d.lastOrders?.orders || [], o =>
                `${o.po_number} — ${o.date} — ${o.total}`
            );

            html += renderSimpleList("الموردون", d.suppliers?.suppliers || [], s =>
                `${s.name} — ${s.po_count} أوامر — آخر سعر: ${s.last_price}`
            );

            html += renderSimpleList("المستودعات", d.warehouses?.warehouses || [], w =>
                `${w.name} — ${w.total_qty} كمية — آخر تاريخ: ${w.last_date}`
            );
        }

        /* -------------------------
           المستودع
        ------------------------- */
        else if (t === "warehouse") {
            html += renderSimpleList("الموردون", d.topSuppliers?.suppliers || [], s =>
                `${s.name} — ${s.po_count} أوامر — ${s.total_amount}`
            );

            html += renderSimpleList("الأصناف", d.topItems?.items || [], i =>
                `${i.name} — ${i.total_qty} كمية — آخر سعر: ${i.last_price}`
            );
        }

        /* -------------------------
           أمر شراء
        ------------------------- */
        else if (t === "po") {
            html += `
                <div class="fv-subsection">
                    <h4>العلاقات الأساسية</h4>
                    <ul class="fv-list">
                        <li>المورد: ${d.details?.order?.supplier?.name || "-"}</li>
                        <li>المستودع: ${d.details?.order?.warehouse?.name || "-"}</li>
                        <li>عدد الأصناف: ${(d.details?.items || []).length}</li>
                    </ul>
                </div>
            `;
        }

        html += `</div>`;
        content.innerHTML = html;
    }

    /* ============================
       Activity Renderer
       ============================ */
    function renderActivity() {
        const timeline = state.data.timeline?.timeline || [];

        if (!timeline.length) {
            content.innerHTML = `<div class="fv-empty">لا يوجد نشاط مسجل</div>`;
            return;
        }

        content.innerHTML = `
            <div class="fv-section">
                <h3>سجل النشاط</h3>
                <ul class="fv-timeline">
                    ${timeline.map(t => `
                        <li class="fv-tl-item">
                            <div class="fv-tl-header">
                                <span class="fv-tl-action">${t.action}</span>
                                <span class="fv-tl-date">${t.created_at}</span>
                            </div>
                            ${t.note ? `<div class="fv-tl-note">${t.note}</div>` : ""}
                        </li>
                    `).join("")}
                </ul>
            </div>
        `;
    }

    /* ============================
       Files Renderer
       ============================ */
    function renderFiles() {
        const files = state.data.files?.files || [];

        if (!files.length) {
            content.innerHTML = `<div class="fv-empty">لا توجد ملفات مرفقة</div>`;
            return;
        }

        content.innerHTML = `
            <div class="fv-section">
                <h3>الملفات المرفقة</h3>
                <ul class="fv-files">
                    ${files.map(f => `
                        <li class="fv-file-item">
                            <div class="fv-file-main">
                                <a href="${f.url || "#"}" target="_blank" class="fv-file-name">
                                    ${f.name || "ملف بدون اسم"}
                                </a>
                                <span class="fv-file-size">${f.size || ""}</span>
                            </div>
                            <div class="fv-file-meta">
                                ${f.uploaded_at ? `تاريخ الرفع: ${f.uploaded_at}` : ""}
                                ${f.uploader ? ` — بواسطة: ${f.uploader}` : ""}
                            </div>
                        </li>
                    `).join("")}
                </ul>
            </div>
        `;
    }

    /* ============================
       Prices Renderer
       ============================ */
    function renderPrices() {
        const prices = state.data.prices || [];

        if (!prices.length) {
            content.innerHTML = `<div class="fv-empty">لا توجد بيانات أسعار</div>`;
            return;
        }

        content.innerHTML = `
            <div class="fv-section">
                <h3>تاريخ الأسعار</h3>
                ${renderTable(
                    ["التاريخ", "المورد", "رقم الطلب", "السعر"],
                    prices.map(p => [
                        p.order_date || "-",
                        p.supplier || "-",
                        p.po_number || "-",
                        p.unit_price || "-"
                    ])
                )}
            </div>
        `;
    }
/* ============================
       Helpers
       ============================ */

    function kv(label, value) {
        return `
            <div class="fv-kv">
                <div class="fv-kv-label">${label}</div>
                <div class="fv-kv-value">${value == null ? "-" : value}</div>
            </div>
        `;
    }

    function renderTable(headers, rows) {
        if (!rows.length) {
            return `<div class="fv-empty">لا توجد بيانات</div>`;
        }

        return `
            <table class="fv-table">
                <thead>
                    <tr>${headers.map(h => `<th>${h}</th>`).join("")}</tr>
                </thead>
                <tbody>
                    ${rows.map(r => `
                        <tr>${r.map(c => `<td>${c == null ? "-" : c}</td>`).join("")}</tr>
                    `).join("")}
                </tbody>
            </table>
        `;
    }

    function renderSimpleList(title, items, mapFn) {
        if (!items.length) return "";

        return `
            <div class="fv-subsection">
                <h4>${title}</h4>
                <ul class="fv-list">
                    ${items.map(i => `<li>${mapFn(i)}</li>`).join("")}
                </ul>
            </div>
        `;
    }

    function showLoading() {
        content.innerHTML = `
            <div class="fv-loading">
                <div class="fv-spinner"></div>
                جاري التحميل...
            </div>
        `;
    }

    function showError(msg) {
        content.innerHTML = `
            <div class="fv-error">${msg}</div>
        `;
    }

    /* ============================
       END OF MODULE
       ============================ */
})();            