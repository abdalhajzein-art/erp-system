/* ---------------------------------------------------------
   WIZARD LOGIC — Footer Buttons
--------------------------------------------------------- */
window.POAddWizard = {

    current: 1,
    total: 4,

    init() {
        this.showStep(1);

        document.getElementById("wizard_next").onclick = () => this.next();
        document.getElementById("wizard_prev").onclick = () => this.prev();
        document.getElementById("wizard_finish").onclick = () => POAddModal.save();
    },

    showStep(n) {
        this.current = n;

        document.querySelectorAll(".wizard-step").forEach(s => {
            s.classList.toggle("active", s.dataset.step == n);
        });

        document.querySelectorAll(".po-step").forEach(s => {
            s.classList.toggle("active", s.dataset.step == n);
        });

        document.getElementById("wizard_prev").style.visibility = (n === 1) ? "hidden" : "visible";
        document.getElementById("wizard_next").classList.toggle("hidden", n === this.total);
        document.getElementById("wizard_finish").classList.toggle("hidden", n !== this.total);
    },

    next() {
        if (!this.validateCurrentStep()) return;
        if (this.current < this.total) this.showStep(this.current + 1);
    },

    prev() {
        if (this.current > 1) this.showStep(this.current - 1);
    },

    validateCurrentStep() {
        if (this.current === 1 &&
            (!POAddModal.state.supplier?.id || !POAddModal.state.warehouse?.id)) {
            UIE.toast.warning("اختر المورد والمستودع قبل المتابعة");
            return false;
        }

        if (this.current === 2) {
            const rate = Number(document.getElementById("po_exchange_rate")?.value);
            const discount = Number(document.getElementById("po_discount")?.value);
            const tax = Number(document.getElementById("po_tax_rate")?.value);
            const orderDate = document.getElementById("po_order_date")?.value;
            const expectedDate = document.getElementById("po_expected_date")?.value;
            if (!Number.isFinite(rate) || rate <= 0 || !Number.isFinite(discount) || discount < 0 ||
                !Number.isFinite(tax) || tax < 0 || (expectedDate && orderDate && expectedDate < orderDate)) {
                UIE.toast.warning("تحقق من سعر الصرف والخصم والضريبة وتواريخ الطلب");
                return false;
            }
        }

        if (this.current === 3) {
            const rows = [...document.querySelectorAll("#po_items_table tr")];
            if (!rows.length || rows.some(row => {
                const quantity = Number(row.querySelector(".qty")?.value);
                const price = Number(row.querySelector(".price")?.value);
                return !Number.isFinite(quantity) || quantity <= 0 || !Number.isFinite(price) || price < 0;
            })) {
                UIE.toast.warning("أضف صنفًا واحدًا على الأقل وتحقق من الكمية والسعر");
                return false;
            }
        }

        return true;
    }
};



