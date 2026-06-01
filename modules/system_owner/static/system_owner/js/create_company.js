document.addEventListener("DOMContentLoaded", () => {

    const form = document.querySelector(".system-owner-form");

    form.addEventListener("submit", (e) => {
        // منع الإرسال العشوائي
        // (اختياري – فقط إذا بدك تعمل validation إضافي)
        // e.preventDefault();

        // مثال بسيط على التحقق
        const legalName = form.querySelector("input[name='legal_name']").value.trim();
        const displayName = form.querySelector("input[name='display_name']").value.trim();
        const businessDescription = form.querySelector("textarea[name='business_description']").value.trim();

        if (!legalName || !displayName || !businessDescription) {
            alert("الرجاء تعبئة الحقول الأساسية.");
            e.preventDefault();
            return;
        }

        // إذا بدك تنظّم المسار تلقائياً من الوصف:
        // (اختياري – ممكن نضيفه لاحقاً)
        // const pathInput = form.querySelector("input[name='business_path']");
        // if (!pathInput.value) {
        //     pathInput.value = businessDescription.split(" ").slice(0, 4).join(" > ");
        // }

        // السماح بالإرسال
    });

});