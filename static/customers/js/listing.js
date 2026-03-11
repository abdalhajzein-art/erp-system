/* ============================================================
   CUSTOMER LISTING — UIE CALM PRO (Arabic Full Version)
   النسخة النهائية — مع دعم البريد الإلكتروني
============================================================ */

const StatusLabels = {
    active: "نشط",
    inactive: "غير نشط",
    pending: "قيد الانتظار",
    blocked: "محظور",
    deleted: "محذوف"
};

const listing = {

    items: [],
    isLoading: false,

    apiList: "/customers/api/list",

    filters: {
        search: "",
        types: [],
        dynamic: {},
        advanced: {}
    },

    _showAll: false, // ← متغير داخلي

    searchTimer: null,

    init() {
        this.box = document.getElementById("customers_list");
        this.searchInput = document.getElementById("customer_search");

        if (!this.box || !this.searchInput) return;

        this.searchInput.placeholder = "اكتب للبحث عن عميل…";

        this.searchInput.addEventListener("input", () => {
            const value = this.searchInput.value.trim();
            this.filters.search = value;

            clearTimeout(this.searchTimer);
            this.searchTimer = setTimeout(() => {
                this.load();
            }, 300);
        });

        this.render();
    },

    /* ============================================================
       LOAD RESULTS
    ============================================================ */
    load() {
        let q = (this.filters.search || "").trim();

        // 🔥 إذا كتب المستخدم "عرض الكل"
        if (q === "عرض الكل") {
            this._showAll = true;
            q = ""; // نخليه فاضي حتى لا نرسل q
        } else {
            this._showAll = false;
        }

        // 🔥 الشرط الأصلي — لكن الآن "عرض الكل" لن يمر منه
        if (q === "" && !this._showAll) {
            this.items = [];
            this.isLoading = false;
            this.render();
            return;
        }

        const params = new URLSearchParams();

        // 🔥 إذا ما طلب عرض الكل → نرسل q
        if (!this._showAll) {
            params.append("q", q);
        }

        if (this.filters.types.length > 0) {
            params.append("types", this.filters.types.join(","));
        }

        if (Object.keys(this.filters.dynamic).length > 0) {
            params.append("dynamic", JSON.stringify(this.filters.dynamic));
        }

        const adv = this.filters.advanced || {};

        if (adv.date_from) params.append("date_from", adv.date_from);
        if (adv.date_to) params.append("date_to", adv.date_to);
        if (adv.status) params.append("status", adv.status);
        if (adv.tags) params.append("tags", adv.tags);
        if (adv.city) params.append("city", adv.city);
        if (adv.last_contact) params.append("last_contact", adv.last_contact);
        if (adv.has_files) params.append("has_files", adv.has_files);

        const url = `${this.apiList}?${params.toString()}`;

        this.isLoading = true;
        this.render();

        fetch(url)
            .then(r => r.json())
            .then(data => {
                this.items = data.items || [];
                this.isLoading = false;
                this.render();
            })
            .catch(() => {
                this.items = [];
                this.isLoading = false;
                this.render();
            });
    },

    /* ============================================================
       RENDER LIST
    ============================================================ */
    render() {
        if (!this.box) return;

        const q = (this.filters.search || "").trim();

        if (q === "" && !this._showAll) {
            this.box.innerHTML = `
                <div class="customers-empty-state">
                    <div style="font-size:34px; margin-bottom:10px;">🔍</div>
                    <div style="font-weight:600; margin-bottom:4px;">ابدأ بالبحث عن عميل</div>
                    <div style="font-size:13px; color:#aaa;">اكتب اسم، رقم، أو أي جزء من البيانات</div>
                </div>
            `;
            return;
        }

        if (this.isLoading) {
            this.box.innerHTML = `
                <div class="customers-empty-state">
                    <div class="spinner"></div>
                    <div>جاري تحميل النتائج…</div>
                </div>
            `;
            return;
        }

        if (!this.items.length) {
            this.box.innerHTML = `
                <div class="customers-empty-state">
                    <div style="font-size:32px; margin-bottom:8px;">📭</div>
                    <div style="font-weight:600; margin-bottom:4px;">لا توجد نتائج مطابقة</div>
                    <div style="font-size:13px; color:#aaa;">جرّب تعديل كلمات البحث أو الفلاتر</div>
                </div>
            `;
            return;
        }

        this.box.innerHTML = "";
        this.items.forEach(c => {
            const card = this.renderCard(c);
            this.box.appendChild(card);
        });
    },

    /* ============================================================
       CARD — CLEAN PREMIUM VERSION
    ============================================================ */
    renderCard(c) {
        const div = document.createElement("div");
        div.className = "smart-line customer-row";
        div.dataset.id = c.id;

        const type = CustomerTypes[c.type];

        div.innerHTML = `
            <div class="col-name">
                <span class="name-icon">👤</span>
                <span>${c.name}</span>
            </div>

            <div class="col-type">
                <span class="type-label">${type?.label || c.type}</span>
            </div>

            <div class="col-phone">
                <span class="phone-icon">📞</span>
                <span>${c.phone || "-"}</span>
            </div>
        `;

        div.onclick = () => this.toggleDetails(div, c);

        return div;
    },

    /* ============================================================
       DETAILS BOX — مع البريد الإلكتروني
    ============================================================ */
    toggleDetails(card, c) {
        const next = card.nextElementSibling;

        if (next && next.classList.contains("customer-details-box")) {
            next.remove();
            return;
        }

        document.querySelectorAll(".customer-details-box").forEach(e => e.remove());

        const details = this.renderDetails(c);
        card.insertAdjacentElement("afterend", details);
    },

    renderDetails(c) {
        const box = document.createElement("div");
        box.className = "customer-details-box";

        let dynamic = {};
        try { dynamic = JSON.parse(c.dynamic_fields || "{}"); }
        catch { dynamic = {}; }

        const type = CustomerTypes[c.type];

        let html = "";

        const addField = (label, value) => {
            if (value && value !== "-" && value !== "") {
                html += `<div class="detail-row"><strong>${label}:</strong> <span>${value}</span></div>`;
            }
        };

        addField("النوع", type?.label || c.type);
        addField("الهاتف", c.phone);
        addField("البريد الإلكتروني", c.email);
        addField("العنوان", c.address);
        addField("الحالة", StatusLabels[c.status] || c.status);
        addField("الوسوم", c.tags);

        const fields = CustomerDynamicFields.getFieldsForType(c.type) || [];
        fields.forEach(f => {
            const value = dynamic[f.key];
            addField(f.label, value);
        });

        if (html.trim() === "") {
            html = `<div class="empty-info">لا توجد معلومات إضافية</div>`;
        }

        html += `
           <div class="details-icons" 
         style="display:flex; gap:14px; margin-top:10px;">

        <span class="icon-btn view-btn"
              style="display:inline-flex; align-items:center; gap:4px;
                     font-size:13px; cursor:pointer; color:#fff;">
            🔍 <span>التفاصيل</span>
        </span>

        <span class="icon-btn edit-btn"
              style="display:inline-flex; align-items:center; gap:4px;
                     font-size:13px; cursor:pointer; color:#fff;">
            ✏️ <span>تعديل</span>
        </span>

        <span class="icon-btn delete-btn"
              style="display:inline-flex; align-items:center; gap:4px;
                     font-size:13px; cursor:pointer; color:#ff6b6b;">
            🗑️ <span>حذف</span>
        </span>

    </div>
        `;

        box.innerHTML = html;

        box.querySelector(".view-btn").addEventListener("click", (e) => {
            e.stopPropagation();
            CustomerDetailsModal.open(c.id);
        });

        box.querySelector(".edit-btn").addEventListener("click", (e) => {
            e.stopPropagation();
            CustomerEditModal.openById(c.id);
        });

        box.querySelector(".delete-btn").addEventListener("click", (e) => {
            e.stopPropagation();

            UIEDeleteModal.afterDelete = () => {
                listing.load();
                document.querySelectorAll(".customer-details-box").forEach(e => e.remove());
            };

            UIEDeleteModal.open(c.id, c.name);
        });

        return box;
    }

}; // ← نهاية listing