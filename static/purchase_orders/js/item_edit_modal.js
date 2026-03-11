// ============================================================
// Item Edit Modal — يعمل مع UIGlobalEdit
// ============================================================

window.ItemEditInit = {
    itemId: null,
    overlay: null,

    init(id, overlay) {
        this.itemId = id;
        this.overlay = overlay;

        console.log("🔥 ItemEditInit.init CALLED WITH ID =", id);
    },

    async save() {

        // ============================================================
        // بناء الـ Payload الكامل المتوافق مع update-full
        // ============================================================

        const payload = {
            // -----------------------------
            // 1) Basic fields
            // -----------------------------
            name: document.getElementById("item_name")?.value.trim(),
            code: document.getElementById("item_code")?.value.trim(),
            sku: document.getElementById("item_sku")?.value.trim(),
            type: document.getElementById("item_type")?.value,
            behavior: document.getElementById("item_behavior")?.value,
            base_unit: document.getElementById("item_base_unit")?.value,

            // -----------------------------
            // 2) Prices
            // -----------------------------
            base_price: parseFloat(document.getElementById("item_base_price")?.value || 0),
            cost_price: parseFloat(document.getElementById("item_cost_price")?.value || 0),

            // -----------------------------
            // 3) Flags
            // -----------------------------
            flags: {
                has_weight: document.getElementById("flag_has_weight")?.checked,
                has_volume: document.getElementById("flag_has_volume")?.checked,
                is_composite: document.getElementById("flag_is_composite")?.checked,
                is_expirable: document.getElementById("flag_is_expirable")?.checked,
                is_batch_tracked: document.getElementById("flag_is_batch")?.checked,
                is_serial_tracked: document.getElementById("flag_is_serial")?.checked,
            },

            // -----------------------------
            // 4) Units
            // -----------------------------
            units: Array.from(document.querySelectorAll(".unit-row")).map(row => ({
                id: row.dataset.id || null,
                name: row.querySelector(".unit-name")?.value,
                factor: parseFloat(row.querySelector(".unit-factor")?.value || 1),
                is_base: row.querySelector(".unit-is-base")?.checked
            })),

            // -----------------------------
            // 5) Attributes
            // -----------------------------
            attributes: Array.from(document.querySelectorAll(".attr-row")).map(row => ({
                id: row.dataset.id || null,
                key: row.querySelector(".attr-key")?.value,
                type: row.querySelector(".attr-type")?.value,
                value: row.querySelector(".attr-value")?.value
            }))
        };

        console.log("📦 Final Payload:", payload);

        // ============================================================
        // إرسال الطلب إلى API update-full
        // ============================================================

        try {
            const res = await fetch(`/items/api/update-full/${this.itemId}`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(payload)
            });

            const data = await res.json();

            if (data.ok) {
                UIE.toast.success("تم تحديث بيانات الصنف");
                this.overlay.remove();
                document.body.classList.remove("modal-open");
                location.reload();
            } else {
                UIE.toast.error("فشل تحديث الصنف");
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
    if (e.detail.entity === "item") {
        ItemEditInit.save();
    }
});