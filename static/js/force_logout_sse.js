/* ============================================================
   الطرد الآمن (Force Logout) — قناتان حسب بيئة الاستضافة
   ------------------------------------------------------------
   • SSE_ENABLED = true  → قناة SSE فورية (الخوادم ذات العمال الكافية).
   • SSE_ENABLED = false → استقصاء خفيف كل 45 ثانية إلى /session/ping
     (بيئات العمال المحدودة مثل PythonAnywhere، حيث تحجز قناة SSE
      عاملاً دائماً لكل تبويب وتُعطّل الموقع بالكامل).
   ============================================================ */
(function () {
    if (!window.CURRENT_USER_ID) return;

    function showForceLogout() {
        const modal = document.getElementById("force-logout-modal");
        if (!modal || modal.style.display === "flex") return;
        modal.style.display = "flex";
        const counterSpan = document.getElementById("logout-countdown");
        let counter = 5;
        const interval = setInterval(() => {
            counter--;
            if (counterSpan) counterSpan.textContent = counter;
            if (counter <= 0) {
                clearInterval(interval);
                window.location.href = "/auth/logout";
            }
        }, 1000);
    }

    if (window.SSE_ENABLED) {
        const evt = new EventSource(`/sse/session?uid=${window.CURRENT_USER_ID}`);
        evt.onmessage = function (e) {
            if (e.data === "OFF") { evt.close(); startPolling(); return; }
            if (e.data === "KILL") showForceLogout();
        };
        // الانقطاع المؤقت لا يُعد طرداً — المتصفح يعيد الاتصال تلقائياً
        evt.onerror = function () { /* متجاهل */ };
        return;
    }

    startPolling();

    function startPolling() {
        if (window.__uiePingTimer) return;
        const PING_MS = 45000;
        const ping = async () => {
            try {
                const res = await fetch("/session/ping", { cache: "no-store", credentials: "same-origin" });
                const isJson = (res.headers.get("content-type") || "").includes("application/json");
                if (!res.ok || !isJson) { window.location.href = "/session/terminated"; return; }
                const data = await res.json();
                if (!data || data.ok !== true) { window.location.href = "/session/terminated"; return; }
            } catch (e) { /* خطأ شبكة عابر: لا نفعل شيئاً */ }
        };
        // لا نستقصي والتبويب مخفي — توفير موارد الخادم
        const tick = () => { if (document.visibilityState !== "hidden") ping(); };
        window.__uiePingTimer = setInterval(tick, PING_MS);
        document.addEventListener("visibilitychange", () => {
            if (document.visibilityState === "visible") ping();
        });
    }
})();
