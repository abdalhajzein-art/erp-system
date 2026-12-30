// =============================
//  ACTION BUTTONS (EDIT / DELETE / VIEW)
//  FINAL SMART VERSION — CLEAN & MODERN (SALES)
// =============================

SOListing.attachActionButtons = function() {

    if (this.actionEventsBound) return;
    this.actionEventsBound = true;

    document.addEventListener("click", (e) => {
        const btn = e.target.closest(".so-action-btn");
        if (!btn) return;

        e.stopPropagation();

        const { action, type, id } = btn.dataset;
        this.handleAction(action, type, id);
    });
};


// =============================
//  ACTION DISPATCHER
// =============================
SOListing.handleAction = function(action, type, id) {

    // 🔍 عرض كامل
    if (action === "view") {
        FullView.open(type, id);
        return;
    }

    // ✏️ تعديل
    if (action === "edit" && type === "so") {
        SOAddModal.open(id, "edit");
        return;
    }

    // 🗑️ حذف — صندوق تأكيد
    if (action === "delete" && type === "so") {

        UIEConfirm.show(
            `هل ترغب بحذف أمر البيع رقم ${SOListing.sosMap[id].so_number}؟`,
            "نعم، احذف",
            "لا",
            () => this.deleteSO(id)
        );

        return;
    }
};


// =============================
//  DELETE API CALL
// =============================
SOListing.deleteSO = async function(id) {

    try {
        const res = await fetch(`/api/sales-orders/${id}`, {
            method: "DELETE"
        });

        const data = await res.json();

        if (!data || !data.ok) {
            (window.UIE && window.UIE.notify ? window.UIE.notify.info("تعذر حذف أمر البيع.") : console.info("تعذر حذف أمر البيع."));
            return;
        }

        // تحديث الواجهة بعد الحذف
        this.refreshAfterDelete("so", id);

        (window.UIE && window.UIE.notify ? window.UIE.notify.info("تم حذف أمر البيع بنجاح.") : console.info("تم حذف أمر البيع بنجاح."));

    } catch (err) {
        console.error(err);
        (window.UIE && window.UIE.notify ? window.UIE.notify.info("لم يتم الاتصال بالخادم.") : console.info("لم يتم الاتصال بالخادم."));
    }
};


// =============================
//  SMART REFRESH AFTER EDIT
// =============================
SOListing.refreshAfterEdit = function(type, id) {

    if (this.currentOpen && this.currentOpen.id == id && this.currentOpen.type == type) {
        if (type === "so") this.renderSOCard(id);
    }

    this.loadList();
};


// =============================
//  SMART REFRESH AFTER DELETE
// =============================
SOListing.refreshAfterDelete = function(type, id) {

    if (this.currentOpen && this.currentOpen.id == id && this.currentOpen.type == type) {

        const row = document.querySelector(`.so-row[data-type="${type}"][data-id="${id}"]`);
        if (row) row.classList.remove("expanded");

        const box = document.getElementById(`so_expand_${type}_${id}`);
        if (box) box.style.display = "none";

        this.currentOpen = null;
    }

    this.loadList();
};