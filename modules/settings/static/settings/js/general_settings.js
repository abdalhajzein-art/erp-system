/* ============================================================
   إعدادات النظام العامة — حفظ صامت عبر /api/settings/general
   (أعيد إنشاؤه: كان الملف مفقوداً فزر الحفظ لا يعمل)
============================================================ */
(function () {
    const form = document.getElementById("generalSettingsForm");
    if (!form) return;

    form.addEventListener("submit", async (e) => {
        e.preventDefault();
        const btn = document.getElementById("saveBtn");
        const payload = {
            system_name: (document.getElementById("system_name") || {}).value || "",
            language: (document.getElementById("language") || {}).value || "ar",
            timezone: (document.getElementById("timezone") || {}).value || "Asia/Damascus",
        };
        const original = btn ? btn.textContent : "";
        if (btn) { btn.disabled = true; btn.textContent = "جارٍ الحفظ…"; }
        try {
            const csrf = (document.querySelector('meta[name="csrf-token"]') || {}).content || "";
            const res = await fetch("/api/settings/general", {
                method: "PUT",
                credentials: "same-origin",
                headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf },
                body: JSON.stringify(payload),
            });
            const data = await res.json().catch(() => ({}));
            if (res.ok && data.ok !== false) {
                if (window.UIE && UIE.toast) UIE.toast.success("تم حفظ الإعدادات العامة");
                else if (btn) btn.textContent = "✔ تم الحفظ";
            } else {
                throw new Error(data.error || "save_failed");
            }
        } catch (err) {
            if (window.UIE && UIE.toast) UIE.toast.error("تعذّر حفظ الإعدادات — حاول مجدداً");
            else if (btn) btn.textContent = "✖ تعذّر الحفظ";
        } finally {
            if (btn) { btn.disabled = false; setTimeout(() => { btn.textContent = original || "حفظ"; }, 1800); }
        }
    });
})();
