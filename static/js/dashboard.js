document.addEventListener("DOMContentLoaded", () => {
    const behaviorToggle = document.getElementById("behavior-toggle");
    const behaviorPanel = document.getElementById("behavior-panel");
    if (behaviorToggle && behaviorPanel) {
        behaviorToggle.addEventListener("click", () => {
            const expanded = behaviorToggle.getAttribute("aria-expanded") !== "true";
            behaviorToggle.classList.toggle("open", expanded);
            behaviorPanel.classList.toggle("open", expanded);
            behaviorToggle.setAttribute("aria-expanded", String(expanded));
        });
    }

    /* ============================================================
       Helper: Safe Setter
    ============================================================ */
    const set = (id, value) => {
        const el = document.getElementById(id);
        if (el) el.textContent = value ?? "—";
    };

    /* ============================================================
       Premium: Count‑Up Animation
    ============================================================ */
    function animateValue(el, end, duration = 600) {
        if (!el) return;
        const start = 0;
        const range = end - start;
        const startTime = performance.now();

        function update(now) {
            const progress = Math.min((now - startTime) / duration, 1);
            el.textContent = Math.floor(progress * range).toLocaleString();
            if (progress < 1) requestAnimationFrame(update);
        }

        requestAnimationFrame(update);
    }

    /* ============================================================
       Premium: Dynamic Color Intelligence
    ============================================================ */
    function colorize(el, value) {
        if (!el) return;

        if (value === 0) el.style.color = "#888";        // رمادي
        else if (value < 10) el.style.color = "#4da3ff"; // أزرق
        else el.style.color = "#4dff88";                 // أخضر
    }

    /* ============================================================
       1) KPIs الأساسية
    ============================================================ */
    async function loadKPIs() {
        try {
            const res = await fetch("/dashboard/api/kpis");
            const data = await res.json();

            const pairs = [
                ["kpi-customers", data.customers],
                ["kpi-suppliers", data.suppliers],
                ["kpi-items", data.items],
                ["kpi-inventory", data.inventory],
            ];

            pairs.forEach(([id, value]) => {
                const el = document.getElementById(id);
                if (!el) return;
                animateValue(el, Number(value || 0));
                colorize(el, Number(value || 0));
            });

            const valEl = document.getElementById("kpi-value");
            if (valEl) {
                animateValue(valEl, Number(data.value || 0));
                colorize(valEl, Number(data.value || 0));
            }

        } catch (err) {
            console.error("KPIs Error:", err);
        }
    }

    /* ============================================================
       2) Behavior Dashboard (سلوك المستخدمين)
    ============================================================ */
    async function loadBehavior() {
        const section = document.getElementById("behavior-section");
        if (!section) return;

        try {
            const res = await fetch("/api/behavior/dashboard");
            if (!res.ok) {
                throw new Error(`Behavior dashboard request failed (${res.status})`);
            }
            const data = await res.json();
            if (!data.ok) {
                throw new Error("Behavior dashboard returned an unsuccessful response");
            }

            renderRiskyUsers(data.risky_users, data.users);
            renderSensitiveUsage(data.sensitive_usage);
            renderDeniedAttempts(data.denied_attempts, data.users);
            renderChannelStats(data.channel_stats);

        } catch (err) {
            console.error("Behavior Error:", err);
            section.querySelectorAll("tbody").forEach(tbody => {
                const columns = tbody.closest("table")?.querySelectorAll("thead th").length || 1;
                tbody.innerHTML = `<tr><td colspan="${columns}" data-label="الحالة">تعذر تحميل بيانات الرقابة</td></tr>`;
            });
        }
    }

    /* ============================================================
       Render: أعلى المستخدمين خطورة
    ============================================================ */
    function renderRiskyUsers(rows, users) {
        const tbody = document.getElementById("bhv-risky-users");
        tbody.innerHTML = "";

        if (!rows.length) {
            tbody.innerHTML = `<tr><td colspan="2" data-label="الحالة">لا توجد بيانات</td></tr>`;
            return;
        }

        rows.forEach(r => {
            const user = users.find(u => u.id === r.user_id);
            tbody.innerHTML += `
                <tr>
                    <td data-label="المستخدم">${user ? user.username : "—"}</td>
                    <td data-label="درجة الخطورة"><span class="smart-dot-red"></span> ${r.risk_score}</td>
                </tr>
            `;
        });
    }

    /* ============================================================
       Render: أكثر الصلاحيات الحساسة استخدامًا
    ============================================================ */
    function renderSensitiveUsage(rows) {
        const tbody = document.getElementById("bhv-sensitive-usage");
        tbody.innerHTML = "";

        if (!rows.length) {
            tbody.innerHTML = `<tr><td colspan="2" data-label="الحالة">لا توجد بيانات</td></tr>`;
            return;
        }

        rows.forEach(r => {
            tbody.innerHTML += `
                <tr>
                    <td data-label="الصلاحية">${r.permission_code}</td>
                    <td data-label="عدد الاستخدامات">${r.count}</td>
                </tr>
            `;
        });
    }

    /* ============================================================
       Render: محاولات الوصول المرفوضة
    ============================================================ */
    function renderDeniedAttempts(rows, users) {
        const tbody = document.getElementById("bhv-denied-attempts");
        tbody.innerHTML = "";

        if (!rows.length) {
            tbody.innerHTML = `<tr><td colspan="3" data-label="الحالة">لا توجد بيانات</td></tr>`;
            return;
        }

        rows.forEach(r => {
            const user = users.find(u => u.id === r.user_id);
            tbody.innerHTML += `
                <tr>
                    <td data-label="المستخدم">${user ? user.username : "—"}</td>
                    <td data-label="الصلاحية">${r.permission_code}</td>
                    <td data-label="الوقت">${r.created_at}</td>
                </tr>
            `;
        });
    }

    /* ============================================================
       Render: تحليل حسب القناة
    ============================================================ */
    function renderChannelStats(rows) {
        const tbody = document.getElementById("bhv-channel-stats");
        tbody.innerHTML = "";

        if (!rows.length) {
            tbody.innerHTML = `<tr><td colspan="2" data-label="الحالة">لا توجد بيانات</td></tr>`;
            return;
        }

        rows.forEach(r => {
            tbody.innerHTML += `
                <tr>
                    <td data-label="القناة">${r.channel}</td>
                    <td data-label="عدد العمليات">${r.count}</td>
                </tr>
            `;
        });
    }

    /* ============================================================
       تشغيل كل شيء
    ============================================================ */
    function refreshAll() {
        loadKPIs();
        loadBehavior();
    }

    refreshAll();

    // تحديث كل 20 ثانية
    setInterval(refreshAll, 20000);

});

/* ============================================================
   Animation for dashboard boxes
============================================================ */
document.querySelectorAll(".dashboard-box").forEach(box => {
    setTimeout(() => box.classList.add("loaded"), 50);
});