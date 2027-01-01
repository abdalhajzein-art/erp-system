// =============================
//  LIST (CUSTOMER + SO + ITEM + WAREHOUSE)
//  SMART VERSION — ORDERED BY INTENT
// =============================

SOListing.renderList = function(groups) {

    const {
        sales_orders: sos = [],
        customers: customerGroups = [],
        items: itemRows = [],
        warehouses: warehouseRows = [],
        intent = "mixed"
    } = groups;

    this.customersMap = {};
    this.sosMap = {};
    this.itemsMap = {};
    this.warehousesMap = {};

    if (!sos.length && !customerGroups.length && !itemRows.length && !warehouseRows.length) {
        this.renderNoResults();
        return;
    }

    const rows = [];

    // =============================
    //  ORDERING LOGIC BASED ON INTENT
    // =============================
    const order = [];

    if (intent === "customer") {
        order.push("customers", "sales_orders", "items", "warehouses");
    } else if (intent === "item") {
        order.push("items", "sales_orders", "customers", "warehouses");
    } else if (intent === "warehouse") {
        order.push("warehouses", "sales_orders", "customers", "items");
    } else if (intent === "so") {
        order.push("sales_orders", "customers", "items", "warehouses");
    } else {
        // mixed
        order.push("customers", "items", "warehouses", "sales_orders");
    }

    // =============================
    //  RENDER FUNCTIONS
    // =============================

    const renderCustomers = () => {
        customerGroups.forEach(c => {
            this.customersMap[c.id] = c;

            rows.push(`
                <div class="so-row so-row-customer" data-type="customer" data-id="${c.id}">
                    <div class="so-row-main">
                        <div class="so-row-line-flex">
                            <span class="so-id"><span class="uie-icon uie-icon-sm" data-icon="user"></span> ${c.name}</span>
                            <span class="sep">—</span>
                            <span class="so-customer">${c.company ?? "-"}</span>
                            <span class="sep">—</span>
                            <span class="so-total">${c.orders.length} أمر بيع</span>
                        </div>
                    </div>
                    <div class="so-expand" id="so_expand_customer_${c.id}" style="display:none;"></div>
                </div>
            `);
        });
    };

    const renderItems = () => {
        itemRows.forEach(it => {
            this.itemsMap[it.id] = it;

            rows.push(`
                <div class="so-row so-row-item" data-type="item" data-id="${it.id}">
                    <div class="so-row-main">
                        <div class="so-row-line-flex">
                            <span class="so-id"><span class="uie-icon uie-icon-sm" data-icon="box"></span> ${it.name}</span>
                            <span class="sep">—</span>
                            <span class="so-customer">الكود: ${it.code ?? "-"}</span>
                            <span class="sep">—</span>
                            <span class="so-total">${it.orders.length} أمر بيع</span>
                        </div>
                    </div>
                    <div class="so-expand" id="so_expand_item_${it.id}" style="display:none;"></div>
                </div>
            `);
        });
    };

    const renderWarehouses = () => {
        warehouseRows.forEach(w => {
            this.warehousesMap[w.id] = w;

            rows.push(`
                <div class="so-row so-row-warehouse" data-type="warehouse" data-id="${w.id}">
                    <div class="so-row-main">
                        <div class="so-row-line-flex">
                            <span class="so-id"><span class="uie-icon uie-icon-sm" data-icon="store"></span> ${w.name}</span>
                            <span class="sep">—</span>
                            <span class="so-customer">${w.location ?? "-"}</span>
                            <span class="sep">—</span>
                            <span class="so-total">${w.orders.length} أمر بيع</span>
                        </div>
                    </div>
                    <div class="so-expand" id="so_expand_warehouse_${w.id}" style="display:none;"></div>
                </div>
            `);
        });
    };

    const renderSOs = () => {
        sos.forEach(so => {
            this.sosMap[so.id] = so;

            rows.push(`
                <div class="so-row so-row-so" data-type="so" data-id="${so.id}">
                    <div class="so-row-main">
                        <div class="so-row-line-flex">
                            <span class="so-id"><span class="uie-icon uie-icon-sm" data-icon="receipt"></span> أمر #${so.id}</span>
                            <span class="sep">—</span>
                            <span class="so-customer">${so.customer_name || "-"}</span>
                            <span class="sep">—</span>
                            <span class="so-total">${so.total_amount}</span>
                            <span class="sep">—</span>
                            <span class="so-status">${so.status_label}</span>
                        </div>
                    </div>
                    <div class="so-expand" id="so_expand_so_${so.id}" style="display:none;"></div>
                </div>
            `);
        });
    };

    // =============================
    //  EXECUTE ORDER
    // =============================
    order.forEach(type => {
        if (type === "customers") renderCustomers();
        if (type === "items") renderItems();
        if (type === "warehouses") renderWarehouses();
        if (type === "sales_orders") renderSOs();
    });

    this.listEl.innerHTML = rows.join("");
    this.orchestrate();
};