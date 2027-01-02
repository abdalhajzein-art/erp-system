/* ============================================================
   ITEMS RENDER v7 — PRO VERSION (MATCHES OVERVIEW + SEARCH)
============================================================ */

window.ItemsRender = {

    lastClickId: null,
    lastClickTime: 0,

    /* ============================================================
       TEMPLATE — LIST PRO
    ============================================================ */
    template(item) {
        return `
        <div class="item-wrapper">

            <div class="smart-line item-row" data-id="${item.id}">
                
                <!-- NAME -->
                <div class="col-name">
                    <span class="name-icon"><span class="uie-icon uie-icon-sm" data-icon="box"></span></span>
                    <span>${item.name}</span>
                </div>

                <!-- CODE -->
                <div class="col-code">
                    ${item.code || "—"}
                </div>

                <!-- BASE PRICE -->
                <div class="col-price">
                    ${item.base_price}
                </div>

                <!-- LAST PRICE -->
                <div class="col-last-price">
                    ${item.last_price}
                </div>

                <!-- TOTAL QUANTITY -->
                <div class="col-qty">
                    ${item.total_quantity}
                </div>

                <!-- PURCHASE COUNT -->
                <div class="col-orders">
                    ${item.purchase_count}
                </div>

                <!-- TOP SUPPLIER -->
                <div class="col-supplier">
                    ${item.top_supplier?.supplier_name || "—"}
                </div>

                <!-- TOP WAREHOUSE -->
                <div class="col-warehouse">
                    ${item.top_warehouse?.warehouse_name || "—"}
                </div>

                <!-- STATUS -->
                <div class="col-status">
                    <span class="item-status ${item.status}">
                        ${this.translateStatus(item.status)}
                    </span>
                </div>

            </div>

        </div>
        `;
    },

    /* ============================================================
       RENDER LIST
    ============================================================ */
    render(list) {
        const box = document.getElementById("items-list");
        if (!box) return;

        box.innerHTML = list.map(i => this.template(i)).join("");
    },

    /* ============================================================
       APPEND (PAGINATION)
    ============================================================ */
    append(list) {
        const box = document.getElementById("items-list");
        if (!box) return;

        const html = list.map(i => this.template(i)).join("");
        box.insertAdjacentHTML("beforeend", html);
    },

    /* ============================================================
       INSERT DETAILS — PRO VERSION
    ============================================================ */
    insertDetails(row, item) {

        const now = Date.now();
        if (this.lastClickId === item.id && now - this.lastClickTime < 120) return;
        this.lastClickId = item.id;
        this.lastClickTime = now;

        const next = row.nextElementSibling;
        if (next && next.classList.contains("item-details-box")) {
            next.remove();
            return;
        }

        document.querySelectorAll(".item-details-box").forEach(e => e.remove());

        const box = document.createElement("div");
        box.className = "item-details-box";

        let html = "";

        const add = (label, value) => {
            html += `
                <div class="detail-row">
                    <strong>${label}</strong>
                    <span>${value}</span>
                </div>
            `;
        };

        /* ============================================================
           BASIC INFO
        ============================================================ */
        add("الكود", item.code || "—");
        add("SKU", item.sku || "—");
        add("النوع", this.translateType(item.type));
        add("السلوك", item.behavior || "—");
        add("الوحدة الأساسية", item.base_unit || "—");

        /* ============================================================
           PRICES
        ============================================================ */
        add("سعر البيع", item.base_price);
        add("آخر سعر شراء", item.last_price);
        add("متوسط سعر الشراء", item.avg_price || "—");
        add("أقل سعر شراء", item.min_price || "—");
        add("أعلى سعر شراء", item.max_price || "—");

        /* ============================================================
           QUANTITIES & ORDERS
        ============================================================ */
        add("إجمالي الكمية", item.total_quantity);
        add("إجمالي القيمة", item.total_amount);
        add("عدد أوامر الشراء", item.purchase_count);

        /* ============================================================
           TOP SUPPLIER
        ============================================================ */
        add("أفضل مورد", item.top_supplier?.supplier_name || "—");

        /* ============================================================
           TOP WAREHOUSE
        ============================================================ */
        add("أكثر مستودع استلامًا", item.top_warehouse?.warehouse_name || "—");

        /* ============================================================
           UNITS
        ============================================================ */
        add(
            "الوحدات",
            (item.units || []).length
                ? item.units.map(u => u.name).join("، ")
                : "—"
        );

        /* ============================================================
           ATTRIBUTES
        ============================================================ */
        add(
            "الخصائص",
            (item.attributes || []).length
                ? item.attributes.map(a => `${a.key}: ${a.value}`).join("، ")
                : "—"
        );

        /* ============================================================
           ACTION BUTTONS
        ============================================================ */
        html += `
            <div class="details-icons">

                <span class="icon-btn view-btn" style="color:#fff;">
                    🔍 التفاصيل
                </span>

                <span class="icon-btn edit-btn" style="color:#fff;">
                    ✏️ تعديل
                </span>
        `;

        if (item.status === "active") {
            html += `
                <span class="icon-btn archive-btn" style="color:#ff6b6b;">
                    🗂️ أرشفة
                </span>
            `;
        }

        if (item.status === "archived") {
            html += `
                <span class="icon-btn restore-btn" style="color:#4caf50;">
                    ♻️ استعادة
                </span>

                <span class="icon-btn recycle-btn" style="color:#ff9800;">
                    🗑️ نقل للسلة
                </span>
            `;
        }

        if (item.status === "deleted") {
            html += `
                <span class="icon-btn purge-btn" style="color:#ff4444;">
                    ❌ حذف نهائي
                </span>
            `;
        }

        html += `</div>`;

        box.innerHTML = html;
        row.insertAdjacentElement("afterend", box);

        /* ============================================================
           ACTION EVENTS
        ============================================================ */
        box.querySelector(".view-btn").onclick = e => {
            e.stopPropagation();
            document.dispatchEvent(new CustomEvent("item:action", {
                detail: { id: item.id, action: "view" }
            }));
        };

        box.querySelector(".edit-btn").onclick = e => {
            e.stopPropagation();
            document.dispatchEvent(new CustomEvent("item:action", {
                detail: { id: item.id, action: "edit" }
            }));
        };

        if (item.status === "active") {
            box.querySelector(".archive-btn").onclick = e => {
                e.stopPropagation();
                document.dispatchEvent(new CustomEvent("item:archive", { detail: item.id }));
            };
        }

        if (item.status === "archived") {
            box.querySelector(".restore-btn").onclick = e => {
                e.stopPropagation();
                document.dispatchEvent(new CustomEvent("item:restore", { detail: item.id }));
            };

            box.querySelector(".recycle-btn").onclick = e => {
                e.stopPropagation();
                document.dispatchEvent(new CustomEvent("item:recycle", { detail: item.id }));
            };
        }

        if (item.status === "deleted") {
            box.querySelector(".purge-btn").onclick = e => {
                e.stopPropagation();
                document.dispatchEvent(new CustomEvent("item:purge", { detail: item.id }));
            };
        }
    },

    /* ============================================================
       TRANSLATIONS
    ============================================================ */
    translateType(t) {
        return {
            product: "منتج",
            service: "خدمة",
            raw: "مادة خام",
            asset: "أصل",
            subscription: "اشتراك",
            package: "حزمة"
        }[t] || t;
    },

    translateStatus(s) {
        return {
            active: "نشط",
            draft: "مسودة",
            archived: "مؤرشف",
            deleted: "محذوف"
        }[s] || s;
    }
};

/* ============================================================
   GLOBAL CLICK HANDLER
============================================================ */
document.addEventListener("click", e => {
    const row = e.target.closest(".item-row");
    if (!row) return;

    const id = row.dataset.id;
    const item = window.ItemsData?.find(x => x.id == id);
    if (!item) return;

    ItemsRender.insertDetails(row, item);
});