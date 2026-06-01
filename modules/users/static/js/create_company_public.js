document.addEventListener("DOMContentLoaded", () => {

    const form = document.querySelector("form");

    form.addEventListener("submit", (e) => {

        const legalName = form.querySelector("input[name='legal_name']").value.trim();
        const displayName = form.querySelector("input[name='display_name']").value.trim();
        const country = form.querySelector("select[name='country']").value.trim();
        const currency = form.querySelector("input[name='currency']").value.trim();
        const desc = form.querySelector("textarea[name='business_description']").value.trim();
        const email = form.querySelector("input[name='owner_email']").value.trim();
        const password = form.querySelector("input[name='owner_password']").value.trim();

        if (!legalName || !displayName || !country || !currency || !desc || !email || !password) {
            alert("الرجاء تعبئة جميع الحقول المطلوبة.");
            e.preventDefault();
            return;
        }

        // السماح بالإرسال
    });

});