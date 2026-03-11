// =============================
//  ROW EVENTS
// =============================

POListing.attachRowEvents = function() {
    const rows = this.listEl.querySelectorAll(".po-row");

    rows.forEach(row => {
        row.addEventListener("click", (e) => {

            // منع فتح/إغلاق البطاقة عند الضغط على أي زر داخل الصندوق الذكي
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

            const id = row.getAttribute("data-id");
            const type = row.getAttribute("data-type");

            this.toggleRow(type, id);
        });
    });
};



// =============================
//  TOGGLE SMART CARD
// =============================

POListing.toggleRow = function(type, id) {
    const expandId = `po_expand_${type}_${id}`;
    const box = document.getElementById(expandId);
    if (!box) return;

    // إغلاق البطاقة السابقة
    if (this.currentOpen && (this.currentOpen.type !== type || this.currentOpen.id !== id)) {
        const prevBox = document.getElementById(`po_expand_${this.currentOpen.type}_${this.currentOpen.id}`);
        if (prevBox) prevBox.style.display = "none";
        this.currentOpen = null;
    }

    // إغلاق البطاقة الحالية إذا كانت مفتوحة
    if (this.currentOpen && this.currentOpen.type === type && this.currentOpen.id === id && box.style.display === "block") {
        box.classList.remove("open");
        box.style.display = "none";
        this.currentOpen = null;
        return;
    }

    // فتح البطاقة
    this.currentOpen = { type, id };
    box.classList.add("open");
    box.style.display = "block";

    // تحميل محتوى البطاقة حسب النوع
    if (type === "supplier") {
        this.renderSupplierCard(id);
    } else if (type === "po") {
        this.renderPOCard(id);
    } else if (type === "item") {
        this.renderItemCard(id);
    } else if (type === "warehouse") {
        this.renderWarehouseCard(id);
    }

    // =============================
    //  ربط أزرار الصندوق الذكي
    // =============================
    setTimeout(() => {

        // زر عرض كامل
        const zoomBtn = box.querySelector(".po-btn-zoom");
        if (zoomBtn) {
            zoomBtn.addEventListener("click", (e) => {
                e.stopPropagation();
                FullView.open(type, id);
            });
        }

        // زر تعديل
        const editBtn = box.querySelector(".po-btn-edit");
        if (editBtn) {
            editBtn.addEventListener("click", (e) => {
                e.stopPropagation();
                if (typeof POEditModal !== "undefined") {
                    POEditModal.open(id);
                }
            });
        }

        // زر حذف
        const deleteBtn = box.querySelector(".po-btn-delete");
        if (deleteBtn) {
            deleteBtn.addEventListener("click", (e) => {
                e.stopPropagation();
                if (typeof PODeleteModal !== "undefined") {
                    PODeleteModal.open(id);
                }
            });
        }

    }, 50);
};