/* -----------------------------------------------------------
   Ultra Premium Copilot UI — smart-dropdown.js
   ----------------------------------------------------------- */

document.addEventListener("DOMContentLoaded", () => {

    document.querySelectorAll(".smart-dropdown").forEach(drop => {

        const input = drop.querySelector(".smart-dropdown-input");
        const menu = drop.querySelector(".smart-dropdown-menu");
        const tagsContainer = drop.querySelector(".smart-dropdown-tags");
        const isMulti = drop.dataset.multi === "true";

        let selectedValues = [];

        /* -----------------------------------------------------------
           Auto Position (يفتح فوق أو تحت حسب المساحة)
        ----------------------------------------------------------- */
        function autoPosition() {
            const rect = drop.getBoundingClientRect();
            const spaceBelow = window.innerHeight - rect.bottom;
            const spaceAbove = rect.top;

            if (spaceBelow < 200 && spaceAbove > spaceBelow) {
                menu.style.top = "auto";
                menu.style.bottom = "calc(100% + 8px)";
            } else {
                menu.style.bottom = "auto";
                menu.style.top = "calc(100% + 8px)";
            }
        }

        /* -----------------------------------------------------------
           فتح القائمة
        ----------------------------------------------------------- */
        input.addEventListener("click", () => {
            autoPosition();
            menu.style.display = "block";
            menu.classList.add("dropdown-animate");
        });

        /* -----------------------------------------------------------
           اختيار عنصر
        ----------------------------------------------------------- */
        menu.querySelectorAll(".smart-dropdown-item").forEach(item => {
            item.addEventListener("click", () => {

                const value = item.dataset.value;

                if (isMulti) {

                    if (!selectedValues.includes(value)) {
                        selectedValues.push(value);

                        /* إنشاء تاج */
                        const tag = document.createElement("div");
                        tag.className = "smart-tag";
                        tag.innerHTML = `${item.innerText} <span class="smart-tag-remove">×</span>`;
                        tagsContainer.appendChild(tag);

                        /* إزالة التاج */
                        tag.querySelector(".smart-tag-remove").onclick = () => {
                            tag.remove();
                            selectedValues = selectedValues.filter(v => v !== value);
                            item.classList.remove("selected");
                        };

                        item.classList.add("selected");
                    }

                } else {
                    input.value = item.innerText;
                    selectedValues = [value];
                    menu.style.display = "none";
                }
            });
        });

        /* -----------------------------------------------------------
           إغلاق عند الضغط خارج القائمة
        ----------------------------------------------------------- */
        document.addEventListener("click", (e) => {
            if (!drop.contains(e.target)) {
                menu.style.display = "none";
            }
        });

        /* -----------------------------------------------------------
           Search (جاهز للتفعيل)
        ----------------------------------------------------------- */
        input.addEventListener("input", () => {
            const term = input.value.toLowerCase();

            menu.querySelectorAll(".smart-dropdown-item").forEach(item => {
                const text = item.innerText.toLowerCase();
                item.style.display = text.includes(term) ? "block" : "none";
            });
        });

    });

});