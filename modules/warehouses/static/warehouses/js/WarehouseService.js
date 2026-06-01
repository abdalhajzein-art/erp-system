// ============================================================
//  WarehouseService.js
//  خدمة مركزية لجلب المستودعات + Cache + أدوات UI
//  الموقع: modules/warehouses/static/warehouses/js/WarehouseService.js
// ============================================================

window.WarehouseService = {
    _cache: {
        all: null,
        active: null,
        archived: null,
        timestamp: 0
    },

    _ttl: 5000, // 5 ثواني — يمنع تكرار الجلب

    // ------------------------------------------------------------
    //  جلب المستودعات من API (النسخة القديمة — لم تعد مستخدمة لـ getAll)
    // ------------------------------------------------------------
    async _fetch(show = "active") {
        const res = await fetch(`/api/warehouses?show=${show}`);
        const data = await res.json();

        if (!data.ok) {
            console.error("WarehouseService API Error:", data);
            return [];
        }

        return data.items || [];
    },

    // ------------------------------------------------------------
    //  جلب مع Cache (لـ active / archived فقط)
    // ------------------------------------------------------------
    async _getCached(show) {
        const now = Date.now();

        if (this._cache[show] && (now - this._cache.timestamp < this._ttl)) {
            return this._cache[show];
        }

        const items = await this._fetch(show);

        this._cache[show] = items;
        this._cache.timestamp = now;

        return items;
    },

    // ------------------------------------------------------------
    //  واجهات عامة
    // ------------------------------------------------------------
    async getActive() {
        return this._getCached("active");
    },

    async getArchived() {
        return this._getCached("archived");
    },

    // ------------------------------------------------------------
    //  🔥 النسخة الجديدة الجذرية — getAll() للدروب داون والذكاء
    // ------------------------------------------------------------
    async getAll() {
        const res = await apiGet("/api/warehouses/dropdown");
        return res.items || [];
    },

    async getById(id) {
        const res = await fetch(`/api/warehouses/${id}`);
        const data = await res.json();
        return data.ok ? data.warehouse : null;
    },

    // ------------------------------------------------------------
    //  البحث
    // ------------------------------------------------------------
    async search(query) {
        const res = await fetch(`/api/warehouses/search?q=${encodeURIComponent(query)}`);
        const data = await res.json();
        return data.ok ? data.items : [];
    },

    // ------------------------------------------------------------
    //  تعبئة Dropdown
    // ------------------------------------------------------------
    async fillSelect(selector, show = "active") {
        const el = document.querySelector(selector);
        if (!el) return;

        let items = [];

        if (show === "active") items = await this.getActive();
        else if (show === "archived") items = await this.getArchived();
        else items = await this.getAll(); // 🔥 الآن تستخدم API الصحيح

        el.innerHTML = "";

        items.forEach(w => {
            const opt = document.createElement("option");
            opt.value = w.id;
            opt.textContent = w.name;
            el.appendChild(opt);
        });
    },

    // ------------------------------------------------------------
    //  تحديث الكاش بعد إضافة/تعديل/أرشفة
    // ------------------------------------------------------------
    invalidateCache() {
        this._cache = { all: null, active: null, archived: null, timestamp: 0 };
    }
};