/* ============================================================
   ITEMS SMART MODULE — ENTERPRISE EDITION v4
   (AI-Aware + Cleaned Name + Smart Suggestions)
============================================================ */

window.ItemsSmart = {

    /* ============================================================
       INTERNAL CACHE
    ============================================================ */
    cache: {
        autocomplete: new Map()
    },

    /* ============================================================
       NORMALIZE (Frontend Mirror of Backend normalize_name)
    ============================================================ */
    normalize(text) {
        if (!text) return "";
        text = text.trim();

        // Remove tashkeel
        text = text.replace(/[\u0617-\u061A\u064B-\u0652]/g, "");

        // Normalize hamza
        text = text.replace(/[أإآ]/g, "ا");

        // Normalize taa marbouta
        text = text.replace(/ة/g, "ه");

        // Normalize yaa/maqsoora
        text = text.replace(/ى/g, "ي");

        // Remove duplicate spaces
        text = text.replace(/\s+/g, " ");

        return text.toLowerCase();
    },

    /* ============================================================
       DEBOUNCE
    ============================================================ */
    debounce(fn, delay = 250) {
        let t;
        return (...args) => {
            clearTimeout(t);
            t = setTimeout(() => fn(...args), delay);
        };
    },

    /* ============================================================
       AUTOCOMPLETE — AI + CLEANED NAME SUPPORT
    ============================================================ */
    async updateAutocomplete(q, box, inputEl) {

        // 🔥 مهم جداً — إخفاء القائمة قبل التحديث
        box.innerHTML = "";
        box.classList.remove("active");

        if (!q || q.trim().length < 2) return;

        const normalized = this.normalize(q);

        // Cache hit
        if (this.cache.autocomplete.has(normalized)) {
            return this.renderAutocomplete(box, inputEl, this.cache.autocomplete.get(normalized));
        }

        // API call
        const data = await ItemsAPI.autocomplete(q);
        if (!data || !data.ok) return;

        const items = data.items || [];
        const cleaned = data.cleaned_name || null;

        const result = { items, cleaned };

        this.cache.autocomplete.set(normalized, result);
        this.renderAutocomplete(box, inputEl, result);
    },

    renderAutocomplete(box, inputEl, result) {
        const { items, cleaned } = result;

        let html = "";

        // 🔥 cleaned_name suggestion
        if (cleaned && cleaned !== inputEl.value.trim()) {
            html += `
                <div class="autocomplete-cleaned">
                    🔥 اقتراح ذكي: <span>${cleaned}</span>
                </div>
            `;
        }

        // Items
        if (items?.length) {
            html += items
                .slice(0, 8)
                .map(i => `<div class="autocomplete-row">${i.name}</div>`)
                .join("");
        }

        box.innerHTML = html;

        // 🔥 أهم خطوة — إظهار أو إخفاء القائمة
        if (html.trim().length > 0) {
            box.classList.add("active");
        } else {
            box.classList.remove("active");
        }

        // Click handlers
        box.querySelectorAll(".autocomplete-row").forEach(el => {
            el.onclick = () => {
                inputEl.value = el.textContent.trim();
                box.innerHTML = "";
                box.classList.remove("active");
            };
        });

        const cleanedEl = box.querySelector(".autocomplete-cleaned span");
        if (cleanedEl) {
            cleanedEl.onclick = () => {
                inputEl.value = cleanedEl.textContent.trim();
                box.innerHTML = "";
                box.classList.remove("active");
            };
        }
    },

    /* ============================================================
       ADVANCED AUTO-FILL (AI-Aware)
    ============================================================ */
    autoFill(name, root) {
        if (!name) return;

        const lower = this.normalize(name);
        const typeSelect = root.querySelector("#item-type");
        const behaviorInput = root.querySelector("#item-behavior");

        if (!typeSelect || !behaviorInput) return;

        // Auto type detection
        if (lower.includes("خدمه") || lower.includes("service")) typeSelect.value = "service";
        else if (lower.includes("اشتراك") || lower.includes("subscription")) typeSelect.value = "subscription";
        else if (lower.includes("خام") || lower.includes("raw")) typeSelect.value = "raw";
        else if (lower.includes("اصل") || lower.includes("asset")) typeSelect.value = "asset";
        else if (lower.includes("حزمه") || lower.includes("package")) typeSelect.value = "package";
        else typeSelect.value = "product";

        // Auto behavior detection
        const behaviors = [];

        if (lower.includes("صلاحية") || lower.includes("expiry")) behaviors.push("Expirable");
        if (lower.includes("دفعات") || lower.includes("batch")) behaviors.push("Batch");
        if (lower.includes("تسلسلي") || lower.includes("serial")) behaviors.push("Serial");

        if (behaviors.length && !behaviorInput.value) {
            behaviorInput.value = behaviors.join(" / ");
        }
    },

    /* ============================================================
       EVENT ENGINE — ENTERPRISE
    ============================================================ */
    initEvents() {

        // Autocomplete
        EventBus.on("item:name-autocomplete", ({ name, box, input }) => {
            this.updateAutocomplete(name, box, input);
        });

        // Auto-fill
        EventBus.on("item:auto-fill", ({ name, root }) => {
            this.autoFill(name, root);
        });
    }
};

/* ============================================================
   INIT SMART ENGINE
============================================================ */
window.ItemsSmart.initEvents();