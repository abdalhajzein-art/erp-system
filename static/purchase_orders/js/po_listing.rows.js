// =============================
//  LIST (SUPPLIER + PO + ITEM + WAREHOUSE)
// =============================

POListing.renderList = function(items) {
    const pos = items.purchase_orders || [];
    const supplierGroups = items.suppliers || [];
    const itemRows = items.items || [];
    const warehouseRows = items.warehouses || [];

    this.suppliersMap = {};
    this.posMap = {};
    this.itemsMap = {};
    this.warehousesMap = {};

    if (!pos.length && !supplierGroups.length && !itemRows.length && !warehouseRows.length) {
        this.renderNoResults();
        return;
    }

    let html = "";

    // =============================
    //  SUPPLIER ROW
    // =============================
    supplierGroups.forEach(s => {
        const orders = s.orders || [];
        this.suppliersMap[s.id] = s;

        html += `
            <div class="po-row po-row-supplier" data-type="supplier" data-id="${s.id}">
                <div class="po-row-main">
                    <div class="po-row-line-flex">
                        <span class="po-id">👤 ${s.name}</span>
                        <span class="sep">—</span>
                        <span class="po-supplier">${s.company || "-"}</span>
                        <span class="sep">—</span>
                        <span class="po-total">${orders.length} أمر شراء</span>
                    </div>
                    <div class="po-row-line1"></div>
                    <div class="po-row-line2"></div>
                </div>
                <div class="po-expand" id="po_expand_supplier_${s.id}" style="display:none;"></div>
            </div>
        `;
    });

    // =============================
    //  ITEM ROW
    // =============================
    itemRows.forEach(it => {
        this.itemsMap[it.id] = it;

        html += `
            <div class="po-row po-row-item" data-type="item" data-id="${it.id}">
                <div class="po-row-main">
                    <div class="po-row-line-flex">
                        <span class="po-id">📦 ${it.name}</span>
                        <span class="sep">—</span>
                        <span class="po-supplier">الكود: ${it.code || "-"}</span>
                    </div>
                    <div class="po-row-line1"></div>
                    <div class="po-row-line2"></div>
                </div>
                <div class="po-expand" id="po_expand_item_${it.id}" style="display:none;"></div>
            </div>
        `;
    });

    // =============================
    //  WAREHOUSE ROW
    // =============================
    warehouseRows.forEach(w => {
        this.warehousesMap[w.id] = w;

        html += `
            <div class="po-row po-row-warehouse" data-type="warehouse" data-id="${w.id}">
                <div class="po-row-main">
                    <div class="po-row-line-flex">
                        <span class="po-id">🏬 ${w.name}</span>
                        <span class="sep">—</span>
                        <span class="po-supplier">${w.location || "-"}</span>
                    </div>
                    <div class="po-row-line1"></div>
                    <div class="po-row-line2"></div>
                </div>
                <div class="po-expand" id="po_expand_warehouse_${w.id}" style="display:none;"></div>
            </div>
        `;
    });

    // =============================
    //  PURCHASE ORDER ROW
    // =============================
    pos.forEach(po => {
        this.posMap[po.id] = po;

        const statusLabel = po.status_label || po.status || "-";

        html += `
            <div class="po-row po-row-po" data-type="po" data-id="${po.id}">
                <div class="po-row-main">
                    <div class="po-row-line-flex">
                        <span class="po-id">🧾 ${po.po_number}</span>
                        <span class="sep">—</span>
                        <span class="po-supplier">${po.supplier_name || "-"}</span>
                        <span class="sep">—</span>
                        <span class="po-total">${po.grand_total} ${po.currency}</span>
                        <span class="sep">—</span>
                        <span class="po-status">${statusLabel}</span>
                    </div>
                    <div class="po-row-line1"></div>
                    <div class="po-row-line2"></div>
                </div>
                <div class="po-expand" id="po_expand_po_${po.id}" style="display:none;"></div>
            </div>
        `;
    });

    this.listEl.innerHTML = html;
    this.attachRowEvents();
};