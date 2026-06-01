/* ============================================================
   SUPPLIER ARCHIVE MODAL — CLEAN VERSION (UIE CORE)
============================================================ */

window.SupplierArchiveModal = {

    open() {
        const tpl = document.getElementById("supplier-archive-modal-template");
        if (!tpl) {
            console.error("❌ supplier-archive-modal-template غير موجود في الصفحة");
            return;
        }

        UIEModal.open({
            title: "أرشيف الموردين",
            size: "md",
            closeOnBg: true,
            body: tpl.innerHTML,
            onOpen: () => {
                this.bindSearch();
                this.load();
            }
        });
    },

    /* -----------------------------------------
       البحث داخل الأرشيف
    ----------------------------------------- */
    bindSearch() {
        const input = document.getElementById("supplierArchiveSearch");
        if (!input) return;

        input.addEventListener("input", () => this.filter());
    },

    /* -----------------------------------------
       تحميل الموردين المؤرشفين
    ----------------------------------------- */
    load() {
        fetch("/suppliers/api/archived")
            .then(res => res.json())
            .then(data => this.render(data.items || []))
            .catch(() => this.render([]));
    },

    /* -----------------------------------------
       عرض القائمة
    ----------------------------------------- */
    render(list) {
        const container = document.getElementById("supplierArchiveList");
        const empty = document.getElementById("supplierArchiveEmpty");
        const counter = document.getElementById("supplierArchiveCount");

        if (!container) return;

        container.innerHTML = "";

        if (!list.length) {
            empty.style.display = "block";
            counter.textContent = "0";
            return;
        }

        empty.style.display = "none";
        counter.textContent = list.length;

        list.forEach(s => {
            const div = document.createElement("div");
            div.className = "uie-card uie-hover";
            div.style.padding = "12px 14px";
            div.style.marginBottom = "10px";
            div.style.display = "flex";
            div.style.justifyContent = "space-between";
            div.style.alignItems = "center";

            div.innerHTML = `
                <div>
                    <strong>${s.name}</strong><br>
                    <span style="opacity:0.7">${s.company || ""}</span>
                </div>

                <button class="uie-btn primary" onclick="SupplierArchiveModal.restore(${s.id}, this)">
                    استعادة
                </button>
            `;

            container.appendChild(div);
        });
    },

    /* -----------------------------------------
       استعادة المورد
    ----------------------------------------- */
    restore(id, btn) {
        btn.disabled = true;
        btn.textContent = "جاري...";

        fetch(`/suppliers/api/restore/${id}`, { method: "POST" })
            .then(res => res.json())
            .then(() => {
                this.load();
                if (window.suppliersListing) suppliersListing.load?.();
            });
    },

    /* -----------------------------------------
       فلترة نتائج البحث
    ----------------------------------------- */
    filter() {
        const q = document.getElementById("supplierArchiveSearch").value.toLowerCase();
        const items = document.querySelectorAll("#supplierArchiveList .uie-card");

        items.forEach(item => {
            const name = item.querySelector("strong").textContent.toLowerCase();
            item.style.display = name.includes(q) ? "flex" : "none";
        });
    }
};