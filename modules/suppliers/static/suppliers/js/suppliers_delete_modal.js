/* ============================================================
   SUPPLIER DELETE MODAL — FINAL & GUARANTEED WORKING VERSION
============================================================ */

window.SupplierDeleteModal = {

    id: null,
    name: null,
    afterDelete: null,

    open(id, name) {
        this.id = id;
        this.name = name;

        UIEModal.open({
            title: "🗑️ حذف المورد",
            size: "auto",
            closeOnBg: true,

            body: `
                <div style="line-height:1.8; padding:10px;">
                    هل أنت متأكد أنك تريد حذف المورد:
                    <br>
                    <strong style="color:#ff6b6b;">${name}</strong>
                    <br><br>
                    هذا الإجراء لا يمكن التراجع عنه.
                </div>
            `,

            footer: [
                { label: "إلغاء", type: "light", action: "close" },
                { label: "حذف", type: "danger", action: "submit" }
            ],

            // ⭐ UIEModal سيدعو هذه الدالة عند الضغط على "حذف"
            onSubmit: () => this.confirm()
        });
    },

    confirm() {
        fetch(`/suppliers/api/delete/${this.id}`, {
            method: "DELETE"
        })
        .then(r => r.json())
        .then(res => {
            if (!res.ok) {
                UIE.toast.error(res.error || "تعذّر حذف المورد");
                return;
            }

            UIE.toast.success("تم حذف المورد بنجاح");
            UIEModal.close();

            if (this.afterDelete) {
                this.afterDelete();
            } else if (window.suppliersListing) {
                suppliersListing.load();
            }
        })
        .catch(() => {
            UIE.toast.error("خطأ في الاتصال بالخادم");
        });
    }
};