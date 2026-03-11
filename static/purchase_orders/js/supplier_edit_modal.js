// ============================================================
// Supplier Edit Modal — يعمل مع UIGlobalEdit
// ============================================================

window.SupplierEditInit = {
    supplierId: null,
    overlay: null,

    init(id, overlay) {
        this.supplierId = id;
        this.overlay = overlay;

        console.log("🔥 SupplierEditInit.init CALLED WITH ID =", id);
    },

    async save() {
        const payload = {
            name: document.getElementById("supplier_name")?.value.trim(),
            phone: document.getElementById("supplier_phone")?.value.trim()
        };

        try {
            const res = await fetch(`/suppliers/api/update-full/${this.supplierId}`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(payload)
            });

            const data = await res.json();

            if (data.ok) {
                UIE.toast.success("تم تحديث بيانات المورد");
                this.overlay.remove();
                document.body.classList.remove("modal-open");
                location.reload();
            } else {
                UIE.toast.error("فشل تحديث المورد");
            }
        } catch (err) {
            console.error(err);
            UIE.toast.error("خطأ في الاتصال بالسيرفر");
        }
    }
};

// ============================================================
// التقاط حدث الحفظ من UIGlobalEdit
// ============================================================

document.addEventListener("UIGlobalSave", (e) => {
    if (e.detail.entity === "supplier") {
        SupplierEditInit.save();
    }
});