/* ============================================================
   UIE DOCUMENT ENGINE — Unified Commercial Order Modal
   Single shared engine for both Sales Orders & Purchase Orders.
   Usage:
     UIEDocumentEngine.openOrderModal({
         mode: "sales" | "purchase",
         endpoint: "/api/sales_orders/create",
         partnerLabel: "العميل",
         partners: [{ id: 1, name: "..." }],
         warehouses: [{ id: 1, name: "..." }],
         items: [{ id: 1, name: "...", price: 100 }],
         onSuccess: (data) => location.reload()
     });
============================================================ */

(function () {
    const MODE_DEFAULTS = {
        sales: {
            title: "إنشاء أمر بيع جديد",
            partnerLabel: "العميل",
            partnerField: "customer_id",
            directionLabel: "صرف من المستودع",
            submitLabel: "حفظ أمر البيع",
            priceLabel: "سعر البيع",
        },
        purchase: {
            title: "إنشاء أمر شراء جديد",
            partnerLabel: "المورد",
            partnerField: "supplier_id",
            directionLabel: "استلام إلى المستودع",
            submitLabel: "حفظ أمر الشراء",
            priceLabel: "سعر الشراء",
        },
    };

    function escapeHtml(str) {
        return String(str ?? "")
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;");
    }

    window.UIEDocumentEngine = {
        openOrderModal(config = {}) {
            const mode = config.mode === "purchase" ? "purchase" : "sales";
            const meta = Object.assign({}, MODE_DEFAULTS[mode], config);

            const partners = Array.isArray(meta.partners) ? meta.partners : [];
            const warehouses = Array.isArray(meta.warehouses) ? meta.warehouses : [];
            const items = Array.isArray(meta.items) ? meta.items : [];

            const partnerOptions = partners
                .map(p => `<option value="${escapeHtml(p.id)}">${escapeHtml(p.name)}</option>`)
                .join("");
            const warehouseOptions = warehouses
                .map(w => `<option value="${escapeHtml(w.id)}">${escapeHtml(w.name)}</option>`)
                .join("");
            const itemOptions = items
                .map(i => `<option value="${escapeHtml(i.id)}" data-price="${escapeHtml(i.price || 0)}">${escapeHtml(i.name)}</option>`)
                .join("");

            const formId = `uie-doc-form-${Date.now()}`;
            const bodyHtml = `
                <form id="${formId}" style="display:flex;flex-direction:column;gap:14px;">
                    <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px;">
                        <label style="display:flex;flex-direction:column;gap:6px;">
                            <span>${escapeHtml(meta.partnerLabel)}</span>
                            <select name="${escapeHtml(meta.partnerField)}" class="uie-input" required>
                                <option value="">— اختر ${escapeHtml(meta.partnerLabel)} —</option>
                                ${partnerOptions}
                            </select>
                        </label>
                        <label style="display:flex;flex-direction:column;gap:6px;">
                            <span>${escapeHtml(meta.directionLabel)}</span>
                            <select name="warehouse_id" class="uie-input" required>
                                <option value="">— اختر المستودع —</option>
                                ${warehouseOptions}
                            </select>
                        </label>
                    </div>

                    <div style="border:1px solid #2c2d31;border-radius:12px;padding:12px;">
                        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
                            <strong>البنود</strong>
                            <button type="button" class="uie-btn light uie-doc-add-row">+ إضافة بند</button>
                        </div>
                        <div class="uie-doc-rows" style="display:flex;flex-direction:column;gap:8px;"></div>
                    </div>

                    <label style="display:flex;flex-direction:column;gap:6px;">
                        <span>ملاحظات</span>
                        <textarea name="notes" rows="2" class="uie-input" placeholder="ملاحظات اختيارية..."></textarea>
                    </label>

                    <div style="display:flex;justify-content:space-between;align-items:center;background:#202124;padding:12px 14px;border-radius:10px;">
                        <span>الإجمالي التقديري</span>
                        <strong class="uie-doc-total" style="font-size:18px;">0.00</strong>
                    </div>
                </form>
            `;

            function createRowHtml() {
                return `
                    <div class="uie-doc-row" style="display:grid;grid-template-columns:2fr 1fr 1fr auto;gap:8px;align-items:center;">
                        <select class="uie-input uie-doc-item" required>
                            <option value="">— الصنف —</option>
                            ${itemOptions}
                        </select>
                        <input type="number" class="uie-input uie-doc-qty" min="0.01" step="0.01" value="1" placeholder="الكمية" required>
                        <input type="number" class="uie-input uie-doc-price" min="0" step="0.01" value="0" placeholder="${escapeHtml(meta.priceLabel)}" required>
                        <button type="button" class="uie-btn light uie-doc-remove" aria-label="حذف"><span class="uie-icon uie-icon-sm" data-icon="x"></span></button>
                    </div>
                `;
            }

            let formEl = null;

            function recalc() {
                if (!formEl) return;
                let total = 0;
                formEl.querySelectorAll(".uie-doc-row").forEach(row => {
                    const q = parseFloat(row.querySelector(".uie-doc-qty").value) || 0;
                    const p = parseFloat(row.querySelector(".uie-doc-price").value) || 0;
                    total += q * p;
                });
                const totalEl = formEl.querySelector(".uie-doc-total");
                if (totalEl) totalEl.textContent = total.toFixed(2);
            }

            function bindRow(row) {
                const itemSel = row.querySelector(".uie-doc-item");
                const priceInp = row.querySelector(".uie-doc-price");
                const qtyInp = row.querySelector(".uie-doc-qty");
                const rmBtn = row.querySelector(".uie-doc-remove");
                itemSel.addEventListener("change", () => {
                    const opt = itemSel.options[itemSel.selectedIndex];
                    if (opt && opt.dataset.price) priceInp.value = opt.dataset.price;
                    recalc();
                });
                qtyInp.addEventListener("input", recalc);
                priceInp.addEventListener("input", recalc);
                rmBtn.addEventListener("click", () => {
                    row.remove();
                    recalc();
                });
            }

            const closeModal = window.UIEModal.push({
                title: meta.title,
                size: "lg",
                body: bodyHtml,
                footer: [
                    { label: "إلغاء", type: "light", action: "close" },
                    {
                        label: meta.submitLabel,
                        type: "primary",
                        action: "submit",
                    },
                ],
                onOpen(layer) {
                    formEl = layer.querySelector(`#${formId}`);
                    const rowsWrap = formEl.querySelector(".uie-doc-rows");
                    const addBtn = formEl.querySelector(".uie-doc-add-row");

                    const addRow = () => {
                        const tmp = document.createElement("div");
                        tmp.innerHTML = createRowHtml().trim();
                        const row = tmp.firstChild;
                        rowsWrap.appendChild(row);
                        bindRow(row);
                    };

                    addBtn.addEventListener("click", addRow);
                    addRow();
                },
                async onSubmit() {
                    if (!formEl || !formEl.reportValidity()) return;
                    const lines = [];
                    formEl.querySelectorAll(".uie-doc-row").forEach(row => {
                        const item_id = row.querySelector(".uie-doc-item").value;
                        const quantity = parseFloat(row.querySelector(".uie-doc-qty").value) || 0;
                        const unit_price = parseFloat(row.querySelector(".uie-doc-price").value) || 0;
                        if (item_id && quantity > 0) {
                            lines.push({ item_id: Number(item_id), quantity, unit_price });
                        }
                    });
                    if (lines.length === 0) {
                        (window.UIE && window.UIE.notify ? window.UIE.notify.info("الرجاء إضافة بند واحد على الأقل.") : console.info("الرجاء إضافة بند واحد على الأقل."));
                        return;
                    }
                    const payload = {
                        [meta.partnerField]: Number(formEl.elements[meta.partnerField].value),
                        warehouse_id: Number(formEl.elements["warehouse_id"].value),
                        notes: formEl.elements["notes"].value || "",
                        items: lines,
                    };
                    if (!meta.endpoint) {
                        if (typeof meta.onSubmitData === "function") meta.onSubmitData(payload, closeModal);
                        return;
                    }
                    const res = await fetch(meta.endpoint, {
                        method: "POST",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify(payload),
                    });
                    if (!res.ok) {
                        const err = await res.json().catch(() => ({}));
                        (window.UIE && window.UIE.notify ? window.UIE.notify.info(err.error || "تعذّر حفظ المستند.") : console.info(err.error || "تعذّر حفظ المستند."));
                        return;
                    }
                    const data = await res.json().catch(() => ({}));
                    closeModal();
                    if (typeof meta.onSuccess === "function") meta.onSuccess(data);
                },
            });

            return closeModal;
        },
    };
})();
