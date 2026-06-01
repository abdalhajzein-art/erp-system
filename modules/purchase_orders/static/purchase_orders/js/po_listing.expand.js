// =============================
//  ROW EVENTS — ENTERPRISE CLEAN VERSION (PURCHASE ORDERS)
// =============================

POListing.attachRowEvents = function () {

    if (this.rowEventsBound) return;
    this.rowEventsBound = true;

    this.listEl.addEventListener("click", (e) => {

        const row = e.target.closest(".po-row");
        if (!row) return;

        // منع فتح الكرت عند الضغط على أزرار داخل الكرت
        if (
            e.target.closest(".po-expand-actions") ||
            e.target.closest(".po-mode-buttons") ||
            e.target.closest(".po-action-btn") ||
            e.target.closest(".po-btn-edit") ||
            e.target.closest(".po-btn-delete") ||
            e.target.closest(".po-btn-zoom")
        ) {
            return;
        }

        const { id, type } = row.dataset;
        if (!id || !type) return;

        this.toggleRow(type, id);
    });
};



// =============================
//  TOGGLE SMART CARD — ENTERPRISE VERSION (PURCHASE ORDERS)
// =============================

POListing.toggleRow = function (type, id) {

    const box = document.getElementById(`po_expand_${type}_${id}`);
    if (!box) return;

    const open = this.currentOpen;

    // -----------------------------
    //  إغلاق البطاقة السابقة
    // -----------------------------
    if (open && (open.type !== type || open.id !== id)) {

        const prev = document.getElementById(`po_expand_${open.type}_${open.id}`);
        if (prev) {
            prev.classList.remove("open");
            prev.style.display = "none";
        }

        this.currentOpen = null;
    }

    // -----------------------------
    //  إغلاق البطاقة الحالية إذا كانت مفتوحة
    // -----------------------------
    const isSameCardOpen =
        open &&
        open.type === type &&
        open.id === id &&
        box.style.display === "block";

    if (isSameCardOpen) {
        box.classList.remove("open");
        box.style.display = "none";
        this.currentOpen = null;
        return;
    }

    // -----------------------------
    //  فتح البطاقة
    // -----------------------------
    this.currentOpen = { type, id };
    box.style.display = "block";

    // إعادة تشغيل الأنيميشن
    box.getBoundingClientRect();
    box.classList.add("open");

    // -----------------------------
    //  تحميل محتوى البطاقة حسب النوع (Dispatch)
    // -----------------------------
    const handlers = {
        supplier:  () => this.renderSupplierCard(id),
        po:        () => this.renderPOCard(id),
        item:      () => this.renderItemCard(id),
        warehouse: () => this.renderWarehouseCard(id)
    };

    const handler = handlers[type];
    if (handler) handler();
};