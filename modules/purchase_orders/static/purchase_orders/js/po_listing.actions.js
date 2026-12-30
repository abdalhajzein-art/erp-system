// =============================
//  ACTION BUTTONS (EDIT / DELETE / VIEW)
//  FINAL SMART VERSION — CLEAN & MODERN (PURCHASE ORDERS)
// =============================

POListing.attachActionButtons = function() {

    if (this.actionEventsBound) return;
    this.actionEventsBound = true;

    document.addEventListener("click", (e) => {

        // 🔥 منع أي تفاعل إذا الضغط داخل FullView
        if (e.target.closest("#fullview-modal")) return;

        const btn = e.target.closest(".po-action-btn");
        if (!btn) return;

        // 🔥 منع الـ bubbling من العناصر الداخلية
        e.stopPropagation();

        // 🔥 ضمان قراءة الـ id من الزر نفسه وليس من child
        const action = btn.getAttribute("data-action");
        const type   = btn.getAttribute("data-type");
        const id     = btn.getAttribute("data-id");

        if (!id) {
            console.warn("❌ ACTION BUTTON WITHOUT VALID ID:", btn);
            return;
        }

        this.handleAction(action, type, id);
    });
};


// =============================
//  ACTION DISPATCHER
// =============================
POListing.handleAction = function(action, type, id) {

    // 🔍 عرض كامل
    if (action === "view") {
        FullView.open(type, id);
        return;
    }

    // ✏️ تعديل
    if (action === "edit" && type === "po") {
        POAddModal.open(id, "edit");
        return;
    }

    // 🗑️ حذف — صندوق تأكيد
    if (action === "delete" && type === "po") {

        UIEConfirm.show(
            `هل ترغب بحذف أمر الشراء رقم ${POListing.posMap[id].po_number}؟`,
            "نعم، احذف",
            "لا",
            () => this.deletePO(id)
        );

        return;
    }
};


// =============================
//  DELETE API CALL
// =============================
POListing.deletePO = async function(id) {

    try {
        const res = await fetch(`/api/purchase-orders/${id}`, {
            method: "DELETE"
        });

        const data = await res.json();

        if (!data || !data.ok) {
            (window.UIE && window.UIE.notify ? window.UIE.notify.info("تعذر حذف أمر الشراء.") : console.info("تعذر حذف أمر الشراء."));
            return;
        }

        // تحديث الواجهة بعد الحذف
        this.refreshAfterDelete("po", id);

        (window.UIE && window.UIE.notify ? window.UIE.notify.info("تم حذف أمر الشراء بنجاح.") : console.info("تم حذف أمر الشراء بنجاح."));

    } catch (err) {
        console.error(err);
        (window.UIE && window.UIE.notify ? window.UIE.notify.info("لم يتم الاتصال بالخادم.") : console.info("لم يتم الاتصال بالخادم."));
    }
};


// =============================
//  SMART REFRESH AFTER EDIT
// =============================
POListing.refreshAfterEdit = function(type, id) {

    if (this.currentOpen && this.currentOpen.id == id && this.currentOpen.type == type) {
        if (type === "po") this.renderPOCard(id);
    }

    this.loadList();
};


// =============================
//  SMART REFRESH AFTER DELETE
// =============================
POListing.refreshAfterDelete = function(type, id) {

    if (this.currentOpen && this.currentOpen.id == id && this.currentOpen.type == type) {

        const row = document.querySelector(`.po-row[data-type="${type}"][data-id="${id}"]`);
        if (row) row.classList.remove("expanded");

        const box = document.getElementById(`po_expand_${type}_${id}`);
        if (box) box.style.display = "none";

        this.currentOpen = null;
    }

    this.loadList();
};