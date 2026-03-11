/* ============================================================
   FULLVIEW MODAL — JS مستقل عن ملف المنتجات
============================================================ */

/* فتح العرض الكامل */
function openItemFullView(id) {
    const modal = document.getElementById("item-fullview-modal");
    const body = document.getElementById("item-fullview-body");

    // حفظ ID العنصر عالمياً
    window.currentItemId = id;

    // عرض المودال
    modal.style.display = "flex";

    // نص تحميل مبدئي
    body.innerHTML = "<div class='loading'>جاري التحميل...</div>";

    // تحميل صفحة التفاصيل
    fetch(`/items/details_modal/${id}`)
        .then(res => res.text())
        .then(html => {
            body.innerHTML = html;

            // تفعيل التبويبات بعد تحميل المحتوى
            initTabs();

            // تفعيل التحرير
            initInlineEditing();

            // تفعيل السلوكيات
            initBehaviorToggles();
        })
        .catch(err => {
            console.error("FULLVIEW ERROR:", err);
            body.innerHTML = "<div class='error'>تعذّر تحميل التفاصيل</div>";
        });
}

/* إغلاق العرض الكامل */
function closeItemFullView() {
    const modal = document.getElementById("item-fullview-modal");
    const body = document.getElementById("item-fullview-body");

    modal.style.display = "none";
    body.innerHTML = "";
}

/* ============================================================
   تفعيل التبويبات بعد تحميل HTML
============================================================ */
function initTabs() {
    const tabs = document.querySelectorAll(".uie-tabs-header .tab");
    const contents = document.querySelectorAll(".tab-content");

    if (!tabs.length) return;

    tabs.forEach(btn => {
        btn.addEventListener("click", () => {
            tabs.forEach(t => t.classList.remove("active"));
            contents.forEach(c => c.classList.remove("active"));

            btn.classList.add("active");
            document.getElementById(btn.dataset.tab).classList.add("active");
        });
    });
}

/* ============================================================
   INLINE EDITING — تحرير مباشر
============================================================ */
function initInlineEditing() {
    document.querySelectorAll("[data-editable]").forEach(el => {
        el.addEventListener("click", () => {
            if (el.classList.contains("editing")) return;

            const original = el.innerText.trim();
            const key = el.dataset.editable;

            el.classList.add("editing");
            el.innerHTML = `<input type="text" value="${original}" class="edit-input">`;

            const input = el.querySelector("input");
            input.focus();

            input.addEventListener("blur", () => saveEdit(el, key, input.value));
            input.addEventListener("keydown", e => {
                if (e.key === "Enter") saveEdit(el, key, input.value);
                if (e.key === "Escape") cancelEdit(el, original);
            });
        });
    });
}

function cancelEdit(el, original) {
    el.classList.remove("editing");
    el.innerText = original;
}

function saveEdit(el, key, value) {
    const itemId = window.currentItemId;

    fetch(`/items/api/update-full/${itemId}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ [key]: value })
    })
    .then(res => res.json())
    .then(data => {
        el.classList.remove("editing");
        el.innerText = value;
    })
    .catch(err => {
        console.error(err);
        cancelEdit(el, el.innerText);
    });
}

/* ============================================================
   BEHAVIOR TOGGLES — تفعيل/تعطيل السلوكيات
============================================================ */
function initBehaviorToggles() {
    document.querySelectorAll("[data-toggle]").forEach(flag => {
        flag.addEventListener("click", () => {
            const itemId = window.currentItemId;
            const key = flag.dataset.toggle.split(":")[1];
            const newValue = !flag.classList.contains("active");

            fetch(`/items/api/update-full/${itemId}`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    flags: { [key]: newValue }
                })
            })
            .then(res => res.json())
            .then(() => {
                flag.classList.toggle("active");
            })
            .catch(err => console.error(err));
        });
    });
}