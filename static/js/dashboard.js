/* ============================================================
   1) السلوك القديم (يبقى كما هو)
============================================================ */
document.addEventListener("DOMContentLoaded", () => {
    const rows = document.querySelectorAll(".recent-table tbody tr");

    rows.forEach(row => {
        row.addEventListener("click", () => {
            row.classList.add("row-active");
            setTimeout(() => row.classList.remove("row-active"), 150);
        });
    });
});


/* ============================================================
   2) Polyfill لدعم SSE مع Cookies (ضروري لـ login_required)
============================================================ */
class EventSourceWithCredentials {
    constructor(url) {
        this.url = url;
        this.es = null;
        this.onmessage = null;
        this.onerror = null;
        this.connect();
    }

    connect() {
        try {
            this.es = new EventSource(this.url, { withCredentials: true });
        } catch (e) {
            console.error("EventSource init error:", e);
            return;
        }

        this.es.onmessage = (e) => {
            if (this.onmessage) this.onmessage(e);
        };

        this.es.onerror = (e) => {
            if (this.onerror) this.onerror(e);

            // إعادة الاتصال تلقائيًا بعد 3 ثواني
            setTimeout(() => this.connect(), 3000);
        };
    }
}


/* ============================================================
   3) Live KPI — SSE
============================================================ */

console.log("Dashboard JS Loaded — SSE Live KPIs Enabled");

// دالة تحديث العدادات
function applyKPIs(data) {
    const c = document.querySelector("[data-kpi-customers]");
    if (c) c.textContent = data.customers;

    const s = document.querySelector("[data-kpi-suppliers]");
    if (s) s.textContent = data.suppliers;

    const i = document.querySelector("[data-kpi-items]");
    if (i) i.textContent = data.items;

    const inv = document.querySelector("[data-kpi-inventory]");
    if (inv) inv.textContent = data.inventory;

    const v = document.querySelector("[data-kpi-value]");
    if (v) v.textContent = data.value;
}

// تشغيل SSE
function startSSE() {
    const source = new EventSourceWithCredentials("/dashboard/stream/kpis");

    source.onmessage = (event) => {
        try {
            const data = JSON.parse(event.data);
            applyKPIs(data);
        } catch (err) {
            console.error("SSE Parse Error:", err);
        }
    };

    source.onerror = (err) => {
        console.error("SSE Connection Error:", err);
    };
}

// تشغيل SSE فورًا
startSSE();