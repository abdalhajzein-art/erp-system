const UserModal = {
    async open(id = null) {
        const url = id
            ? `/users/edit/${id}?modal=1`
            : `/users/add?modal=1`;

        try {
            // 1) جلب HTML من السيرفر
            const res = await fetch(url, {
                headers: { "X-Requested-With": "XMLHttpRequest" }
            });

            const html = await res.text();

            // 2) فتح المودال وحقن المحتوى
            UIEModal.open({
                title: id ? "تعديل مستخدم" : "إضافة مستخدم",
                body: html,
                size: "md",
                closeOnBg: true
            });

        } catch (err) {
            console.error("Modal Load Error:", err);
            UIEModal.open({
                title: "خطأ",
                body: "<div style='padding:20px;'>تعذر تحميل النموذج</div>",
                size: "sm"
            });
        }
    }
};