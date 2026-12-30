const WarehouseModal = {

    /* ============================
       فتح مودال إضافة مستودع
    ============================= */
    async openAdd() {
        const toggle = document.getElementById("sidebarToggle");
        if (toggle) toggle.style.display = "none";

        const html = await fetch("/warehouses/add").then(r => r.text());

        UIEModal.open({
            title: "إضافة مستودع",
            size: "md",
            body: html,
            footer: []
        });
    },

    /* ============================
       فتح مودال تعديل مستودع
    ============================= */
    async openEdit(id) {
        const toggle = document.getElementById("sidebarToggle");
        if (toggle) toggle.style.display = "none";

        const html = await fetch(`/warehouses/edit/${id}`).then(r => r.text());

        UIEModal.open({
            title: "تعديل مستودع",
            size: "md",
            body: html,
            footer: []
        });
    },

    /* ============================
       فتح مودال عرض مستودع
    ============================= */
    async openProfile(id) {
        const toggle = document.getElementById("sidebarToggle");
        if (toggle) toggle.style.display = "none";

        const html = await fetch(`/warehouses/${id}`).then(r => r.text());

        UIEModal.open({
            title: "بيانات المستودع",
            size: "lg",
            body: html,
            footer: []
        });

        // تحميل الأصناف داخل المستودع
        this.loadWarehouseItems(id);
    },

    /* ============================
       تحميل أصناف المستودع
    ============================= */
    async loadWarehouseItems(id) {
        const loadingEl = document.getElementById("warehouse-items-loading");
        const emptyEl   = document.getElementById("warehouse-items-empty");
        const listEl    = document.getElementById("warehouse-items-list");

        if (!loadingEl || !emptyEl || !listEl) return;

        // إظهار حالة التحميل
        loadingEl.style.display = "block";
        emptyEl.style.display = "none";
        listEl.innerHTML = "";

        let res;
        try {
            res = await fetch(`/api/warehouses/${id}/items`);
        } catch (e) {
            loadingEl.innerText = "تعذّر تحميل الأصناف.";
            return;
        }

        const data = await res.json();

        // إذا لا يوجد أصناف
        if (!data || !data.items || data.items.length === 0) {
            loadingEl.style.display = "none";
            emptyEl.style.display = "block";
            return;
        }

        // إخفاء التحميل
        loadingEl.style.display = "none";

        // بناء الأسطر
        data.items.forEach(item => {
            const row = document.createElement("div");
            row.className = "warehouse-item-row";

            row.innerHTML = `
                <div class="item-line-1">
                    📦 ${item.name} (${item.code})
                </div>

                <div class="item-line-2">
                    <span>الكمية: ${item.qty}</span>
                    <span class="last-move">آخر حركة: ${item.last_movement || "-"}</span>
                </div>

                <hr class="item-divider">
            `;

            listEl.appendChild(row);
        });
    },

    /* ============================
       إرسال نموذج (إضافة / تعديل)
    ============================= */
    async submitForm(formElement) {
        const formData = new FormData(formElement);

        let res;
        try {
            res = await fetch(formElement.action, {
                method: formElement.method,
                body: formData
            });
        } catch (e) {
            UIEToast.error("تعذّر الاتصال بالخادم");
            return;
        }

        try {
            const data = await res.json();

            if (data.success) {
                UIEModal.close();
                UIEToast.success("تم حفظ المستودع بنجاح");
                setTimeout(() => loadWarehouses(), 400);
            } else {
                UIEToast.error(data.message || "حدث خطأ غير متوقع");
            }

        } catch (e) {
            UIEModal.close();
            UIEToast.success("تم حفظ المستودع بنجاح");
            setTimeout(() => loadWarehouses(), 400);
        }
    },

    /* ============================
       أرشفة مستودع
    ============================= */
    async archive(id) {
        if (!(window.UIE && window.UIE.confirm ? await window.UIE.confirm({ message: "هل أنت متأكد من أرشفة هذا المستودع؟", danger: true }) : window.confirm("هل أنت متأكد من أرشفة هذا المستودع؟"))) return;

        let res;
        try {
            res = await fetch(`/warehouses/archive/${id}`, {
                method: "POST"
            });
        } catch (e) {
            UIEToast.error("تعذّر الاتصال بالخادم");
            return;
        }

        const data = await res.json();

        if (data.success) {
            UIEToast.success("تمت أرشفة المستودع بنجاح");
            loadWarehouses();
        } else {
            UIEToast.error(data.message || "حدث خطأ غير متوقع");
        }
    },

    /* ============================
       استعادة مستودع
    ============================= */
    async restore(id) {
        if (!(window.UIE && window.UIE.confirm ? await window.UIE.confirm({ message: "هل تريد استعادة هذا المستودع؟", danger: false }) : window.confirm("هل تريد استعادة هذا المستودع؟"))) return;

        let res;
        try {
            res = await fetch(`/warehouses/restore/${id}`, {
                method: "POST"
            });
        } catch (e) {
            UIEToast.error("تعذّر الاتصال بالخادم");
            return;
        }

        const data = await res.json();

        if (data.success) {
            UIEToast.success("تمت استعادة المستودع بنجاح");
            loadWarehouses();
        } else {
            UIEToast.error(data.message || "حدث خطأ غير متوقع");
        }
    }
};

window.WarehouseModal = WarehouseModal;