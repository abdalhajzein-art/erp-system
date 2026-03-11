// ============================================================
//  Purchase Order Add Modal — Enterprise V5
//  يدعم: quick-search + quick-create + item_id الإجباري
// ============================================================

window.POAddModal = {

    items: [],

    open() {
        this.items = [];

        UIEModal.open({
            title: "🛒 أمر شراء جديد",
            size: "xl",
            closeOnBg: false,
            body: this.renderContent(),
            actions: this.renderActions(),
            onOpen: () => this.initEvents()
        });
    },

    // ============================================================
    //  CONTENT
    // ============================================================
    renderContent() {
        const today = new Date().toISOString().slice(0, 10);

        return `
            <div class="po-modal">

                <!-- ============================
                     المورد
                ============================= -->
                <div class="uie-section-title">المورد</div>

                <div class="uie-field">
                    <label>بحث عن مورد</label>
                    <input id="po_supplier_search" class="uie-input" placeholder="اكتب اسم المورد…">
                </div>

                <div id="po_supplier_results" class="uie-list-box"></div>

                <div id="po_selected_supplier" class="uie-tag-box" style="display:none;">
                    <strong>المورد المختار:</strong>
                    <span id="po_selected_supplier_name"></span>
                </div>

                <div class="uie-divider"></div>

                <!-- ============================
                     تفاصيل الطلب
                ============================= -->
                <div class="uie-section-title">تفاصيل الطلب</div>

                <div class="uie-grid-2">
                    <div class="uie-field">
                        <label>المستودع</label>
                        <select id="po_warehouse" class="uie-input">
                            <option value="">اختر…</option>
                            <option value="1">المستودع الرئيسي</option>
                            <option value="2">مستودع الفرع</option>
                        </select>
                    </div>

                    <div class="uie-field">
                        <label>نوع أمر الشراء</label>
                        <select id="po_type" class="uie-input">
                            <option value="STANDARD">قياسي</option>
                            <option value="SERVICE">خدمة</option>
                            <option value="BLANKET">اتفاقية توريد</option>
                            <option value="RETURN">مرتجع</option>
                            <option value="CONTRACT">عقد</option>
                        </select>
                    </div>

                    <div class="uie-field">
                        <label>تاريخ الطلب</label>
                        <input id="po_order_date" type="date" class="uie-input" value="${today}">
                    </div>

                    <div class="uie-field">
                        <label>تاريخ متوقع</label>
                        <input id="po_expected_date" type="date" class="uie-input">
                    </div>

                    <div class="uie-field">
                        <label>العملة</label>
                        <input id="po_currency" class="uie-input" value="SYP">
                    </div>

                    <div class="uie-field">
                        <label>سعر الصرف</label>
                        <input id="po_exchange_rate" type="number" step="0.0001" class="uie-input" value="1">
                    </div>
                </div>

                <div class="uie-divider"></div>

                <!-- ============================
                     الأصناف
                ============================= -->
                <div class="uie-section-title">الأصناف</div>

                <div class="uie-grid-5">
                    <input id="po_item_name" class="uie-input" placeholder="اسم الصنف">
                    <input id="po_item_unit" class="uie-input" placeholder="الوحدة">
                    <input id="po_item_qty" class="uie-input" type="number" value="1">
                    <input id="po_item_price" class="uie-input" type="number" value="0">
                    <button id="po_add_item_btn" class="uie-btn primary">➕ إضافة</button>
                </div>

                <div class="uie-grid-3 mt-1">
                    <input id="po_item_discount" class="uie-input" type="number" value="0" placeholder="خصم">
                    <input id="po_item_tax_rate" class="uie-input" type="number" value="0" placeholder="ضريبة %">
                    <input id="po_item_desc" class="uie-input" placeholder="وصف (اختياري)">
                </div>

                <div id="po_item_search_results" class="uie-list-box"></div>

                <table class="uie-table mt-2">
                    <thead>
                        <tr>
                            <th>الصنف</th>
                            <th>الوحدة</th>
                            <th>الكمية</th>
                            <th>السعر</th>
                            <th>الخصم</th>
                            <th>الضريبة</th>
                            <th>الإجمالي</th>
                            <th></th>
                        </tr>
                    </thead>
                    <tbody id="po_items_table_body"></tbody>
                </table>

                <div class="uie-divider"></div>

                <!-- ============================
                     الإجماليات
                ============================= -->
                <div class="uie-grid-4">
                    <div class="uie-field">
                        <label>إجمالي الأصناف</label>
                        <input id="po_items_total" class="uie-input" readonly>
                    </div>

                    <div class="uie-field">
                        <label>خصم إضافي</label>
                        <input id="po_order_discount" class="uie-input" type="number" value="0">
                    </div>

                    <div class="uie-field">
                        <label>ضريبة عامة (%)</label>
                        <input id="po_tax_rate" class="uie-input" type="number" value="0">
                    </div>

                    <div class="uie-field">
                        <label>الإجمالي النهائي</label>
                        <input id="po_grand_total" class="uie-input" readonly>
                    </div>
                </div>

            </div>
        `;
    },

    // ============================================================
    //  ACTION BUTTONS
    // ============================================================
    renderActions() {
        return `
            <button class="uie-btn light" onclick="POAddModal.close()">إلغاء</button>
            <button class="uie-btn primary" onclick="POAddModal.save()">حفظ</button>
        `;
    },

    // ============================================================
    //  INIT EVENTS
    // ============================================================
    initEvents() {

        // بحث عن صنف
        const itemName = document.getElementById("po_item_name");
        itemName.addEventListener("input", () => this.searchItem(itemName.value));

        // إضافة صنف
        document.getElementById("po_add_item_btn")
            .addEventListener("click", (e) => {
                e.preventDefault();
                this.addItem();
            });

        // بحث المورد
        const searchInput = document.getElementById("po_supplier_search");
        searchInput.addEventListener("input", () => this.searchSupplier(searchInput.value));

        // تحديث الإجماليات
        document.getElementById("po_order_discount")
            .addEventListener("input", () => this.updateTotals());
        document.getElementById("po_tax_rate")
            .addEventListener("input", () => this.updateTotals());
    },

    // ============================================================
    //  ITEM SEARCH
    // ============================================================
    async searchItem(query) {
        const box = document.getElementById("po_item_search_results");
        box.innerHTML = "";

        if (!query || query.length < 2) return;

        const res = await fetch(`/items/api/quick-search?q=${encodeURIComponent(query)}`);
        const data = await res.json();

        if (!data.ok) return;

        data.items.forEach(i => {
            const div = document.createElement("div");
            div.className = "uie-list-item";
            div.textContent = `${i.name} (${i.unit || "-"})`;

            div.addEventListener("click", () => {
                document.getElementById("po_item_name").value = i.name;
                document.getElementById("po_item_unit").value = i.unit || "";
                document.getElementById("po_item_price").value = i.price || 0;
                document.getElementById("po_item_name").dataset.itemId = i.id;
                box.innerHTML = "";
            });

            box.appendChild(div);
        });
    },

    // ============================================================
    //  ADD ITEM
    // ============================================================
    async addItem() {

        const name = document.getElementById("po_item_name").value.trim();
        const unit = document.getElementById("po_item_unit").value.trim();
        const qty = parseFloat(document.getElementById("po_item_qty").value || 0);
        const price = parseFloat(document.getElementById("po_item_price").value || 0);
        const discount = parseFloat(document.getElementById("po_item_discount").value || 0);
        const taxRate = parseFloat(document.getElementById("po_item_tax_rate").value || 0);
        const desc = document.getElementById("po_item_desc").value.trim();

        if (!name || qty <= 0) {
            UIE.toast.error("أدخل بيانات صحيحة للصنف");
            return;
        }

        let itemId = document.getElementById("po_item_name").dataset.itemId;

        // إذا الصنف غير موجود → Quick Create
        if (!itemId) {
            const res = await fetch("/items/api/quick-create", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ name, unit, price, description: desc })
            });

            const data = await res.json();
            if (!data.ok) {
                UIE.toast.error("فشل إنشاء الصنف");
                return;
            }

            itemId = data.item_id;
        }

        const subtotal = Math.max(qty * price - discount, 0);
        const tax = subtotal * (taxRate / 100);
        const total = subtotal + tax;

        this.items.push({
            item_id: itemId,
            name,
            unit,
            qty,
            price,
            discount,
            taxRate,
            desc,
            total
        });

        this.clearItemInputs();
        this.renderItems();
        this.updateTotals();
    },

    clearItemInputs() {
        document.getElementById("po_item_name").value = "";
        document.getElementById("po_item_name").dataset.itemId = "";
        document.getElementById("po_item_unit").value = "";
        document.getElementById("po_item_qty").value = "1";
        document.getElementById("po_item_price").value = "0";
        document.getElementById("po_item_discount").value = "0";
        document.getElementById("po_item_tax_rate").value = "0";
        document.getElementById("po_item_desc").value = "";
        document.getElementById("po_item_search_results").innerHTML = "";
    },

    renderItems() {
        const tbody = document.getElementById("po_items_table_body");
        tbody.innerHTML = "";

        this.items.forEach((item, i) => {
            const tr = document.createElement("tr");

            tr.innerHTML = `
                <td>${item.name}</td>
                <td>${item.unit || "-"}</td>
                <td>${item.qty}</td>
                <td>${item.price.toFixed(2)}</td>
                <td>${item.discount.toFixed(2)}</td>
                <td>${item.taxRate.toFixed(2)}%</td>
                <td>${item.total.toFixed(2)}</td>
                <td><button class="uie-btn danger" onclick="POAddModal.removeItem(${i})">🗑️</button></td>
            `;

            tbody.appendChild(tr);
        });
    },

    removeItem(i) {
        this.items.splice(i, 1);
        this.renderItems();
        this.updateTotals();
    },

    updateTotals() {
        const itemsTotal = this.items.reduce((sum, i) => sum + i.total, 0);
        const orderDiscount = parseFloat(document.getElementById("po_order_discount").value || 0);
        const taxRate = parseFloat(document.getElementById("po_tax_rate").value || 0);

        const afterDiscount = Math.max(itemsTotal - orderDiscount, 0);
        const tax = afterDiscount * (taxRate / 100);
        const grand = afterDiscount + tax;

        document.getElementById("po_items_total").value = itemsTotal.toFixed(2);
        document.getElementById("po_grand_total").value = grand.toFixed(2);
    },

    // ============================================================
    //  SAVE
    // ============================================================
    async save() {

        const supplierId = document.getElementById("po_selected_supplier")?.dataset.supplierId;

        if (!supplierId) {
            UIE.toast.error("اختر موردًا أولاً");
            return;
        }

        if (this.items.length === 0) {
            UIE.toast.error("أضف صنفًا واحدًا على الأقل");
            return;
        }

        const payload = {
            supplier_id: supplierId,
            warehouse_id: document.getElementById("po_warehouse").value || null,
            date: document.getElementById("po_order_date").value || null,
            expected_date: document.getElementById("po_expected_date").value || null,
            po_type: document.getElementById("po_type").value || "STANDARD",
            currency: document.getElementById("po_currency").value || "SYP",
            exchange_rate: document.getElementById("po_exchange_rate").value || 1,
            discount: document.getElementById("po_order_discount").value || 0,
            tax_rate: document.getElementById("po_tax_rate").value || 0,
            items: this.items
        };

        try {
            const res = await fetch("/purchase-orders/api/create", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(payload)
            });

            const data = await res.json();

            if (data.ok) {
                UIE.toast.success("تم إنشاء أمر الشراء");
                UIEModal.close();
                location.reload();
            } else {
                UIE.toast.error("فشل إنشاء أمر الشراء");
            }
        } catch (e) {
            console.error(e);
            UIE.toast.error("خطأ في الاتصال بالسيرفر");
        }
    },

    close() {
        UIEModal.close();
    }
};