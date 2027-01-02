/* ---------------------------------------------------------
   WIZARD LOGIC — Footer Buttons (SALES)
--------------------------------------------------------- */
window.SOAddWizard = {

    current: 1,
    total: 4,

    init() {
        this.showStep(1);

        document.getElementById("wizard_next").onclick = () => this.next();
        document.getElementById("wizard_prev").onclick = () => this.prev();
        document.getElementById("wizard_finish").onclick = () => SOAddModal.save();
    },

    showStep(n) {
        this.current = n;

        document.querySelectorAll(".wizard-step").forEach(s => {
            s.classList.toggle("active", s.dataset.step == n);
        });

        document.querySelectorAll(".so-step").forEach(s => {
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
            (!SOAddModal.state.customer?.id || !SOAddModal.state.warehouse?.id)) {
            UIE.toast.warning("اختر العميل والمستودع قبل المتابعة");
            return false;
        }

        if (this.current === 2) {
            const rate = Number(document.getElementById("so_exchange_rate")?.value);
            const discount = Number(document.getElementById("so_discount")?.value);
            const tax = Number(document.getElementById("so_tax_rate")?.value);
            const orderDate = document.getElementById("so_order_date")?.value;
            const expectedDate = document.getElementById("so_expected_date")?.value;
            if (!Number.isFinite(rate) || rate <= 0 || !Number.isFinite(discount) || discount < 0 ||
                !Number.isFinite(tax) || tax < 0 || (expectedDate && orderDate && expectedDate < orderDate)) {
                UIE.toast.warning("تحقق من سعر الصرف والخصم والضريبة وتواريخ الطلب");
                return false;
            }
        }

        if (this.current === 3) {
            const rows = [...document.querySelectorAll("#so_items_table tr")];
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
   SO ADD / EDIT MODAL — FINAL + DYNAMIC OPS
--------------------------------------------------------- */
window.SOAddModal = {

    mode: "add",
    editId: null,

    state: {
        customer: null,
        warehouse: null,

        order_date: new Date().toISOString().slice(0, 10),
        expected_date: "",
        so_type: "STANDARD",
        payment_terms: "CASH",

        currency: "SYP",
        exchange_rate: 1,
        discount: 0,
        tax_rate: 15,

        notes: "",
        internal_notes: "",

        // 🔥 الحقول التشغيلية الديناميكية القادمة من KG / DNA
        dynamic_ops: {},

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

        const tpl = document.getElementById("so_add_modal_template");
        if (!tpl) {
            UIE.toast.error("خطأ: قالب المودال غير موجود");
            return;
        }

        this.mode = mode;
        this.editId = id;

        UIEModal.open({
            title: (mode === "add") ? "إنشاء أمر بيع" : `تعديل أمر بيع #${id}`,
            size: "xl",
            cls: "so-add-modal",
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

                // مبدئياً: تفريغ بلوك العمليات الديناميكية
                this.renderDynamicOperations([]);

                setTimeout(() => SOAddWizard.init(), 0);
            }
        });
    },

    /* ---------------------------------------------------------
       RESET STATE
    --------------------------------------------------------- */
    resetState() {
        this.state = {
            customer: null,
            warehouse: null,

            order_date: new Date().toISOString().slice(0, 10),
            expected_date: "",
            so_type: "STANDARD",
            payment_terms: "CASH",

            currency: "SYP",
            exchange_rate: 1,
            discount: 0,
            tax_rate: 15,

            notes: "",
            internal_notes: "",

            dynamic_ops: {},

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
       LOAD EXISTING DATA (EDIT MODE)
    --------------------------------------------------------- */
    async loadExistingData(id) {
        try {
            const res = await fetch(`/api/sales-orders/${id}/full`);
            const data = await res.json();
            if (!res.ok || !data.ok || !data.order) {
                UIE.toast.error("تعذر تحميل بيانات أمر البيع");
                return false;
            }
            this.fill({
                ...data.order,
                customer_id: data.order.customer?.id,
                customer_name: data.order.customer?.name,
                warehouse_id: data.order.warehouse?.id,
                warehouse_name: data.order.warehouse?.name,
                date: data.order.order_date,
                dynamic_ops: data.operations_profile,
                items: data.items || []
            });
            return true;
        } catch (error) {
            console.error("Sales order edit load failed:", error);
            UIE.toast.error("تعذر الاتصال بالخادم لتحميل أمر البيع");
            return false;
        }
    },

    /* ---------------------------------------------------------
       FILL FORM WITH EXISTING DATA
    --------------------------------------------------------- */
    fill(o) {

        this.state.status = (o.status || "").toUpperCase();
        this.state.customer = { id: o.customer_id, name: o.customer_name };
        document.querySelector("#so_customer").value = o.customer_name;

        this.state.warehouse = { id: o.warehouse_id, name: o.warehouse_name };
        document.querySelector("#so_warehouse").value = o.warehouse_name;

        this.state.order_date = o.date;
        this.state.expected_date = o.expected_date || "";
        this.state.so_type = o.so_type;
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

        // لو رجعت بيانات تشغيلية من الـ backend
        if (o.dynamic_ops && typeof o.dynamic_ops === "object") {
            this.state.dynamic_ops = { ...o.dynamic_ops };
        }
    },

    /* ---------------------------------------------------------
       INIT
    --------------------------------------------------------- */
    init() {

        /* -------------------------
           CUSTOMER AUTOCOMPLETE
        ------------------------- */
        const customerInput = document.getElementById("so_customer");

        customerInput.addEventListener("input", async (e) => {
            const q = e.target.value.trim();
            const box = document.getElementById("so_customer_results");

            if (q.length < 2) {
                box.innerHTML = "";
                return;
            }

            const res = await fetch(`/customers/api/search?q=${encodeURIComponent(q)}`);
            const data = await res.json();

            if (!data.ok || !data.items.length) {
                box.innerHTML = `<div class="empty-state">لا يوجد نتائج</div>`;
                return;
            }

            box.innerHTML = data.items.map(c => `
                <div class="so-search-row" data-id="${c.id}" data-name="${c.name}">
                    ${c.name}
                </div>
            `).join("");

            box.querySelectorAll(".so-search-row").forEach(row => {
                row.addEventListener("click", async () => {
                    this.state.customer = {
                        id: Number(row.dataset.id),
                        name: row.dataset.name
                    };
                    customerInput.value = row.dataset.name;
                    box.innerHTML = "";

                    // 🔥 عند اختيار العميل: تحميل الحقول التشغيلية الديناميكية
                    await this.loadDynamicOperations();
                });
            });
        });

        /* -------------------------
           WAREHOUSE SELECT
        ------------------------- */
        document.getElementById("so_warehouse").addEventListener("click", () => {
            WarehouseSelectModal.open((w) => {
                this.state.warehouse = w;
                document.getElementById("so_warehouse").value = w.name;
            });
        });

        /* -------------------------
           DATES
        ------------------------- */
        document.getElementById("so_order_date").value = this.state.order_date;
        document.getElementById("so_order_date").addEventListener("change", e => {
            this.state.order_date = e.target.value;
        });

        document.getElementById("so_expected_date").value = this.state.expected_date;
        document.getElementById("so_expected_date").addEventListener("change", e => {
            this.state.expected_date = e.target.value;
        });

        /* -------------------------
           TYPE
        ------------------------- */
        document.getElementById("so_type").value = this.state.so_type;
        document.getElementById("so_type").addEventListener("change", e => {
            this.state.so_type = e.target.value;
        });

        /* -------------------------
           PAYMENT TERMS
        ------------------------- */
        document.getElementById("so_payment_terms").value = this.state.payment_terms;
        document.getElementById("so_payment_terms").addEventListener("change", e => {
            this.state.payment_terms = e.target.value;
        });

        /* -------------------------
           CURRENCY + EXCHANGE
        ------------------------- */
        document.getElementById("so_currency").value = this.state.currency;
        document.getElementById("so_currency").addEventListener("change", e => {
            this.state.currency = e.target.value;
            this.updateTotals();
        });

        document.getElementById("so_exchange_rate").value = this.state.exchange_rate;
        document.getElementById("so_exchange_rate").addEventListener("input", e => {
            this.state.exchange_rate = Number(e.target.value);
            this.updateTotals();
        });

        /* -------------------------
           DISCOUNT + TAX
        ------------------------- */
        document.getElementById("so_discount").value = this.state.discount;
        document.getElementById("so_discount").addEventListener("input", e => {
            this.state.discount = Number(e.target.value);
            this.updateTotals();
        });

        document.getElementById("so_tax_rate").value = this.state.tax_rate;
        document.getElementById("so_tax_rate").addEventListener("input", e => {
            this.state.tax_rate = Number(e.target.value);
            this.updateTotals();
        });

        /* -------------------------
           NOTES
        ------------------------- */
        document.getElementById("so_notes").value = this.state.notes;
        document.getElementById("so_notes").addEventListener("input", e => {
            this.state.notes = e.target.value;
        });

        document.getElementById("so_internal_notes").value = this.state.internal_notes;
        document.getElementById("so_internal_notes").addEventListener("input", e => {
            this.state.internal_notes = e.target.value;
        });

        /* -------------------------
           ITEMS SEARCH
        ------------------------- */
        document.getElementById("so_item_search").addEventListener("input", (e) => {
            this.searchItems(e.target.value);
        });

        /* -------------------------
           ITEMS TABLE EVENTS
        ------------------------- */
        document.getElementById("so_items_table").addEventListener("input", (e) => {
            if (e.target.matches("[data-field]")) {
                const row = e.target.closest("tr");
                const index = Number(row.dataset.index);
                const field = e.target.dataset.field;
                this.updateItem(index, field, e.target.value);
            }
        });

        document.getElementById("so_items_table").addEventListener("click", (e) => {
            if (e.target.matches(".so-remove-item")) {
                const index = Number(e.target.closest("tr").dataset.index);
                this.removeItem(index);
            }
        });

        this.renderItemsTable();
        this.updateTotals();
    },

    /* ---------------------------------------------------------
       LOAD DYNAMIC OPERATIONS FIELDS
    --------------------------------------------------------- */
    async loadDynamicOperations() {
        if (!this.state.customer?.id) {
            this.renderDynamicOperations([]);
            return;
        }

        try {
            // 🔥 endpoint افتراضي — عدّله حسب الـ backend عندك
            const res = await fetch(`/full/customers/${this.state.customer.id}/operations-profile`);
            const data = await res.json();

            if (!data.ok || !Array.isArray(data.fields)) {
                this.renderDynamicOperations([]);
                return;
            }

            // حفظ القيم الافتراضية في state.dynamic_ops
            this.state.dynamic_ops = {};
            data.fields.forEach(f => {
                this.state.dynamic_ops[f.name] = f.default ?? "";
            });

            this.renderDynamicOperations(data.fields);

        } catch (e) {
            console.error("Failed to load dynamic operations:", e);
            this.renderDynamicOperations([]);
        }
    },

    /* ---------------------------------------------------------
       RENDER DYNAMIC OPERATIONS BLOCK
    --------------------------------------------------------- */
    renderDynamicOperations(fields) {
        const box = document.getElementById("so_dynamic_ops_block");
        if (!box) return;

        if (!fields || !fields.length) {
            box.innerHTML = `
                <div class="so-dynamic-ops-empty">
                    لا توجد حقول تشغيلية إضافية لهذا العميل / القطاع.
                </div>
            `;
            return;
        }

        box.innerHTML = `
            <div class="so-dynamic-ops-title">البيانات التشغيلية</div>
            <div class="so-dynamic-ops-grid">
                ${fields.map(f => this.renderDynamicField(f)).join("")}
            </div>
        `;

        // ربط الأحداث
        fields.forEach(f => {
            const el = document.querySelector(`[data-dyn-op="${f.name}"]`);
            if (!el) return;

            el.addEventListener("input", (e) => {
                this.state.dynamic_ops[f.name] = e.target.value;
            });

            if (f.type === "boolean") {
                el.addEventListener("change", (e) => {
                    this.state.dynamic_ops[f.name] = e.target.checked;
                });
            }
        });
    },

    renderDynamicField(f) {
        const name = f.name;
        const label = f.label_ar || f.label || name;
        const type = (f.type || "text").toLowerCase();
        const value = this.state.dynamic_ops[name] ?? "";

        if (type === "textarea") {
            return `
                <div class="so-dyn-field">
                    <label>${label}</label>
                    <textarea class="uie-input" data-dyn-op="${name}">${value}</textarea>
                </div>
            `;
        }

        if (type === "select") {
            const opts = (f.options || []).map(o => {
                if (typeof o === "string") {
                    return `<option value="${o}" ${o == value ? "selected" : ""}>${o}</option>`;
                }
                return `<option value="${o.value}" ${o.value == value ? "selected" : ""}>${o.label_ar || o.label}</option>`;
            }).join("");

            return `
                <div class="so-dyn-field">
                    <label>${label}</label>
                    <select class="uie-input" data-dyn-op="${name}">
                        <option value="">— اختر —</option>
                        ${opts}
                    </select>
                </div>
            `;
        }

        if (type === "boolean") {
            return `
                <div class="so-dyn-field so-dyn-field-boolean">
                    <label>
                        <input type="checkbox" data-dyn-op="${name}" ${value ? "checked" : ""}>
                        ${label}
                    </label>
                </div>
            `;
        }

        if (type === "number") {
            return `
                <div class="so-dyn-field">
                    <label>${label}</label>
                    <input type="number" class="uie-input" data-dyn-op="${name}" value="${value}">
                </div>
            `;
        }

        if (type === "datetime") {
            return `
                <div class="so-dyn-field">
                    <label>${label}</label>
                    <input type="datetime-local" class="uie-input" data-dyn-op="${name}" value="${value}">
                </div>
            `;
        }

        if (type === "date") {
            return `
                <div class="so-dyn-field">
                    <label>${label}</label>
                    <input type="date" class="uie-input" data-dyn-op="${name}" value="${value}">
                </div>
            `;
        }

        return `
            <div class="so-dyn-field">
                <label>${label}</label>
                <input type="text" class="uie-input" data-dyn-op="${name}" value="${value}">
            </div>
        `;
    },

    /* ---------------------------------------------------------
       SEARCH ITEMS — SMART MODE
    --------------------------------------------------------- */
    async searchItems(q) {
        const box = document.getElementById("so_item_results");

        if (!q || q.trim().length < 2) {
            box.innerHTML = "";
            return;
        }

        const res = await fetch(`/items/api/autocomplete?q=${encodeURIComponent(q)}`);
        const data = await res.json();

        if (!data.ok || !data.items || data.items.length === 0) {
            box.innerHTML = `<div class="empty-state">لا يوجد نتائج</div>`;
            return;
        }

        box.innerHTML = data.items.map(i => `
            <div class="so-search-row" data-id="${i.id}" data-name="${i.name}" data-price="${i.price}">
                ${i.name} — ${i.price}
            </div>
        `).join("");

        box.querySelectorAll(".so-search-row").forEach(row => {
            row.addEventListener("click", () => {
                const id = Number(row.dataset.id);
                const price = Number(row.dataset.price);

                this.addItem(id, row.dataset.name, price);
                box.innerHTML = "";
            });
        });
    },

    /* ---------------------------------------------------------
       ITEMS — FINAL CLEAN VERSION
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
        const tbody = document.getElementById("so_items_table");
        const empty = document.getElementById("so_items_empty");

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
                <td><button class="so-remove-item"><span class="uie-icon uie-icon-sm" data-icon="trash"></span></button></td>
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

        document.getElementById("so_total_sub").value = subtotal.toFixed(2);
        document.getElementById("so_total_tax").value = tax.toFixed(2);
        document.getElementById("so_total_grand").value = grand.toFixed(2);
        document.getElementById("so_total_base").value = base.toFixed(2);
    },

    /* ---------------------------------------------------------
       SAVE (ADD / EDIT)
    --------------------------------------------------------- */
    async save() {
        if (this.saving) return;

        if (this.mode === "edit" && this.state.status !== "DRAFT") {
            UIE.toast.error("لا يمكن تعديل أمر بيع إلا في حالة المسودة");
            return;
        }

        if (!this.state.customer?.id) {
            UIE.toast.error("اختر العميل أولًا");
            SOAddWizard.showStep(1);
            return;
        }

        if (!this.state.warehouse?.id) {
            UIE.toast.error("اختر المستودع أولًا");
            SOAddWizard.showStep(1);
            return;
        }

        const rows = document.querySelectorAll("#so_items_table tr");
        const itemsPayload = [];

        if (rows.length === 0) {
            UIE.toast.error("أضف صنفًا واحدًا على الأقل");
            SOAddWizard.showStep(3);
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
                customer_id: this.state.customer.id,
                warehouse_id: this.state.warehouse.id,
                order_date: this.state.order_date,
                expected_date: this.state.expected_date || this.state.order_date,
                so_type: this.state.so_type,
                currency: this.state.currency,
                exchange_rate: this.state.exchange_rate,
                discount: this.state.discount,
                tax_rate: this.state.tax_rate,
                payment_terms: this.state.payment_terms,
                notes: this.state.notes,
                internal_notes: this.state.internal_notes,

                // 🔥 إرسال الحقول التشغيلية الديناميكية للـ backend
                operational_data: this.state.dynamic_ops
            },
            items: itemsPayload
        };

        console.log("PAYLOAD SENT TO BACKEND:", payload);

        let url = "/api/sales-orders";
        let method = "POST";

        if (this.mode === "edit") {
            url = `/api/sales-orders/${this.editId}`;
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
                UIE.toast.error(data.msg || "حدث خطأ أثناء حفظ أمر البيع");
                return;
            }

            UIE.toast.success("تم حفظ أمر البيع بنجاح");
            UIEModal.close();
            if (window.SOListing?.loadList) SOListing.loadList();
            if (window.SalesOrdersTable) SalesOrdersTable.reload();
        } catch (error) {
            console.error("Sales order save failed:", error);
            UIE.toast.error("تعذر الاتصال بالخادم لحفظ أمر البيع");
        } finally {
            this.saving = false;
        }
    }
};