/* ---------------------------------------------------------
   PO ADD / EDIT MODAL — FINAL CLEAN VERSION
--------------------------------------------------------- */
window.POAddModal = {

    mode: "add",
    editId: null,

    state: {
        supplier: null,
        warehouse: null,

        order_date: new Date().toISOString().slice(0, 10),
        expected_date: "",
        po_type: "STANDARD",
        payment_terms: "CASH",

        currency: "SYP",
        exchange_rate: 1,
        discount: 0,
        tax_rate: 15,

        notes: "",
        internal_notes: "",

        items: [],
        totals: {
            subtotal: 0,
            tax: 0,
            grand_total: 0,
            base_total: 0
        }
    },

    /* ---------------------------------------------------------
       OPEN (ADD / EDIT)
    --------------------------------------------------------- */
    open(id = null, mode = "add") {

        const tpl = document.getElementById("po_add_modal_template");
        if (!tpl) {
            UIE.toast.error("خطأ: قالب المودال غير موجود");
            return;
        }

        this.mode = mode;
        this.editId = id;

        UIEModal.open({
            title: (mode === "add") ? "إنشاء أمر شراء" : `تعديل أمر شراء #${id}`,
            size: "xl",
            cls: "po-add-modal",
            body: tpl.innerHTML,

            actions: `
                <button class="uie-btn secondary" id="wizard_prev">السابق</button>
                <button class="uie-btn primary" id="wizard_next">التالي</button>
                <button class="uie-btn accent hidden" id="wizard_finish">${mode === "add" ? "إنشاء" : "حفظ التعديلات"}</button>
            `,

            onOpen: async () => {

                this.resetState();

                if (mode === "edit") {
                    if (!(await this.loadExistingData(id))) {
                        UIEModal.close();
                        return;
                    }
                }

                this.init();

                setTimeout(() => POAddWizard.init(), 0);
            }
        });
    },

    /* ---------------------------------------------------------
       RESET STATE
    --------------------------------------------------------- */
    resetState() {
        this.state = {
            supplier: null,
            warehouse: null,

            order_date: new Date().toISOString().slice(0, 10),
            expected_date: "",
            po_type: "STANDARD",
            payment_terms: "CASH",

            currency: "SYP",
            exchange_rate: 1,
            discount: 0,
            tax_rate: 15,

            notes: "",
            internal_notes: "",

            items: [],
            totals: {
                subtotal: 0,
                tax: 0,
                grand_total: 0,
                base_total: 0
            }
        };
    },
/* ---------------------------------------------------------
       OPEN ITEM SELECTOR (NEW)
    --------------------------------------------------------- */
    openItemSelector() {
        ItemsModal.openNew({
            onSave: (item) => {

                if (!item || !item.id || isNaN(item.id)) {
                    UIE.toast.error("خطأ في بيانات الصنف المختار (item_id مفقود)");
                    return;
                }

                this.addItem(item.id, item.name, item.price);
            }
        });
    },
    /* ---------------------------------------------------------
       LOAD EXISTING DATA (EDIT MODE)
    --------------------------------------------------------- */
    async loadExistingData(id) {
        try {
            const res = await fetch(`/api/purchase-orders/${id}/full`);
            const data = await res.json();
            if (!res.ok || !data.ok || !data.order) {
                UIE.toast.error("تعذر تحميل بيانات أمر الشراء");
                return false;
            }
            this.fill({
                ...data.order,
                supplier_id: data.order.supplier?.id,
                supplier_name: data.order.supplier?.name,
                warehouse_id: data.order.warehouse?.id,
                warehouse_name: data.order.warehouse?.name,
                date: data.order.order_date,
                items: data.items || []
            });
            return true;
        } catch (error) {
            console.error("Purchase order edit load failed:", error);
            UIE.toast.error("تعذر الاتصال بالخادم لتحميل أمر الشراء");
            return false;
        }
    },

    /* ---------------------------------------------------------
       FILL FORM WITH EXISTING DATA
    --------------------------------------------------------- */
    fill(o) {

        this.state.status = (o.status || "").toUpperCase();
        this.state.supplier = { id: o.supplier_id, name: o.supplier_name };
        document.querySelector("#po_supplier").value = o.supplier_name;

        this.state.warehouse = { id: o.warehouse_id, name: o.warehouse_name };
        document.querySelector("#po_warehouse").value = o.warehouse_name;

        this.state.order_date = o.date;
        this.state.expected_date = o.expected_date || "";
        this.state.po_type = o.po_type;
        this.state.payment_terms = o.payment_terms;

        this.state.currency = o.currency;
        this.state.exchange_rate = o.exchange_rate;
        this.state.discount = o.discount;
        this.state.tax_rate = o.tax_rate;

        this.state.notes = o.notes || "";
        this.state.internal_notes = o.internal_notes || "";

        this.state.items = (o.items || []).map(it => ({
            row_id: it.row_id || it.id,
            item_id: it.item_id,
            name: it.name,
            qty: it.qty ?? it.quantity,
            price: it.price ?? it.unit_price,
            discount: it.discount || 0,
            tax_rate: it.tax_rate || 0,
            unit: it.unit,
            description: it.description
        }));
    },

    /* ---------------------------------------------------------
       INIT
    --------------------------------------------------------- */
    init() {

        // Supplier
        document.getElementById("po_supplier").addEventListener("click", () => {
            SupplierSelectModal.open((s) => {
                this.state.supplier = s;
                document.getElementById("po_supplier").value = s.name;
            });
        });

        // Warehouse
        document.getElementById("po_warehouse").addEventListener("click", () => {
            WarehouseSelectModal.open((w) => {
                this.state.warehouse = w;
                document.getElementById("po_warehouse").value = w.name;
            });
        });

        // Fill fields if edit
        if (this.mode === "edit") {
            document.getElementById("po_supplier").value = this.state.supplier.name;
            document.getElementById("po_warehouse").value = this.state.warehouse.name;
        }

        // Dates
        document.getElementById("po_order_date").value = this.state.order_date;
        document.getElementById("po_order_date").addEventListener("change", e => {
            this.state.order_date = e.target.value;
        });

        document.getElementById("po_expected_date").value = this.state.expected_date;
        document.getElementById("po_expected_date").addEventListener("change", e => {
            this.state.expected_date = e.target.value;
        });

        // Type
        document.getElementById("po_type").value = this.state.po_type;
        document.getElementById("po_type").addEventListener("change", e => {
            this.state.po_type = e.target.value;
        });

        // Payment terms
        document.getElementById("po_payment_terms").value = this.state.payment_terms;
        document.getElementById("po_payment_terms").addEventListener("change", e => {
            this.state.payment_terms = e.target.value;
        });

        // Currency
        document.getElementById("po_currency").value = this.state.currency;
        document.getElementById("po_currency").addEventListener("change", e => {
            this.state.currency = e.target.value;
            this.updateTotals();
        });

        // Exchange rate
        document.getElementById("po_exchange_rate").value = this.state.exchange_rate;
        document.getElementById("po_exchange_rate").addEventListener("input", e => {
            this.state.exchange_rate = Number(e.target.value);
            this.updateTotals();
        });

        // Discount
        document.getElementById("po_discount").value = this.state.discount;
        document.getElementById("po_discount").addEventListener("input", e => {
            this.state.discount = Number(e.target.value);
            this.updateTotals();
        });

        // Tax rate
        document.getElementById("po_tax_rate").value = this.state.tax_rate;
        document.getElementById("po_tax_rate").addEventListener("input", e => {
            this.state.tax_rate = Number(e.target.value);
            this.updateTotals();
        });

        // Notes
        document.getElementById("po_notes").value = this.state.notes;
        document.getElementById("po_notes").addEventListener("input", e => {
            this.state.notes = e.target.value;
        });

        document.getElementById("po_internal_notes").value = this.state.internal_notes;
        document.getElementById("po_internal_notes").addEventListener("input", e => {
            this.state.internal_notes = e.target.value;
        });

        // Items search
        document.getElementById("po_item_search").addEventListener("input", (e) => {
            this.searchItems(e.target.value);
        });

        // Items table events (delegation)
        document.getElementById("po_items_table").addEventListener("input", (e) => {
            if (e.target.matches("[data-field]")) {
                const row = e.target.closest("tr");
                const index = Number(row.dataset.index);
                const field = e.target.dataset.field;
                this.updateItem(index, field, e.target.value);
            }
        });

        document.getElementById("po_items_table").addEventListener("click", (e) => {
            if (e.target.matches(".po-remove-item")) {
                const index = Number(e.target.closest("tr").dataset.index);
                this.removeItem(index);
            }
        });

        this.renderItemsTable();
        this.updateTotals();
    },

    /* ---------------------------------------------------------
       SEARCH ITEMS — SMART MODE
    --------------------------------------------------------- */
    async searchItems(q) {
        const box = document.getElementById("po_item_results");

        // زر الإضافة الذكي
        let addBtn = document.getElementById("po_add_new_item_btn");
        if (!addBtn) {
            addBtn = document.createElement("button");
            addBtn.id = "po_add_new_item_btn";
            addBtn.className = "uie-btn accent";
            addBtn.style.marginRight = "10px";
            addBtn.style.display = "none";
            addBtn.textContent = "➕ إنشاء صنف جديد";
            addBtn.onclick = () => this.openItemSelector();
            document.getElementById("po_item_search").parentElement.appendChild(addBtn);
        }

        if (!q || q.trim().length < 2) {
            box.innerHTML = "";
            addBtn.style.display = "none";
            return;
        }

        const res = await fetch(`/items/api/autocomplete?q=${encodeURIComponent(q)}`);
        const data = await res.json();

        if (!data.ok || !data.items || data.items.length === 0) {
            box.innerHTML = `<div class="empty-state">لا يوجد نتائج</div>`;
            addBtn.style.display = "inline-block";
            return;
        }

        addBtn.style.display = "none";

        box.innerHTML = data.items.map(i => `
            <div class="po-search-row" data-id="${i.id}" data-name="${i.name}" data-price="${i.price}">
                ${i.name} — ${i.price}
            </div>
        `).join("");

        box.querySelectorAll(".po-search-row").forEach(row => {
            row.addEventListener("click", () => {
                const id = Number(row.dataset.id);
                const price = Number(row.dataset.price);

                this.addItem(id, row.dataset.name, price);
                box.innerHTML = "";
            });
        });
    },

    /* ---------------------------------------------------------
                    ITEMS — FINAL CLEAN & SAFE VERSION
    --------------------------------------------------------- */
    addItem(id, name, price) {

        if (!id || isNaN(id)) {
            UIE.toast.error("لا يمكن إضافة صنف بدون رقم item_id");
            return;
        }

        this.state.items.push({
            row_id: null,
            item_id: Number(id),
            name,
            qty: 1,
            price,
            discount: 0,
            tax_rate: this.state.tax_rate,
            unit: null,
            description: name
        });

        this.renderItemsTable();
        this.updateTotals();
    },

    updateItem(i, field, value) {

        if (field === "item_id") return;

        const numericFields = ["qty", "price", "discount", "tax_rate"];

        if (numericFields.includes(field)) {
            this.state.items[i][field] = Number(value);
        } else {
            this.state.items[i][field] = value;
        }

        this.renderItemsTable();
        this.updateTotals();
    },

    removeItem(i) {
        this.state.items.splice(i, 1);
        this.renderItemsTable();
        this.updateTotals();
    },

    renderItemsTable() {
        const tbody = document.getElementById("po_items_table");
        const empty = document.getElementById("po_items_empty");

        if (this.state.items.length === 0) {
            tbody.innerHTML = "";
            empty.style.display = "block";
            return;
        }

        empty.style.display = "none";

        tbody.innerHTML = this.state.items.map((it, i) => `
            <tr 
                data-index="${i}"
                data-row-id="${it.row_id ?? ''}"
                data-item-id="${it.item_id ?? ''}"
            >
                <td>${it.name}</td>
                <td><input class="uie-input qty" data-field="qty" value="${it.qty}"></td>
                <td><input class="uie-input price" data-field="price" value="${it.price}"></td>
                <td><input class="uie-input discount" data-field="discount" value="${it.discount}"></td>
                <td><input class="uie-input tax" data-field="tax_rate" value="${it.tax_rate}"></td>
                <td>${this.calcLineTotal(it)}</td>
                <td><button class="po-remove-item"><span class="uie-icon uie-icon-sm" data-icon="trash"></span></button></td>
            </tr>
        `).join("");
    },

    calcLineTotal(it) {
        const sub = (it.qty * it.price) - it.discount;
        const tax = (sub * it.tax_rate) / 100;
        return (sub + tax).toFixed(2);
    },

    /* ---------------------------------------------------------
                    TOTALS
    --------------------------------------------------------- */
    updateTotals() {
        let subtotal = 0;
        let tax = 0;

        this.state.items.forEach(it => {
            const sub = (it.qty * it.price) - it.discount;
            const t = (sub * it.tax_rate) / 100;
            subtotal += sub;
            tax += t;
        });

        const grand = subtotal + tax - this.state.discount;
        const base = grand * this.state.exchange_rate;

        this.state.totals = {
            subtotal,
            tax,
            grand_total: grand,
            base_total: base
        };

        document.getElementById("po_total_sub").value = subtotal.toFixed(2);
        document.getElementById("po_total_tax").value = tax.toFixed(2);
        document.getElementById("po_total_grand").value = grand.toFixed(2);
        document.getElementById("po_total_base").value = base.toFixed(2);
    },

    /* ---------------------------------------------------------
                        SAVE (ADD / EDIT)
    --------------------------------------------------------- */
    async save() {
        if (this.saving) return;

        if (this.mode === "edit" && this.state.status !== "DRAFT") {
            UIE.toast.error("لا يمكن تعديل أمر شراء إلا في حالة المسودة");
            return;
        }

        if (!this.state.supplier?.id) {
            UIE.toast.error("اختر المورد أولًا");
            POAddWizard.showStep(1);
            return;
        }

        if (!this.state.warehouse?.id) {
            UIE.toast.error("اختر المستودع أولًا");
            POAddWizard.showStep(1);
            return;
        }

        const rows = document.querySelectorAll("#po_items_table tr");
        const itemsPayload = [];

        if (rows.length === 0) {
            UIE.toast.error("أضف صنفًا واحدًا على الأقل");
            POAddWizard.showStep(3);
            return;
        }

        for (const row of rows) {

            const item_id = row.dataset.itemId ? Number(row.dataset.itemId) : null;
            const row_id  = row.dataset.rowId ? Number(row.dataset.rowId) : null;

            if (!item_id) {
                UIE.toast.error("هناك صنف بدون item_id — لا يمكن الحفظ");
                return;
            }

            itemsPayload.push({
                row_id,
                item_id,
                description: row.querySelector(".desc")?.value || "",
                quantity: Number(row.querySelector(".qty")?.value || 0),
                unit_price: Number(row.querySelector(".price")?.value || 0),
                discount: Number(row.querySelector(".discount")?.value || 0),
                tax_rate: Number(row.querySelector(".tax")?.value || 0),
            });
        }

        const payload = {
            order: {
                supplier_id: this.state.supplier.id,
                warehouse_id: this.state.warehouse.id,
                order_date: this.state.order_date,
                expected_date: this.state.expected_date || this.state.order_date,
                po_type: this.state.po_type,
                currency: this.state.currency,
                exchange_rate: this.state.exchange_rate,
                discount: this.state.discount,
                tax_rate: this.state.tax_rate,
                payment_terms: this.state.payment_terms,
                notes: this.state.notes,
                internal_notes: this.state.internal_notes,
            },
            items: itemsPayload
        };

        console.log("PAYLOAD SENT TO BACKEND:", payload);

        // ✔ النسخة المصححة — بدون تكرار تعريف url
        let url = "/api/purchase-orders";
        let method = "POST";

        if (this.mode === "edit") {
            url = `/api/purchase-orders/${this.editId}`;
            method = "PUT";
        }
        
        this.saving = true;
        try {
            const res = await fetch(url, {
                method,
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(payload)
            });
            const data = await res.json();

            if (!res.ok || !data.ok) {
                UIE.toast.error(data.msg || "حدث خطأ أثناء حفظ أمر الشراء");
                return;
            }

            UIE.toast.success("تم حفظ أمر الشراء بنجاح");
            UIEModal.close();
            if (window.POListing?.loadList) POListing.loadList();
            if (window.PurchaseOrdersTable) PurchaseOrdersTable.reload();
        } catch (error) {
            console.error("Purchase order save failed:", error);
            UIE.toast.error("تعذر الاتصال بالخادم لحفظ أمر الشراء");
        } finally {
            this.saving = false;
        }
    }
};