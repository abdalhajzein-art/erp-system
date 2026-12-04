if (window.CURRENT_USER_ID) {
    const evt = new EventSource(`/sse/session?uid=${window.CURRENT_USER_ID}`);

    evt.onmessage = function(e) {
        // ⛔ الخادم معطّل فيه SSE → أغلق الاتصال نهائياً بلا إعادة محاولة
        if (e.data === "OFF") {
            evt.close();
            return;
        }

        if (e.data === "KILL") {

            // إظهار المودال فقط عند KILL حقيقي
            const modal = document.getElementById("force-logout-modal");
            if (modal) modal.style.display = "flex";

            let counter = 5;
            const counterSpan = document.getElementById("logout-countdown");

            const interval = setInterval(() => {
                counter--;
                if (counterSpan) counterSpan.textContent = counter;

                if (counter <= 0) {
                    clearInterval(interval);
                    window.location.href = "/auth/logout";
                }
            }, 1000);
        }
    };

    // منع الطرد عند انقطاع الاتصال العادي
    evt.onerror = function() {
        console.warn("SSE disconnected temporarily…");
        // ما منعمل أي شي هون
    };
}