/* ============================================================
   INVENTORY OPERATION MODAL — FINAL ENTERPRISE VERSION
============================================================ */

const OperationModal = {
    selectedProduct: null,
    currentOperation: null,
    isExecuting: false,

    open(opKey) {

        const opMap = {
            "in": "receiving",
            "free_receiving": "receiving",

            "out": "shipment",
            "free_issue": "shipment",

            "expiry_damage": "expiry_damage",
            "adjustment": "adjustment",
            "correction": "correction",
            "cycle_count": "cycle_count",
            "audit": "cycle_count",
            "transfer": "transfer",
            "reversal": "reversal",
        };

        this.currentOperation = opMap[opKey] || opKey;
        this.selectedProduct = null;
        this.isExecuting = false;

        UIEModal.open({
            title: this.getTitle(),
            size: "md",
            body: document.querySelector("#operation-modal-content").innerHTML,
            footer: [
                { label: "تنفيذ العملية", type: "primary", action: "none" },
                { label: "إغلاق", action: "close" }
            ],
            onOpen: () => this.onModalReady()
        });
    },

    getTitle() {
        const titleMap = {
            receiving: "إدخال (حُر) — بدون فاتورة",
            shipment: "إخراج (حُر) — بدون فاتورة",
            expiry_damage: "تلف / انتهاء صلاحية",
            adjustment: "تسوية مخزون",
            correction: "تصحيح مخزون",
            cycle_count: "جرد جزئي",
            transfer: "تحويل مستودعات",
            reversal: "عكس حركة مخزون",
        };
        return titleMap[this.currentOperation] || "عملية مخزون";
    },

    getBadgeStyle() {
        return {
            receiving:  { text: "إدخال", color: "#4ade80" },
            shipment:   { text: "إخراج", color: "#f87171" },
            expiry_damage: { text: "تلف / انتهاء", color: "#fb923c" },
            adjustment: { text: "تسوية", color: "#60a5fa" },
            correction: { text: "تصحيح", color: "#a78bfa" },
            cycle_count: { text: "جرد", color: "#facc15" },
            transfer:   { text: "تحويل", color: "#2dd4bf" },
            reversal:   { text: "عكس حركة", color: "#9ca3af" },
        }[this.currentOperation];
    },

    onModalReady() {

        this.bindFields();
        this.updateForm();

        const badge = document.querySelector("#opBadge");
        const b = this.getBadgeStyle();
        if (badge && b) {
            badge.textContent = b.text;
            badge.style.color = b.color;
        }

        WarehouseService.fillSelect("#op_warehouseSelect", "active");
        WarehouseService.fillSelect("#op_sourceWarehouse", "active");
        WarehouseService.fillSelect("#op_targetWarehouse", "active");

        const wh = document.querySelector("#op_warehouseSelect");
        if (wh) wh.onchange = () => this.fetchCurrentQty();

        const submitBtn = document.querySelector("#uie-modal-footer button");
        if (submitBtn) {
            submitBtn.addEventListener("click", () => this.submit(submitBtn));
        }

        document
            .querySelectorAll("#uie-modal-body input, #uie-modal-body select, #uie-modal-body textarea")
            .forEach(el => {
                el.addEventListener("input", () => this.resetExecutionState());
                el.addEventListener("change", () => this.resetExecutionState());
            });
    },

    resetExecutionState() {
        this.isExecuting = false;

        const btn = document.querySelector("#uie-modal-footer button");
        if (btn) {
            btn.style.opacity = "1";
            btn.style.pointerEvents = "auto";
        }
    },

    bindFields() {
        const search = document.querySelector("#op_productSearch");
        if (search) search.oninput = () => this.searchProducts();
    },

    async fetchCurrentQty() {
        const item = this.selectedProduct?.id;
        const wh = document.querySelector("#op_warehouseSelect")?.value;

        if (!item || !wh) return;

        try {
            const res = await fetch(`/api/inventory/item/${item}/${wh}`);
            const data = await res.json();

            if (data.ok) {

                const corr = document.querySelector("#op_corrCurrentQty");
                const cc = document.querySelector("#op_ccCurrentQty");

                if (corr) {
                    corr.value = data.on_hand ?? 0;
                    corr.classList.add("pulse");
                    setTimeout(() => corr.classList.remove("pulse"), 450);
                }

                if (cc) {
                    cc.value = data.on_hand ?? 0;
                    cc.classList.add("pulse");
                    setTimeout(() => cc.classList.remove("pulse"), 450);
                }
            }
        } catch (e) {
            console.error("Failed to fetch current qty", e);
        }
    },

    getPlaceholders() {
        return {
            receiving: {
                qty: "اكتب الكمية المستلمة",
                note: "سبب الإدخال (اختياري)"
            },
            shipment: {
                qty: "اكتب الكمية المصروفة",
                note: "سبب الصرف (إلزامي)"
            },
            expiry_damage: {
                qty: "اكتب الكمية التالفة",
                note: "سبب التلف"
            },
            adjustment: {
                qty: "اكتب +5 لزيادة المخزون أو -3 لإنقاصه",
                note: "سبب التسوية"
            },
            correction: {
                note: "سبب التصحيح"
            },
            cycle_count: {
                note: "سبب الجرد"
            },
            transfer: {
                qty: "اكتب الكمية المراد تحويلها",
                note: "سبب التحويل"
            },
            reversal: {
                note: "سبب عكس الحركة"
            }
        }[this.currentOperation];
    },

    updateForm() {
        const type = this.currentOperation;

        document.querySelectorAll("#uie-modal-body .op-field").forEach(f => {
            const ops = (f.dataset.op || "").split(",");
            f.style.display = ops.includes(type) ? "block" : "none";
        });

        const ph = this.getPlaceholders();

        const qtyInput = document.querySelector("#op_qtyInput");
        if (qtyInput && ph?.qty) qtyInput.placeholder = ph.qty;

        const note = document.querySelector("#op_reasonInput");
        if (note && ph?.note) note.placeholder = ph.note;

        document.querySelector("#op_opResultSection").classList.add("hidden");
    },

    async searchProducts() {
        const q = document.querySelector("#op_productSearch").value.trim();
        const box = document.querySelector("#op_productResults");

        if (!q) {
            box.style.display = "none";
            return;
        }

        const res = await fetch(`/api/inventory/items/search?q=${encodeURIComponent(q)}`);
        const data = await res.json();

        box.innerHTML = "";

        (data.items || []).forEach(p => {
            const div = document.createElement("div");
            div.textContent = p.name;
            div.className = "autocomplete-item";
            div.onclick = () => {
                document.querySelector("#op_productSearch").value = p.name;
                this.selectedProduct = p;
                box.style.display = "none";
                this.fetchCurrentQty();
            };
            box.appendChild(div);
        });

        box.style.display = "block";
    },

    buildPayload() {
        const op = this.currentOperation;
        const payload = { operation: op };

        if ([
            "receiving","shipment","expiry_damage",
            "adjustment","correction","cycle_count","transfer"
        ].includes(op)) {
            payload.item_id = this.selectedProduct?.id || null;
            payload.warehouse_id = document.querySelector("#op_warehouseSelect")?.value || null;
        }

        if ([
            "receiving","shipment","expiry_damage",
            "adjustment","transfer"
        ].includes(op)) {
            payload.qty = Number(document.querySelector("#op_qtyInput")?.value || 0);
        }

        if (op === "correction") {
            payload.current_qty = Number(document.querySelector("#op_corrCurrentQty")?.value || 0);
            payload.target_qty = Number(document.querySelector("#op_corrTargetQty")?.value || 0);
        }

        if (op === "cycle_count") {
            payload.current_qty = Number(document.querySelector("#op_ccCurrentQty")?.value || 0);
            payload.target_qty = Number(document.querySelector("#op_ccTargetQty")?.value || 0);
        }

        if (op === "transfer") {
            payload.from_warehouse_id = document.querySelector("#op_sourceWarehouse")?.value || null;
            payload.to_warehouse_id = document.querySelector("#op_targetWarehouse")?.value || null;
        }

        if (op === "reversal") {
            payload.movement_id = Number(document.querySelector("#op_movementId")?.value || 0);
        }

        if (["receiving","shipment","adjustment","correction","cycle_count","reversal"].includes(op)) {
            payload.note = document.querySelector("#op_reasonInput")?.value || null;
        }

        return payload;
    },

    async submit(btn) {

        if (this.isExecuting) return;
        this.isExecuting = true;

        if (btn) {
            btn.style.opacity = "0.5";
            btn.style.pointerEvents = "none";
        }

        const payload = this.buildPayload();

        if (["shipment"].includes(this.currentOperation)) {
            if (!payload.note || payload.note.trim() === "") {
                this.showError("يجب كتابة ملاحظات لهذه العملية.");
                this.resetExecutionState();
                return;
            }
        }

        try {
            const res = await fetch("/api/inventory/operations/execute", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                credentials: "include",
                body: JSON.stringify(payload),
            });

            const data = await res.json();

            if (!res.ok || data.ok === false) {
                throw new Error(data.error || "فشل تنفيذ العملية");
            }

            this.showResult(data);

        } catch (err) {
            this.showError(err.message || "حدث خطأ غير متوقع");
        }
    },

    showResult(data) {
        const result = document.querySelector("#op_opResultSection");
        const content = document.querySelector("#op_opResultContent");

        if (!result || !content) return;

        result.classList.remove("hidden");

        const opNames = {
            receiving: "إدخال (حُر)",
            shipment: "إخراج (حُر)",
            expiry_damage: "تلف / انتهاء صلاحية",
            adjustment: "تسوية مخزون",
            correction: "تصحيح مخزون",
            cycle_count: "جرد جزئي",
            transfer: "تحويل مستودعات",
            reversal: "عكس حركة"
        };

        const op = opNames[data.details.operation] || "عملية مخزون";

        const itemName =
            this.selectedProduct?.name ||
            data.details.item_name ||
            data.details.item_id;

        const warehouseSelect = document.querySelector("#op_warehouseSelect");
        const warehouseName =
            warehouseSelect?.selectedOptions?.[0]?.textContent ||
            data.details.warehouse_name ||
            data.details.warehouse_id;

        const qty = data.details.qty;
        const note = data.details.note;

        content.innerHTML = `
            <div style="
                background:#1f2124;
                padding:18px;
                border-radius:14px;
                border:1px solid #2c2d31;
                line-height:1.9;
                font-size:15px;
                color:#e6e6e7;
                box-shadow:0 0 12px rgba(0,0,0,0.25);
            ">
                <div style="font-size:18px; font-weight:bold; margin-bottom:12px; color:#4ade80;">
                    ✔ تم تنفيذ العملية بنجاح
                </div>

                <div><strong>نوع العملية:</strong> ${op}</div>
                <div><strong>الصنف:</strong> ${itemName}</div>
                <div><strong>المستودع:</strong> ${warehouseName}</div>
                ${qty ? `<div><strong>الكمية:</strong> ${qty}</div>` : ""}
                ${note ? `<div><strong>الملاحظات:</strong> ${note}</div>` : ""}
            </div>
        `;
    },

    showError(message) {
        const result = document.querySelector("#op_opResultSection");
        const content = document.querySelector("#op_opResultContent");

        if (!result || !content) return;

        result.classList.remove("hidden");

        content.innerHTML = `
            <div style="
                background:#2a1f1f;
                padding:16px;
                border-radius:14px;
                border:1px solid #3a2626;
                color:#f87171;
                line-height:1.8;
                font-size:15px;
            ">
                ❌ ${message}
            </div>
        `;
    }
};

function openInventoryOperationModal(opKey) {
    OperationModal.open(opKey);
}