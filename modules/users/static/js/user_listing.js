/* ============================================================
   USER LISTING — SMART LINE VERSION (Arabic Full Version)
============================================================ */

const UserListing = {

    init() {
        this.box = document.getElementById("users_list");
        this.searchInput = document.getElementById("user_search");

        if (!this.box) return;

        // بحث فوري
        if (this.searchInput) {
            this.searchInput.addEventListener("input", () => {
                this.filter(this.searchInput.value.trim());
            });
        }

        // تفعيل فتح التفاصيل
        this.enableDetails();

        /* ============================================================
           DELETE CONFIRMATION
        ============================================================ */
        document.addEventListener("click", async (e) => {
            const btn = e.target.closest(".delete-user-btn");
            if (!btn) return;

            e.preventDefault();
            e.stopPropagation();

            const form = btn.closest("form");
            if (!form) return;

            if ((window.UIE && window.UIE.confirm ? await window.UIE.confirm({ message: "هل أنت متأكد أنك تريد حذف هذا المستخدم؟ لا يمكن التراجع عن هذا الإجراء.", danger: true }) : window.confirm("هل أنت متأكد أنك تريد حذف هذا المستخدم؟ لا يمكن التراجع عن هذا الإجراء."))) {
                form.submit();
            }
        });

        /* ============================================================
           TERMINATE SESSIONS CONFIRMATION
        ============================================================ */
        document.addEventListener("click", async (e) => {
            const btn = e.target.closest(".terminate-sessions-btn");
            if (!btn) return;

            e.preventDefault();
            e.stopPropagation();

            const form = btn.closest("form");
            if (!form) return;

            if ((window.UIE && window.UIE.confirm ? await window.UIE.confirm({ message: "هل أنت متأكد أنك تريد إنهاء جميع جلسات هذا المستخدم؟ سيتم تسجيل خروجه من كل الأجهزة.", danger: true }) : window.confirm("هل أنت متأكد أنك تريد إنهاء جميع جلسات هذا المستخدم؟ سيتم تسجيل خروجه من كل الأجهزة."))) {
                form.submit();
            }
        });
    },

    /* ============================================================
       FILTER USERS
    ============================================================ */
    filter(q) {
        q = q.toLowerCase();

        const rows = this.box.querySelectorAll(".user-row");

        rows.forEach(row => {
            const name = row.querySelector(".col-name span:last-child")?.textContent.toLowerCase() || "";
            const email = row.querySelector(".col-phone span:last-child")?.textContent.toLowerCase() || "";
            const role = row.querySelector(".col-type span")?.textContent.toLowerCase() || "";

            if (
                name.includes(q) ||
                email.includes(q) ||
                role.includes(q)
            ) {
                row.style.display = "grid";
            } else {
                row.style.display = "none";
            }
        });
    },

    /* ============================================================
       ENABLE DETAILS TOGGLE — النسخة الصحيحة
    ============================================================ */
    enableDetails() {
        const rows = this.box.querySelectorAll(".user-row");

        rows.forEach(row => {
            row.addEventListener("click", (e) => {

                // 🔥 أهم سطرين:
                if (e.target.closest(".icon-btn") || e.target.closest("form")) {
                    return;
                }

                this.toggleDetails(row);
            });
        });
    },

    /* ============================================================
       TOGGLE DETAILS BOX
    ============================================================ */
    toggleDetails(row) {
        const next = row.nextElementSibling;

        if (next && next.classList.contains("customer-details-box")) {
            next.remove();
            return;
        }

        document.querySelectorAll(".customer-details-box").forEach(e => e.remove());

        const id = row.dataset.id;
        const details = this.renderDetails(row, id);
        row.insertAdjacentElement("afterend", details);
    },

    /* ============================================================
       RENDER DETAILS BOX
    ============================================================ */
    renderDetails(row, id) {
        const box = document.createElement("div");
        box.className = "customer-details-box";

        const name = row.querySelector(".col-name span:last-child")?.textContent || "-";
        const email = row.querySelector(".col-phone span:last-child")?.textContent || "-";
        const role = row.querySelector(".col-type span")?.textContent || "-";

        const isActive = row.dataset.active === "1";
        const isOwner = row.dataset.owner === "1";

        let html = `
            <div class="detail-row"><strong>الاسم:</strong> <span>${name}</span></div>
            <div class="detail-row"><strong>البريد:</strong> <span>${email}</span></div>
            <div class="detail-row"><strong>الدور:</strong> <span>${role}</span></div>
        `;

        html += `
            <div class="details-icons">

                <span class="icon-btn edit-btn" onclick="UserModal.open(${id});">
                    ✏️ <span>تعديل</span>
                </span>

                <span class="icon-btn info-btn" onclick="UserPermissionsModal.open(${id});">
                    ⚙️ <span>إدارة المستخدم</span>
                </span>
        `;

        /* ============================================================
           زر إسناد الأدوار — يظهر فقط لمن يملك userroles.add
        ============================================================ */
        if (window.CAN_ASSIGN_ROLES) {
            html += `
                <span class="icon-btn" onclick="window.location.href='/userroles/assign/${id}';" title="إسناد الأدوار لهذا المستخدم">
                    🎭 <span>إسناد الأدوار</span>
                </span>
            `;
        }

        /* ============================================================
           زر إدارة الجلسات — Sessions Management
        ============================================================ */
        if (!isOwner) {
            html += `
                <span class="icon-btn sessions-btn" onclick="UserSessionsModal.open(${id});">
                    📱 <span>إدارة الجلسات</span>
                </span>
            `;
        }

        // 🔥 تعطيل / تفعيل
        if (!isOwner) {
            if (isActive) {
                html += `
                    <form action="/users/disable/${id}" method="POST" style="display:inline;">
                        <button type="submit" class="icon-btn" style="color:#ff6b6b;">
                            🚫 <span>تعطيل</span>
                        </button>
                    </form>
                `;
            } else {
                html += `
                    <form action="/users/activate/${id}" method="POST" style="display:inline;">
                        <button type="submit" class="icon-btn" style="color:#4caf50;">
                            ✔️ <span>تفعيل</span>
                        </button>
                    </form>
                `;
            }
        }

        // 🔥 زر إنهاء كل الجلسات + تأكيد
        if (!isOwner) {
            html += `
                <form action="/users/terminate_sessions/${id}" method="POST" style="display:inline;">
                    <button 
                        type="button"
                        class="icon-btn terminate-sessions-btn"
                        style="color:#ff9800;"
                    >
                        🔒 <span>إنهاء كل الجلسات</span>
                    </button>
                </form>
            `;
        }

        // 🔥 حذف
        if (!isOwner) {
            html += `
                <form action="/users/delete/${id}" method="POST" style="display:inline;">
                    <button 
                        type="button"
                        class="icon-btn delete-user-btn"
                        style="color:#ff4444;"
                    >
                        🗑️ <span>حذف</span>
                    </button>
                </form>
            `;
        }

        html += `</div>`;

        box.innerHTML = html;
        return box;
    }

};

document.addEventListener("DOMContentLoaded", () => UserListing.init());