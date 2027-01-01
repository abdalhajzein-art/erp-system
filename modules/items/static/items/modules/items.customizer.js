/* ============================================================
   DNA ERP — ITEMS & TERMINOLOGY CUSTOMIZER (PHASE 22)
   Lets each tenant add/edit/delete custom item fields and
   customize Arabic module labels without touching code.
============================================================ */
(function () {
    "use strict";

    function esc(s) {
        return String(s == null ? "" : s)
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;");
    }

    function notify(type, msg) {
        if (window.UIE && UIE.notify && typeof UIE.notify[type] === "function") {
            UIE.notify[type](msg);
        } else if (window.UIE && UIE.toast && typeof UIE.toast[type] === "function") {
            UIE.toast[type](msg);
        }
    }

    const TYPE_LABELS = {
        text: "نص",
        number: "رقم",
        date: "تاريخ",
        select: "قائمة خيارات"
    };

    window.ItemsCustomizer = {
        activeTab: "fields",
        fields: [],
        suggestions: [],
        labels: {},

        async open() {
            this.activeTab = "fields";
            if (!window.UIEModal || !UIEModal.open) {
                notify("error", "نافذة العرض غير جاهزة حالياً");
                return;
            }

            UIEModal.open({
                title: "⚙️ تخصيص الحقول والمسميات",
                size: "lg",
                closeOnBg: true,
                body: `<div id="dna-customizer-root" style="padding:8px 2px;color:#cbd5e1;font-size:13px;">جاري تحميل إعدادات التخصيص…</div>`,
                footer: [{ label: "إغلاق", type: "light", action: "close" }]
            });

            await this.reload();
        },

        async reload() {
            try {
                const res = await fetch("/items/api/custom-fields");
                if (!res.ok) throw new Error("http_" + res.status);
                const data = await res.json();
                this.fields = Array.isArray(data.fields) ? data.fields : [];
                this.suggestions = Array.isArray(data.suggestions) ? data.suggestions : [];
                this.labels = data.labels || {};
                this.render();
            } catch (err) {
                const root = document.getElementById("dna-customizer-root");
                if (root) {
                    root.innerHTML = `<div style="padding:16px;text-align:center;color:#fca5a5;">تعذّر تحميل إعدادات التخصيص.</div>`;
                }
            }
        },

        switchTab(tab) {
            this.activeTab = tab;
            this.render();
        },

        render() {
            const root = document.getElementById("dna-customizer-root");
            if (!root) return;

            const tabBtn = (id, text) => {
                const active = this.activeTab === id;
                const style = active
                    ? "background:rgba(34,211,238,0.18);border:1px solid #22d3ee;color:#f8fafc;"
                    : "background:rgba(15,23,42,0.65);border:1px solid rgba(148,163,184,0.22);color:#94a3b8;";
                return `<button type="button" onclick="ItemsCustomizer.switchTab('${id}')" style="padding:7px 14px;border-radius:10px;cursor:pointer;font-size:13px;font-weight:600;${style}">${text}</button>`;
            };

            root.innerHTML = `
                <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:14px;">
                    ${tabBtn("fields", "حقول الأصناف المخصّصة (" + this.fields.length + ")")}
                    ${tabBtn("labels", "مسميات النظام")}
                </div>
                ${this.activeTab === "fields" ? this.renderFieldsTab() : this.renderLabelsTab()}
            `;
        },

        renderFieldsTab() {
            const existingKeys = new Set(this.fields.map(f => f.key));
            const availSuggestions = this.suggestions.filter(s => s && s.key && !existingKeys.has(s.key));

            const rowsHtml = this.fields.length
                ? this.fields.map(f => `
                    <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;padding:9px 11px;border:1px solid rgba(148,163,184,0.16);border-radius:10px;background:rgba(15,23,42,0.55);margin-bottom:7px;">
                        <div>
                            <div style="font-weight:700;color:#f8fafc;">${esc(f.label_ar || f.key)}</div>
                            <div style="font-size:11px;color:#94a3b8;">المعرّف: <code>${esc(f.key)}</code> • النوع: ${esc(TYPE_LABELS[f.type] || f.type)}${f.options && f.options.length ? " • خيارات: " + esc(f.options.join("، ")) : ""}</div>
                        </div>
                        <button type="button" onclick="ItemsCustomizer.deleteField('${esc(f.key)}')" style="padding:5px 10px;border-radius:8px;border:1px solid rgba(239,68,68,0.4);background:rgba(239,68,68,0.12);color:#fca5a5;cursor:pointer;font-size:12px;">حذف</button>
                    </div>
                `).join("")
                : `<div style="padding:12px;border:1px dashed rgba(148,163,184,0.28);border-radius:10px;text-align:center;color:#94a3b8;margin-bottom:10px;">لا توجد حقول مخصّصة بعد. أضف أول حقل أدناه أو استورد حقلاً مقترحاً من قطاعك.</div>`;

            const sugHtml = availSuggestions.length
                ? `<div style="margin-bottom:14px;">
                    <div style="font-size:12px;color:#94a3b8;margin-bottom:6px;">حقول مقترحة من قطاع شركتك (اضغط لإضافتها فوراً):</div>
                    <div style="display:flex;flex-wrap:wrap;gap:6px;">
                        ${availSuggestions.map(s => `
                            <button type="button" onclick="ItemsCustomizer.importSuggestion('${esc(s.key)}')" style="padding:5px 10px;border-radius:999px;border:1px solid rgba(99,102,241,0.45);background:rgba(99,102,241,0.14);color:#c7d2fe;cursor:pointer;font-size:12px;">+ ${esc(s.label_ar)}</button>
                        `).join("")}
                    </div>
                </div>`
                : "";

            return `
                <div style="margin-bottom:14px;">${rowsHtml}</div>
                ${sugHtml}
                <form onsubmit="ItemsCustomizer.addField(event)" style="border-top:1px solid rgba(148,163,184,0.16);padding-top:12px;display:grid;gap:10px;">
                    <div style="font-weight:700;color:#22d3ee;font-size:13px;">إضافة حقل جديد للأصناف</div>
                    <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:8px;">
                        <input id="cf-label" class="uie-input" type="text" required placeholder="اسم الحقل بالعربية (مثال: السعرات أو تاريخ الصلاحية)">
                        <select id="cf-type" class="uie-input" onchange="const o=document.getElementById('cf-options-wrap'); if(o) o.style.display=this.value==='select'?'block':'none';">
                            <option value="text">نص</option>
                            <option value="number">رقم</option>
                            <option value="date">تاريخ</option>
                            <option value="select">قائمة خيارات</option>
                        </select>
                    </div>
                    <div id="cf-options-wrap" style="display:none;">
                        <input id="cf-options" class="uie-input" type="text" placeholder="الخيارات مفصولة بفاصلة: صغير، وسط، كبير">
                    </div>
                    <div>
                        <button type="submit" class="uie-btn primary" style="padding:8px 16px;">+ حفظ الحقل</button>
                    </div>
                </form>
            `;
        },

        renderLabelsTab() {
            const l = this.labels || {};
            return `
                <form onsubmit="ItemsCustomizer.saveLabels(event)" style="display:grid;gap:10px;">
                    <div style="font-size:12px;color:#94a3b8;">عدّل مسميات النظام لتناسب نشاط شركتك — تُطبّق فوراً على لوحة التحكم وصفحة الأصناف.</div>
                    <label style="display:grid;gap:4px;font-size:12px;">
                        <span>عنوان صفحة الأصناف</span>
                        <input id="cl-items-title" class="uie-input" type="text" value="${esc(l.items_title || "")}" placeholder="مثال: قوائم الطعام والأصناف">
                    </label>
                    <label style="display:grid;gap:4px;font-size:12px;">
                        <span>وصف صفحة الأصناف</span>
                        <input id="cl-items-subtitle" class="uie-input" type="text" value="${esc(l.items_subtitle || "")}" placeholder="وصف مختصر يظهر أسفل العنوان">
                    </label>
                    <label style="display:grid;gap:4px;font-size:12px;">
                        <span>مسمى العملاء في لوحة التحكم</span>
                        <input id="cl-customers-label" class="uie-input" type="text" value="${esc(l.customers_label || "")}" placeholder="مثال: إجمالي الضيوف والعملاء">
                    </label>
                    <label style="display:grid;gap:4px;font-size:12px;">
                        <span>مسمى الطلبات/المبيعات في لوحة التحكم</span>
                        <input id="cl-orders-label" class="uie-input" type="text" value="${esc(l.orders_label || "")}" placeholder="مثال: طلبات المطعم والتوصيل">
                    </label>
                    <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:4px;">
                        <button type="submit" class="uie-btn primary" style="padding:8px 16px;"><span class="uie-icon uie-icon-sm" data-icon="save"></span> حفظ المسميات</button>
                    </div>
                </form>
            `;
        },

        async addField(ev) {
            ev.preventDefault();
            const labelEl = document.getElementById("cf-label");
            const typeEl = document.getElementById("cf-type");
            const optEl = document.getElementById("cf-options");
            const label_ar = (labelEl && labelEl.value || "").trim();
            const type = (typeEl && typeEl.value) || "text";
            const options = (optEl && optEl.value || "")
                .split(/[,،]/)
                .map(s => s.trim())
                .filter(Boolean);

            if (!label_ar) return;
            const res = await fetch("/items/api/custom-fields", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ label_ar, type, options })
            });
            const data = await res.json();
            if (!data.ok) {
                notify("error", data.error || "تعذّر حفظ الحقل");
                return;
            }
            notify("success", "تمت إضافة الحقل المخصّص بنجاح");
            await this.reload();
        },

        async importSuggestion(key) {
            const s = this.suggestions.find(x => x.key === key);
            if (!s) return;
            const res = await fetch("/items/api/custom-fields", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    key: s.key,
                    label_ar: s.label_ar,
                    type: s.type || "text",
                    options: s.options || []
                })
            });
            const data = await res.json();
            if (!data.ok) {
                notify("error", data.error || "تعذّر إضافة الحقل المقترح");
                return;
            }
            notify("success", "تمت إضافة حقل «" + s.label_ar + "» بنجاح");
            await this.reload();
        },

        async deleteField(key) {
            const ok = window.UIE && UIE.confirm
                ? await UIE.confirm("حذف هذا الحقل المخصّص من إعدادات الشركة؟")
                : window.confirm("حذف هذا الحقل المخصّص من إعدادات الشركة؟");
            if (!ok) return;

            const res = await fetch(`/items/api/custom-fields/${encodeURIComponent(key)}`, {
                method: "DELETE"
            });
            const data = await res.json();
            if (!data.ok) {
                notify("error", data.error || "تعذّر حذف الحقل");
                return;
            }
            notify("success", "تم حذف الحقل");
            await this.reload();
        },

        async saveLabels(ev) {
            ev.preventDefault();
            const payload = {
                items_title: (document.getElementById("cl-items-title")?.value || "").trim(),
                items_subtitle: (document.getElementById("cl-items-subtitle")?.value || "").trim(),
                customers_label: (document.getElementById("cl-customers-label")?.value || "").trim(),
                orders_label: (document.getElementById("cl-orders-label")?.value || "").trim()
            };
            const res = await fetch("/items/api/custom-labels", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(payload)
            });
            const data = await res.json();
            if (!data.ok) {
                notify("error", data.error || "تعذّر حفظ المسميات");
                return;
            }
            notify("success", "تم حفظ المسميات المخصّصة — سيتم تحديث الصفحة");
            setTimeout(() => window.location.reload(), 650);
        }
    };
})();
