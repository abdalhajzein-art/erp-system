// =============================
//  ACTION BUTTONS (EDIT / DELETE / VIEW)
// =============================

POListing.attachActionButtons = function() {
    const buttons = document.querySelectorAll(".po-action-btn");

    buttons.forEach(btn => {
        btn.addEventListener("click", (e) => {
            e.stopPropagation();

            const action = btn.getAttribute("data-action");
            const type = btn.getAttribute("data-type");
            const id = btn.getAttribute("data-id");

            // 🔍 عرض كامل (FullView)
            if (action === "view") {
                FullView.open(type, id);
                return;
            }

            // ✏️ تعديل — فتح داخل المودال الجلوبال
            if (action === "edit") {
                UIGlobalEdit.open(type, id);   // ← ← ← التعديل هنا
                return;
            }

            // 🗑️ حذف
            if (action === "delete") {
                UIEDeleteModal.open(id, `${type} #${id}`);
                return;
            }
        });
    });
};