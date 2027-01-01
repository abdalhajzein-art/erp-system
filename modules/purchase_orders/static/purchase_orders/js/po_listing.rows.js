// =============================
//  LIST (SUPPLIER + PO + ITEM + WAREHOUSE)
//  SMART VERSION — ORDERED BY INTENT
// =============================

POListing.renderList = function(groups) {

    const {
        purchase_orders: pos = [],
        suppliers: supplierGroups = [],
        items: itemRows = [],
        warehouses: warehouseRows = [],
        intent = "mixed"
    } = groups;

    this.suppliersMap = {};
    this.posMap = {};
    this.itemsMap = {};
    this.warehousesMap = {};

    if (!pos.length && !supplierGroups.length && !itemRows.length && !warehouseRows.length) {
        this.renderNoResults();
        return;
    }

    const rows = [];

    // =============================
    //  ORDERING LOGIC BASED ON INTENT
    // =============================
    const order = [];

    if (intent === "supplier") {
        order.push("suppliers", "purchase_orders", "items", "warehouses");
    } else if (intent === "item") {
        order.push("items", "purchase_orders", "suppliers", "warehouses");
    } else if (intent === "warehouse") {
        order.push("warehouses", "purchase_orders", "suppliers", "items");
    } else if (intent === "po") {
        order.push("purchase_orders", "suppliers", "items", "warehouses");
    } else {
        // mixed
        order.push("suppliers", "items", "warehouses", "purchase_orders");
    }

    // =============================
    //  RENDER FUNCTIONS
    // =============================

    const renderSuppliers = () => {
        supplierGroups.forEach(s => {
            this.suppliersMap[s.id] = s;

            rows.push(`
                <div class="po-row po-row-supplier" data-type="supplier" data-id="${s.id}">
                    <div class="po-row-main">
                        <div class="po-row-line-flex">
                            <span class="po-id"><span class="uie-icon uie-icon-sm" data-icon="user"></span> ${s.name}</span>
                            <span class="sep">—</span>
                            <span class="po-supplier">${s.company ?? "-"}</span>
                            <span class="sep">—</span>
                            <span class="po-total">${s.orders.length} أمر شراء</span>
                        </div>
                    </div>
                    <div class="po-expand" id="po_expand_supplier_${s.id}" style="display:none;"></div>
                </div>
            `);
        });
    };

    const renderItems = () => {
        itemRows.forEach(it => {
            this.itemsMap[it.id] = it;

            rows.push(`
                <div class="po-row po-row-item" data-type="item" data-id="${it.id}">
                    <div class="po-row-main">
                        <div class="po-row-line-flex">
                            <span class="po-id"><span class="uie-icon uie-icon-sm" data-icon="box"></span> ${it.name}</span>
                            <span class="sep">—</span>
                            <span class="po-supplier">الكود: ${it.code ?? "-"}</span>
                            <span class="sep">—</span>
                            <span class="po-total">${it.orders.length} أمر شراء</span>
                        </div>
                    </div>
                    <div class="po-expand" id="po_expand_item_${it.id}" style="display:none;"></div>
                </div>
            `);
        });
    };

    const renderWarehouses = () => {
        warehouseRows.forEach(w => {
            this.warehousesMap[w.id] = w;

            rows.push(`
                <div class="po-row po-row-warehouse" data-type="warehouse" data-id="${w.id}">
                    <div class="po-row-main">
                        <div class="po-row-line-flex">
                            <span class="po-id"><span class="uie-icon uie-icon-sm" data-icon="store"></span> ${w.name}</span>
                            <span class="sep">—</span>
                            <span class="po-supplier">${w.location ?? "-"}</span>
                            <span class="sep">—</span>
                            <span class="po-total">${w.orders.length} أمر شراء</span>
                        </div>
                    </div>
                    <div class="po-expand" id="po_expand_warehouse_${w.id}" style="display:none;"></div>
                </div>
            `);
        });
    };

    const renderPOs = () => {
        pos.forEach(po => {
            this.posMap[po.id] = po;

            rows.push(`
                <div class="po-row po-row-po" data-type="po" data-id="${po.id}">
                    <div class="po-row-main">
                        <div class="po-row-line-flex">
                            <span class="po-id"><span class="uie-icon uie-icon-sm" data-icon="receipt"></span> أمر شراء ${po.po_number}</span>
                            <span class="sep">—</span>
                            <span class="po-supplier">${po.supplier_name || "-"}</span>
                            <span class="sep">—</span>
                            <span class="po-total">${po.total_amount}</span>
                            <span class="sep">—</span>
                            <span class="po-status">${po.status_label}</span>
                        </div>
                    </div>
                    <div class="po-expand" id="po_expand_po_${po.id}" style="display:none;"></div>
                </div>
            `);
        });
    };

    // =============================
    //  EXECUTE ORDER
    // =============================
    order.forEach(type => {
        if (type === "suppliers") renderSuppliers();
        if (type === "items") renderItems();
        if (type === "warehouses") renderWarehouses();
        if (type === "purchase_orders") renderPOs();
    });

    this.listEl.innerHTML = rows.join("");
    this.orchestrate();
};