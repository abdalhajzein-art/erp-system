/* ============================================================
   صفحة العرض الكاملة — النسخة العربية (منظّفة ومحدّثة)
============================================================ */

const viewFull = {
    init(customerId) {
        this.loadTimeline(customerId);
        this.loadFiles(customerId);
        this.initDropdown();
    },

    /* ============================================================
       تحميل سجل التواصل الكامل
    ============================================================ */
    async loadTimeline(id) {
        const container = document.getElementById("timelineContainer");
        if (!container) return;

        try {
            const res = await fetch(`/customers/api/${id}/timeline`);
            const json = await res.json();
            const items = json.items || [];

            if (!items.length) {
                container.innerHTML = `<p class="uie-empty-text">لا يوجد سجل تواصل.</p>`;
                return;
            }

            container.innerHTML = items.map(t => `
                <div class="uie-timeline-item">
                    <div class="uie-timeline-icon"><span class="uie-icon uie-icon-sm" data-icon="history"></span></div>
                    <div class="uie-timeline-content">
                        <div class="uie-timeline-title">${t.title || "بدون عنوان"}</div>
                        <div class="uie-timeline-text">${t.text || ""}</div>
                        <div class="uie-timeline-date">${t.created_at}</div>
                    </div>
                </div>
            `).join("");

        } catch (e) {
            container.innerHTML = `<p class="uie-empty-text">تعذّر تحميل سجل التواصل.</p>`;
        }
    },

    /* ============================================================
       تحميل الملفات
    ============================================================ */
    async loadFiles(id) {
        const container = document.getElementById("filesContainer");
        if (!container) return;

        try {
            const res = await fetch(`/customers/api/${id}/files`);
            const json = await res.json();
            const files = json.items || [];

            if (!files.length) {
                container.innerHTML = `<p class="uie-empty-text">لا توجد ملفات.</p>`;
                return;
            }

            container.innerHTML = files.map(f => `
                <div class="uie-file-item">
                    <div class="uie-file-icon"><span class="uie-icon uie-icon-sm" data-icon="file-text"></span></div>
                    <div class="uie-file-info">
                        <div class="uie-file-name">${f.name}</div>
                        <div class="uie-file-size">${f.size}</div>
                    </div>
                    <div class="uie-file-actions">
                        <a href="/customers/api/file/${f.id}/download" target="_blank">تحميل</a>
                    </div>
                </div>
            `).join("");

        } catch (e) {
            container.innerHTML = `<p class="uie-empty-text">تعذّر تحميل الملفات.</p>`;
        }
    },

    /* ============================================================
       DROPDOWN — فتح وإغلاق قائمة التصدير
    ============================================================ */
    initDropdown() {
        const dropdown = document.querySelector(".uie-dropdown");
        const toggle = document.querySelector(".uie-dropdown-toggle");

        if (!dropdown || !toggle) return;

        document.addEventListener("click", function (e) {
            if (toggle.contains(e.target)) {
                dropdown.classList.toggle("open");
                return;
            }

            if (!dropdown.contains(e.target)) {
                dropdown.classList.remove("open");
            }
        });
    }
};

/* ============================================================
   INIT
============================================================ */
document.addEventListener("DOMContentLoaded", () => {
    if (window.customerData) {
        viewFull.init(window.customerData.id);
    }
});