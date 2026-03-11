// ============================================================
//   Purchase Order Edit Modal — نفس تجربة الإضافة 100%
//   يعمل داخل UIGlobalEdit
// ============================================================

window.POEditModal = {

    orderId: null,
    overlay: null,
    items: [],

    // --------------------------------------------------------
    // INIT
    // --------------------------------------------------------
    init(orderId, overlay) {
        this.orderId = orderId;
        this.overlay = overlay;

        this.loadExistingItems();
        this.bindExistingItemEvents();
        this.bindAddItemEvents();
        this.updateSummary();
    },

    // --------------------------------------------------------
    // قراءة الأصناف الموجودة من الـ DOM
    // --------------------------------------------------------
    loadExistingItems() {
        this.items = [];

        const rows = document.querySelectorAll(".po-item-row");

        rows.forEach(row => {
            const rowId = row.dataset.itemId;

            const qty = parseFloat(row.querySelector(".po-qty").value || 0);
            const price = parseFloat(row.querySelector(".po-price").value || 0);
            const discount = parseFloat(row.querySelector(".po-discount").value || 0);
            const unit = row.querySelector(".po-unit").value.trim();
            const taxRate = parseFloat(row.querySelector(".po-tax-rate").value || 0);
            const desc = row.querySelector(".po-desc").value.trim();

            const subtotal = Math.max(qty * price - discount, 0);
            const tax = subtotal * (taxRate / 100);
            const total = subtotal + tax;

            this.items.push({
                row_id: rowId,   // مهم للتمييز بين موجود وجديد
                qty,
                price,
                discount,
                unit,
                taxRate,
                desc,
                total
            });
        });
    },

    // --------------------------------------------------------
    // ربط أحداث الأصناف الموجودة
    // --------------------------------------------------------
    bindExistingItemEvents() {
        const rows = document.querySelectorAll(".po-item-row");

        rows.forEach((row, index) => {
            // حذف صنف
            row.querySelector(".remove-item-btn").addEventListener("click", () => {
                row.remove();
                this.items.splice(index, 1);
                this.updateSummary();
            });

            // تحديث القيم
            row.querySelectorAll("input").forEach(input => {
                input.addEventListener("input", () => {
                    this.loadExistingItems();
                    this.updateSummary();
                });
            });
        });
    },

    // --------------------------------------------------------
    // إضافة صنف جديد
    // --------------------------------------------------------
    bindAddItemEvents() {
        const btn = document.getElementById("add_item_btn");
        if (!btn) return;

        btn.addEventListener("click", () => this.addNewItem());
    },

    addNewItem() {
        const name = document.getElementById("new_item_name").value.trim();
        const unit = document.getElementById("new_item_unit").value.trim();
        const qty = parseFloat(document.getElementById("new_item_qty").value || 0);
        const price = parseFloat(document.getElementById("new_item_price").value || 0);
        const discount = parseFloat(document.getElementById("new_item_discount").value || 0);
        const taxRate = parseFloat(document.getElementById("new_item_tax_rate").value || 0);
        const desc = document.getElementById("new_item_desc").value.trim();

        if (!name || qty <= 0) {
            UIE.toast.error("أدخل بيانات صحيحة للصنف");
            return;
        }

        const subtotal = Math.max(qty * price - discount, 0);
        const tax = subtotal * (taxRate / 100);
        const total = subtotal + tax;

        // إضافة للـ items array
        this.items.push({
            row_id: null, // جديد
            qty,
            price,
            discount,
            unit,
            taxRate,
            desc: desc || name,
            total
        });

        // رسم الصنف في DOM
        this.renderNewItemRow({
            qty,
            price,
            discount,
            unit,
            taxRate,
            desc: desc || name
        });

        this.clearNewItemInputs();
        this.updateSummary();
    },

    renderNewItemRow(item) {
        const container = document.getElementById("po_items_container");

        const div = document.createElement("div");
        div.className = "po-item-row";
        div.dataset.itemId = "";

        div.innerHTML = `
            <button type="button" class="remove-item-btn">×</button>

            <div class="po-item-col" style="flex:2;">
                <label>الصنف</label>
                <input type="text" class="uie-input" value="${item.desc}" disabled>
            </div>

            <div class="po-item-col">
                <label>الكمية</label>
                <input type="number" class="uie-input po-qty" value="${item.qty}" step="0.01">
            </div>

            <div class="po-item-col">
                <label>سعر الوحدة</label>
                <input type="number" class="uie-input po-price" value="${item.price}" step="0.01">
            </div>

            <div class="po-item-col">
                <label>خصم</label>
                <input type="number" class="uie-input po-discount" value="${item.discount}" step="0.01">
            </div>

            <div class="po-item-col">
                <label>الوحدة</label>
                <input type="text" class="uie-input po-unit" value="${item.unit}">
            </div>

            <div class="po-item-col">
                <label>ضريبة (%)</label>
                <input type="number" class="uie-input po-tax-rate" value="${item.taxRate}" step="0.01">
            </div>

            <div class="po-item-col" style="flex:2;">
                <label>الوصف</label>
                <input type="text" class="uie-input po-desc" value="${item.desc}">
            </div>
        `;

        container.appendChild(div);

        // ربط الأحداث
        div.querySelector(".remove-item-btn").addEventListener("click", () => {
            div.remove();
            this.loadExistingItems();
            this.updateSummary();
        });

        div.querySelectorAll("input").forEach(input => {
            input.addEventListener("input", () => {
                this.loadExistingItems();
                this.updateSummary();
            });
        });
    },

    clearNewItemInputs() {
        document.getElementById("new_item_name").value = "";
        document.getElementById("new_item_unit").value = "";
        document.getElementById("new_item_qty").value = "1";
        document.getElementById("new_item_price").value = "0";
        document.getElementById("new_item_discount").value = "0";
        document.getElementById("new_item_tax_rate").value = "0";
        document.getElementById("new_item_desc").value = "";
    },

    // --------------------------------------------------------
    // حساب الإجماليات
    // --------------------------------------------------------
    updateSummary() {
        let total = 0;
        let discountSum = 0;
        let taxSum = 0;

        this.items.forEach(i => {
            const subtotal = Math.max(i.qty * i.price - i.discount, 0);
            const tax = subtotal * (i.taxRate / 100);
            const rowTotal = subtotal + tax;

            total += subtotal;
            discountSum += i.discount;
            taxSum += tax;
        });

        const grand = total + taxSum;

        document.getElementById("sum_total").textContent = total.toFixed(2);
        document.getElementById("sum_discount").textContent = discountSum.toFixed(2);
        document.getElementById("sum_tax").textContent = taxSum.toFixed(2);
        document.getElementById("sum_grand").textContent = grand.toFixed(2);
    },

    // --------------------------------------------------------
    // حفظ التعديلات
    // --------------------------------------------------------
    async save() {
        this.loadExistingItems();

        const payload = {
            order: {
                supplier_id: document.getElementById("supplier_id").value,
                warehouse_id: document.getElementById("warehouse_id").value,
                order_date: document.getElementById("order_date").value,
                expected_date: document.getElementById("expected_date").value,
                po_type: document.getElementById("po_type").value,
                currency: document.getElementById("currency").value,
                exchange_rate: document.getElementById("exchange_rate").value,
                status: document.getElementById("status").value,
                discount: document.getElementById("overall_discount").value,
                tax_rate: document.getElementById("overall_tax_rate").value,
                notes: document.getElementById("notes").value,
                internal_notes: document.getElementById("internal_notes").value
            },

            items: this.items.map(i => ({
                item_id: i.row_id,   // موجود؟ → تحديث. جديد؟ → إضافة.
                quantity: i.qty,
                unit_price: i.price,
                discount: i.discount,
                unit: i.unit,
                tax_rate: i.taxRate,
                description: i.desc
            }))
        };

        try {
            const res = await fetch(`/purchase-orders/api/update_full/${this.orderId}`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(payload)
            });

            const data = await res.json();

            if (data.ok) {
                UIE.toast.success("تم تحديث أمر الشراء");
                if (this.overlay) this.overlay.remove();
                document.body.classList.remove("modal-open");
                location.reload();
            } else {
                UIE.toast.error("فشل تحديث أمر الشراء");
            }
        } catch (err) {
            console.error(err);
            UIE.toast.error("خطأ في الاتصال بالسيرفر");
        }
    }
};
document.addEventListener("UIGlobalSave", (e) => {
    if (e.detail.entity === "po") {
        POEditModal.save();
    }
});