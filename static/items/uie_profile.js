/* ============================================================
   INLINE EDITING ENGINE
============================================================ */

document.addEventListener("click", function (e) {
    const target = e.target;

    // Inline Editing
    if (target.hasAttribute("data-editable")) {
        activateInlineEdit(target);
        return;
    }

    // Toggle behaviors
    if (target.hasAttribute("data-toggle")) {
        const key = target.getAttribute("data-toggle");
        toggleBehavior(target, key);
        return;
    }
});

/* تفعيل التحرير */
function activateInlineEdit(el) {
    if (el.classList.contains("uie-editing")) return;

    const field = el.getAttribute("data-editable");
    const oldValue = el.innerText.trim();

    el.classList.add("uie-editing");

    const input = document.createElement("input");
    input.className = "uie-edit-input";
    input.value = oldValue;

    el.innerHTML = "";
    el.appendChild(input);
    input.focus();

    input.addEventListener("keydown", function (e) {
        if (e.key === "Enter") {
            saveInlineEdit(el, field, input.value);
        }
    });

    input.addEventListener("blur", function () {
        saveInlineEdit(el, field, input.value);
    });
}

/* حفظ القيمة */
function saveInlineEdit(el, field, newValue) {
    el.classList.remove("uie-editing");
    el.innerText = newValue;

    console.log("Saving:", field, "=", newValue);

    // TODO: API لاحقًا
}

/* ============================================================
   BEHAVIOR TOGGLER
============================================================ */

function toggleBehavior(el, key) {
    el.classList.toggle("active");
    console.log("Toggling behavior:", key);

    // TODO: API لاحقًا
}