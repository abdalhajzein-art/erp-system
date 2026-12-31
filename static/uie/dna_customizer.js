/* ============================================================
   DNA ERP — UNIFIED CUSTOM FIELDS STUDIO (PHASE 26)
   Reusable across items, customers, suppliers, and sales_orders.
============================================================ */
(function () {
    "use strict";

    function esc(s) {
        return String(s == null ? "" : s)
            .replace(/&/g, "&amp;").replace(/</g, "&lt;")
            .replace(/>/g, "&gt;").replace(/"/g, "&quot;");
    }

    function notify(type, msg) {
        if (window.UIE && UIE.notify && typeof UIE.notify[type] === "function") {
            UIE.notify[type](msg);
        } else if (window.UIE && UIE.toast && typeof UIE.toast[type] === "function") {
            UIE.toast[type](msg);
        }
    }

    const MODULE_TITLES = {
        items: "الأصناف والمنتجات",
        customers: "العملاء",
        suppliers: "الموردين",
        sales_orders: "أوامر البيع"
    };

    const TYPE_LABELS = {
        text: "نص",
        number: "رقم",
        date: "تاريخ",
        select: "قائمة خيارات"
    };

    window.DNACustomizer = {
        module: "customers",
        fields: [],

        async open(moduleName) {
            this.module = moduleName || "customers";
            if (!window.UIEModal || !UIEModal.open) {
                notify("error", "نافذة التخصيص غير جاهزة حالياً");
                return;
            }
            const title = MODULE_TITLES[this.module] || this.module;
            UIEModal.open({
                title: `⚙️ تخصيص حقول ${title}`,
                size: "lg",
                closeOnBg: true,
                body: `<div id="dna-uni-cf-root" style="padding:8px;color:#cbd5e1;font-size:13px;">جاري تحميل الحقول…</div>`,
                footer: [{ label: "إغلاق", type: "light", action: "close" }]
            });
            await this.reload();
        },

        async reload() {
            const root = document.getElementById("dna-uni-cf-root");
            try {
                const res = await fetch(`/settings/api/custom-fields/${encodeURIComponent(this.module)}`);
                if (!res.ok) throw new Error("http_" + res.status);
                const data = await res.json();
                this.fields = Array.isArray(data.fields) ? data.fields : [];
                this.render();
            } catch (err) {
                if (root) root.innerHTML = `<div style="padding:14px;color:#fca5a5;">تعذّر تحميل الحقول المخصّصة.</div>`;
            }
        },

        render() {
            const root = document.getElementById("dna-uni-cf-root");
            if (!root) return;

            const rows = this.fields.length
                ? this.fields.map(f => `
                    <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;padding:9px 11px;border:1px solid rgba(148,163,184,0.16);border-radius:10px;background:rgba(15,23,42,0.55);margin-bottom:7px;">
                        <div>
                            <div style="font-weight:700;color:#f8fafc;">${esc(f.label_ar || f.key)}</div>
                            <div style="font-size:11px;color:#94a3b8;">المعرّف: <code>${esc(f.key)}</code> • النوع: ${esc(TYPE_LABELS[f.type] || f.type)}${f.options && f.options.length ? " • خيارات: " + esc(f.options.join("، ")) : ""}</div>
                        </div>
                        <button type="button" onclick="DNACustomizer.remove('${esc(f.key)}')" style="padding:5px 10px;border-radius:8px;border:1px solid rgba(239,68,68,0.4);background:rgba(239,68,68,0.12);color:#fca5a5;cursor:pointer;font-size:12px;">حذف</button>
                    </div>
                `).join("")
                : `<div style="padding:12px;border:1px dashed rgba(148,163,184,0.28);border-radius:10px;text-align:center;color:#94a3b8;margin-bottom:10px;">لا توجد حقول مخصّصة مضافة لهذا القسم بعد.</div>`;

            root.innerHTML = `
                <div style="margin-bottom:14px;">${rows}</div>
                <form onsubmit="DNACustomizer.add(event)" style="border-top:1px solid rgba(148,163,184,0.16);padding-top:12px;display:grid;gap:10px;">
                    <div style="font-weight:700;color:#22d3ee;font-size:13px;">إضافة حقل مخصّص جديد</div>
                    <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:8px;">
                        <input id="uni-cf-label" class="uie-input" type="text" required placeholder="اسم الحقل بالعربية">
                        <select id="uni-cf-type" class="uie-input" onchange="const o=document.getElementById('uni-cf-opts-wrap'); if(o) o.style.display=this.value==='select'?'block':'none';">
                            <option value="text">نص</option>
                            <option value="number">رقم</option>
                            <option value="date">تاريخ</option>
                            <option value="select">قائمة خيارات</option>
                        </select>
                    </div>
                    <div id="uni-cf-opts-wrap" style="display:none;">
                        <input id="uni-cf-opts" class="uie-input" type="text" placeholder="الخيارات مفصولة بفاصلة: أ، ب، ج">
                    </div>
                    <div>
                        <button type="submit" class="uie-btn primary" style="padding:8px 16px;">+ حفظ الحقل</button>
                    </div>
                </form>
            `;
        },

        async add(ev) {
            ev.preventDefault();
            const label_ar = (document.getElementById("uni-cf-label")?.value || "").trim();
            const type = document.getElementById("uni-cf-type")?.value || "text";
            const options = (document.getElementById("uni-cf-opts")?.value || "")
                .split(/[,،]/).map(x => x.trim()).filter(Boolean);
            if (!label_ar) return;
            const res = await fetch(`/settings/api/custom-fields/${encodeURIComponent(this.module)}`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ label_ar, type, options })
            });
            const data = await res.json();
            if (!res.ok || !data.ok) {
                notify("error", data.error || "تعذّر حفظ الحقل");
                return;
            }
            notify("success", "تم حفظ الحقل المخصّص بنجاح");
            await this.reload();
        },

        async remove(key) {
            const ok = window.UIE && UIE.confirm
                ? await UIE.confirm("حذف هذا الحقل المخصّص؟")
                : window.confirm("حذف هذا الحقل المخصّص؟");
            if (!ok) return;
            const res = await fetch(`/settings/api/custom-fields/${encodeURIComponent(this.module)}/${encodeURIComponent(key)}`, {
                method: "DELETE"
            });
            const data = await res.json();
            if (!res.ok || !data.ok) {
                notify("error", data.error || "تعذّر حذف الحقل");
                return;
            }
            notify("success", "تم حذف الحقل");
            await this.reload();
        }
    };
})();
