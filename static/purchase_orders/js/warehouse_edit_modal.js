window.WarehouseEditInit = {
    warehouseId: null,
    overlay: null,

    init(id, overlay) {
        this.warehouseId = id;
        this.overlay = overlay;

        console.log("🔥 WarehouseEditInit.init CALLED WITH ID =", id);
    },

    async save() {
        const payload = {
            name: document.getElementById("warehouse_name").value.trim(),
            location: document.getElementById("warehouse_location").value.trim()
        };

        try {
            const res = await fetch(`/warehouses/api/update/${this.warehouseId}`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(payload)
            });

            const data = await res.json();

            if (data.ok) {
                UIE.toast.success("تم تحديث المستودع");
                this.overlay.remove();
                document.body.classList.remove("modal-open");
                location.reload();
            } else {
                UIE.toast.error("فشل تحديث المستودع");
            }
        } catch (err) {
            console.error(err);
            UIE.toast.error("خطأ في الاتصال بالسيرفر");
        }
    }
};

document.addEventListener("UIGlobalSave", (e) => {
    if (e.detail.entity === "warehouse") {
        WarehouseEditInit.save();
    }
});