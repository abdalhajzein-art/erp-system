// ============================================================
//  UIGlobalEdit — المودال الجلوبال الديناميكي
//  يدعم كل الكيانات: po, item, supplier, warehouse, ...
// ============================================================

window.UIGlobalEdit = {
    overlay: null,
    modal: null,
    entity: null,
    id: null,

    // --------------------------------------------------------
    // إنشاء المودال
    // --------------------------------------------------------
    createModal() {
        const old = document.getElementById("UIGlobalEditOverlay");
        if (old) old.remove();

        const wrapper = document.createElement("div");
        wrapper.id = "UIGlobalEditOverlay";
        wrapper.className = "global-edit-modal";

        wrapper.innerHTML = `
            <div class="global-edit-modal-content">

                <!-- التبويبات -->
                <div id="UIGlobalTabs"></div>

                <!-- المحتوى -->
                <div class="ge-content" id="UIGlobalContent">
                    <div class="p-5 text-center text-muted">
                        <div class="spinner-border"></div>
                        <div class="mt-3">جارٍ التحميل...</div>
                    </div>
                </div>

                <!-- الأزرار -->
                <div class="ge-actions">
                    <button class="uie-btn light" id="UIGlobalClose">إغلاق</button>
                    <button class="uie-btn primary" id="UIGlobalSave">حفظ</button>
                </div>

            </div>
        `;

        document.body.appendChild(wrapper);

        this.overlay = wrapper;
        this.modal = wrapper.querySelector(".global-edit-modal-content");

        document.getElementById("UIGlobalClose").onclick = () => this.close();
    },

    // --------------------------------------------------------
    // فتح المودال
    // --------------------------------------------------------
    open(entity, id) {
        this.entity = entity;
        this.id = id;

        this.createModal();
        this.overlay.style.display = "flex";
        document.body.classList.add("modal-open");

        this.loadContent();
    },

    // --------------------------------------------------------
    // إغلاق المودال
    // --------------------------------------------------------
    close() {
        if (this.overlay) this.overlay.remove();
        document.body.classList.remove("modal-open");
    },

    // --------------------------------------------------------
    // تحميل HTML من السيرفر
    // --------------------------------------------------------
    loadContent() {
        fetch(`/global-edit-modal/${this.entity}/${this.id}`)
            .then(res => res.text())
            .then(html => {
                const content = document.getElementById("UIGlobalContent");
                if (!content) return;

                content.innerHTML = html;

                // تحميل سكربت الكيان ديناميكيًا
                this.loadEntityScript();

                // تشغيل سكربت الكيان بعد تحميله
                setTimeout(() => this.initEntityScripts(), 50);

                // تفعيل التبويبات للـ PO فقط
                if (this.entity === "po") {
                    this.initTabs();
                }

                // زر الحفظ
                this.initSaveButton();
            })
            .catch(err => {
                const content = document.getElementById("UIGlobalContent");
                if (content) {
                    content.innerHTML =
                        `<div class="p-5 text-danger text-center">خطأ في تحميل البيانات</div>`;
                }
                console.error("UIGlobalEdit load error:", err);
            });
    },

    // --------------------------------------------------------
    // تحميل سكربت الكيان ديناميكيًا
    // --------------------------------------------------------
    loadEntityScript() {
        const map = {
            po: "/static/purchase_orders/js/po_edit_modal.js",
            item: "/static/purchase_orders/js/item_edit_modal.js",
            supplier: "/static/purchase_orders/js/supplier_edit_modal.js",
            warehouse: "/static/purchase_orders/js/warehouse_edit_modal.js"
        };

        const src = map[this.entity];
        if (!src) return;

        const script = document.createElement("script");
        script.src = src + "?v=" + Date.now(); // منع الكاش
        document.body.appendChild(script);
    },

    // --------------------------------------------------------
    // تشغيل سكربتات الكيان
    // --------------------------------------------------------
    initEntityScripts() {
        const map = {
            po: "POEditModal",
            item: "ItemEditInit",
            supplier: "SupplierEditInit",
            warehouse: "WarehouseEditInit"
        };

        const fnName = map[this.entity];
        const fn = window[fnName];

        if (fn && typeof fn.init === "function") {
            fn.init(this.id, this.overlay);
        }
    },

    // --------------------------------------------------------
    // تفعيل التبويبات
    // --------------------------------------------------------
    initTabs() {
        const root = document.getElementById("UIGlobalContent");
        if (!root) return;

        const tabs = root.querySelectorAll(".ge-tab");
        const panes = root.querySelectorAll(".ge-pane");

        if (!tabs.length || !panes.length) return;

        tabs.forEach(tab => {
            tab.onclick = () => {
                const target = tab.dataset.target;

                tabs.forEach(t => t.classList.remove("active"));
                panes.forEach(p => p.classList.remove("active"));

                tab.classList.add("active");
                const pane = root.querySelector(`#${target}`);
                if (pane) pane.classList.add("active");
            };
        });

        tabs[0].click();
    },

    // --------------------------------------------------------
    // زر الحفظ — يطلق حدث عام
    // --------------------------------------------------------
    initSaveButton() {
        const btn = document.getElementById("UIGlobalSave");
        if (!btn) return;

        btn.onclick = () => {
            const event = new CustomEvent("UIGlobalSave", {
                detail: {
                    entity: this.entity,
                    id: this.id,
                    overlay: this.overlay
                }
            });

            document.dispatchEvent(event);
        };
    }
};