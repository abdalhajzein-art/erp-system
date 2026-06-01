/* ============================================================
   ITEMS API — ENTERPRISE EDITION v4
   (Unified Response + Intelligence-Aware)
============================================================ */

window.ItemsAPI = {

    /* ============================================================
       INTERNAL CONFIG
    ============================================================ */
    _timeout: 12000,
    _maxRetries: 2,

    _delay(ms) {
        return new Promise(res => setTimeout(res, ms));
    },

    _withTimeout(promise, ms) {
        return Promise.race([
            promise,
            new Promise((_, reject) =>
                setTimeout(() => reject(new Error("timeout")), ms)
            )
        ]);
    },

    /* ============================================================
       RESPONSE NORMALIZATION (v4)
       يدعم:
       - ok
       - duplicate
       - exact_match
       - similar_matches
       - cleaned_name
       - existing_item
============================================================ */
    _normalizeResponse(data) {
        if (!data) return { ok: false, error: "empty_response" };

        // Explicit ok
        if (data.ok === true) return data;

        // Success
        if (data.status === "success") return { ...data, ok: true };

        // Duplicate (new engine)
        if (
            data.status === "duplicate" ||
            data.duplicate === true ||
            data.exact_match ||
            (data.similar_matches && data.similar_matches.length)
        ) {
            return {
                ...data,
                ok: false,
                duplicate: true,
                exact_match: data.exact_match || false,
                similar_matches: data.similar_matches || [],
                cleaned_name: data.cleaned_name || null,
                existing_item: data.existing_item || null
            };
        }

        // Error
        if (data.status === "error") return { ...data, ok: false };

        return data;
    },

    /* ============================================================
       REQUEST WRAPPER (RETRY + TIMEOUT)
    ============================================================ */
    async request(url, options = {}) {
        let attempt = 0;

        while (attempt <= this._maxRetries) {
            try {
                const res = await this._withTimeout(
                    fetch(url, {
                        headers: { "Content-Type": "application/json" },
                        ...options
                    }),
                    this._timeout
                );

                const contentType = res.headers.get("Content-Type") || "";
                if (!contentType.includes("application/json")) {
                    return { ok: false, error: "invalid_json" };
                }

                const data = await res.json();
                return this._normalizeResponse(data);

            } catch (err) {
                if (attempt < this._maxRetries) {
                    await this._delay(300 * (attempt + 1));
                    attempt++;
                    continue;
                }
                return { ok: false, error: err.message || "network_error" };
            }
        }
    },

    /* ============================================================
       CRUD
    ============================================================ */
    list() {
        return this.request(`/items/api/list`);
    },

    get(id) {
        return this.request(`/items/api/get/${id}`);
    },

    create(payload) {
        return this.request(`/items/api/add`, {
            method: "POST",
            body: JSON.stringify(payload)
        });
    },

    createFast(payload) {
        return this.request(`/items/api/create-fast`, {
            method: "POST",
            body: JSON.stringify(payload)
        });
    },

    createBulk(items) {
        return this.request(`/items/api/bulk-create`, {
            method: "POST",
            body: JSON.stringify(items)
        });
    },

    createSmart(payload) {
        return this.request(`/items/api/create-smart`, {
            method: "POST",
            body: JSON.stringify(payload)
        });
    },

    update(id, payload) {
        return this.request(`/items/api/update/${id}`, {
            method: "PUT",
            body: JSON.stringify(payload)
        });
    },

    delete(id) {
        return this.request(`/items/api/delete/${id}`, {
            method: "DELETE"
        });
    },
    /* ============================================================
       NEXT CODE (Auto‑Increment Preview)
    ============================================================ */
    nextCode() {
        return this.request(`/items/api/next-code`);
    },
    /* ============================================================
       ARCHIVE / RESTORE / RECYCLE
    ============================================================ */
    archive(id) {
        return this.request(`/items/api/archive/${id}`, { method: "POST" });
    },

    restore(id) {
        return this.request(`/items/api/restore/${id}`, { method: "POST" });
    },

    recycle(id) {
        return this.request(`/items/api/recycle/${id}`, { method: "POST" });
    },

    recycleRestore(id) {
        return this.request(`/items/api/restore/${id}`, { method: "POST" });
    },

    purge(id) {
        return this.request(`/items/api/purge/${id}`, { method: "POST" });
    },

    purgeAll() {
        return this.request(`/items/api/purge-all`, { method: "POST" });
    },

    archiveBulk(payload) {
        return this.request(`/items/api/archive-bulk`, {
            method: "POST",
            body: JSON.stringify(payload || {})
        });
    },
    restoreAllFromArchive() {
    return this.request(`/items/api/archive/restore-all`, { method: "POST" });
},

restoreAllFromRecycle() {
    return this.request(`/items/api/recycle/restore-all`, { method: "POST" });
},

archiveSendAllToRecycle() {
    return this.request(`/items/api/archive/send-all-to-recycle`, { method: "POST" });
},

    /* ============================================================
       FULLVIEW
    ============================================================ */
    fullview(id) {
        return this.request(`/items/api/full/${id}`);
    },

    details(id) {
        return this.request(`/items/api/details/${id}`);
    },

    stats(id) {
        return this.request(`/items/api/stats/${id}`);
    },

    lastOrders(id) {
        return this.request(`/items/api/last-orders/${id}`);
    },

    suppliers(id) {
        return this.request(`/items/api/suppliers/${id}`);
    },

    warehouses(id) {
        return this.request(`/items/api/warehouses/${id}`);
    },

    prices(id) {
        return this.request(`/items/api/prices/${id}`);
    },

    /* ============================================================
       SEARCH (v4)
       متوافق مع:
       - normalized_search
       - quick_search
       - autocomplete (cleaned_name)
============================================================ */
    search(q = "", type = "any", behavior = "any") {
        const params = new URLSearchParams({
            query: q,
            type_filter: type,
            behavior_filter: behavior
        });
        return this.request(`/items/api/search?${params}`);
    },

    searchPaginated(q, type, behavior, status, page, page_size) {
        const params = new URLSearchParams({
            query: q,
            type_filter: type,
            behavior_filter: behavior,
            page,
            page_size
        });
        return this.request(`/items/api/search_paginated?${params}`);
    },

    showAllPaginated(page = 1, page_size = 100) {
        return this.request(
            `/items/api/show_all_paginated?page=${page}&page_size=${page_size}`
        );
    },

    autocomplete(q) {
        return this.request(`/items/api/autocomplete?q=${encodeURIComponent(q)}`);
    },

    normalizedSearch(q) {
        return this.request(`/items/api/normalized_search?q=${encodeURIComponent(q)}`);
    },

    quickSearch(q) {
        return this.request(`/items/api/quick-search?q=${encodeURIComponent(q)}`);
    },

    /* ============================================================
       DUPLICATE CHECK (v4)
============================================================ */
    checkDuplicate(name) {
        return this.request(`/items/api/check_duplicate?name=${encodeURIComponent(name)}`);
    },

    /* ============================================================
       UNITS
    ============================================================ */
    listUnits(itemId) {
        return this.request(`/items/api/unit/list/${itemId}`);
    },

    addUnit(itemId, payload) {
        return this.request(`/items/api/unit/add/${itemId}`, {
            method: "POST",
            body: JSON.stringify(payload)
        });
    },

    deleteUnit(unitId) {
        return this.request(`/items/api/unit/delete/${unitId}`, {
            method: "DELETE"
        });
    },

    /* ============================================================
       ATTRIBUTES
    ============================================================ */
    listAttributes(itemId) {
        return this.request(`/items/api/attribute/list/${itemId}`);
    },

    addAttribute(itemId, payload) {
        return this.request(`/items/api/attribute/add/${itemId}`, {
            method: "POST",
            body: JSON.stringify(payload)
        });
    },

    deleteAttribute(attrId) {
        return this.request(`/items/api/attribute/delete/${attrId}`, {
            method: "DELETE"
        });
    },

    /* ============================================================
       REPORT + KPI
    ============================================================ */
    report(filters = {}) {
        const params = new URLSearchParams(filters).toString();
        return this.request(`/items/api/report?${params}`);
    },

    kpi() {
        return this.request(`/items/api/kpi/items`);
    }
};