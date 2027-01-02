// =============================
//  CUSTOMER SMART CARD — ENTERPRISE FINAL VERSION
// =============================

SOListing.renderCustomerCard = async function (id) {
    const box = document.getElementById(`so_expand_customer_${id}`);
    if (!box) return;

    const res = await fetch(`/api/customers/${id}/full`);
    const raw = await res.json();
    if (!raw.ok) return;

    const customer = raw.data;
    SOListing.customersMap[id] = customer;

    const orders = customer.orders || [];
    const defaultMode = "overview";

    box.innerHTML = `
        <div class="so-details-inner so-smart-card">

            <div class="so-card-header">
                <div class="so-card-title"><span class="uie-icon uie-icon-sm" data-icon="user"></span> ${customer.name}</div>
                <div class="so-card-subtitle">${customer.company || ""}</div>
            </div>

            <div class="so-card-overview">
                <div class="so-card-overview-item">
                    <div class="so-details-title">الهاتف</div>
                    <div>${customer.phone || "-"}</div>
                </div>

                <div class="so-card-overview-item">
                    <div class="so-details-title">عدد أوامر البيع</div>
                    <div>${orders.length}</div>
                </div>

                <div class="so-card-overview-item">
                    <div class="so-details-title">آخر أمر بيع</div>
                    <div>${orders.length ? orders[0].so_number : "-"}</div>
                </div>
            </div>

            <div class="so-mode-buttons" data-context="customer" data-id="${id}">
                <button type="button" data-mode="overview"><span class="uie-icon uie-icon-sm" data-icon="pin"></span> نظرة عامة</button>
                <button type="button" data-mode="sos"><span class="uie-icon uie-icon-sm" data-icon="receipt"></span> أوامر البيع</button>
            </div>

            <div class="so-mode-content" id="so_mode_customer_${id}">
                ${this.renderCustomerModeContent(customer, defaultMode)}
            </div>

            <div class="so-expand-actions">
                <button type="button" class="so-action-btn" data-action="view" data-type="customer" data-id="${id}">
                    🔍 عرض كامل
                </button>
            </div>
        </div>
    `;

    this.attachCustomerModeEvents(id);
};


// =============================
//  CUSTOMER MODE CONTENT
// =============================
SOListing.renderCustomerModeContent = function (customer, mode) {

    const orders = customer.orders || [];

    const modes = {
        overview: () => `
            <div class="so-mode-section">
                <div class="so-details-title">معلومات عامة</div>
                <div class="so-summary-line">الاسم: ${customer.name || "-"}</div>
                <div class="so-summary-line">الشركة: ${customer.company || "-"}</div>
                <div class="so-summary-line">الهاتف: ${customer.phone || "-"}</div>
                <div class="so-summary-line">عدد الطلبات: ${orders.length}</div>
            </div>
        `,

        sos: () => {
            if (!orders.length)
                return `<div class="so-summary-line">لا يوجد أوامر بيع.</div>`;

            const rows = orders.map(o => `
                <div class="so-sub-row">
                    <div class="so-sub-line1">رقم الأمر: ${o.so_number}</div>
                    <div class="so-sub-line2">التاريخ: ${o.order_date}</div>
                </div>
            `).join("");

            return `
                <div class="so-mode-section">
                    <div class="so-details-title">أوامر البيع</div>
                    <div class="so-sub-list">${rows}</div>
                </div>
            `;
        }
    };

    return modes[mode]?.() || "";
};


// =============================
//  CUSTOMER MODE EVENTS
// =============================
SOListing.attachCustomerModeEvents = function (id) {

    const container = this.listEl.querySelector(
        `.so-mode-buttons[data-context="customer"][data-id="${id}"]`
    );

    if (!container) return;

    const customer = this.customersMap[id];
    const buttons = container.querySelectorAll("button[data-mode]");
    const contentBox = document.getElementById(`so_mode_customer_${id}`);

    buttons.forEach(btn => {
        btn.addEventListener("click", (e) => {
            e.stopPropagation();

            const mode = btn.dataset.mode;

            buttons.forEach(b => b.classList.remove("active"));
            btn.classList.add("active");

            contentBox.innerHTML = this.renderCustomerModeContent(customer, mode);

            contentBox.classList.remove("active");
            contentBox.getBoundingClientRect();
            contentBox.classList.add("active");
        });
    });

    const defaultBtn = container.querySelector('[data-mode="overview"]');
    if (defaultBtn) defaultBtn.classList.add("active");

    if (contentBox) contentBox.classList.add("active");
};
