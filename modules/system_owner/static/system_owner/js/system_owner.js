// ===============================
//  CARD ANIMATION (الكود القديم)
// ===============================
document.addEventListener("DOMContentLoaded", () => {
    document.querySelectorAll(".system-owner-card").forEach(card => {
        setTimeout(() => card.classList.add("loaded"), 50);
    });
});


// ===============================
//  EXPANDABLE COMPANY CARD
// ===============================

function toggleCompanyCard(card) {
    card.classList.toggle("expanded");
}


// ===============================
//  MODAL CONTROL
// ===============================

function openUsersModal(tenantId) {
    const modal = document.getElementById("users-modal");
    const listBox = document.getElementById("users-list");

    if (!modal || !listBox) {
        console.error("users-modal/users-list غير موجودين في الصفحة");
        return;
    }

    listBox.innerHTML = `<p style="opacity:0.7;">جاري التحميل...</p>`;
    modal.style.display = "flex";

    fetch(`/system-owner/companies/${tenantId}/users-json`)
        .then(res => res.json())
        .then(data => {
            let html = "";

            if (!data.users.length) {
                html = `<p style="opacity:0.7;">لا يوجد مستخدمون داخل هذه الشركة.</p>`;
            } else {
                data.users.forEach(u => {
                    html += `
                        <div class="user-row">
                            <div class="user-info">
                                <strong>${u.name}</strong>
                                <span class="user-role">${u.role_name}</span>
                            </div>

                            <a href="/system-owner/companies/${tenantId}/enter-as/${u.id}" 
                               class="btn-so btn-so-success btn-sm">
                               دخول
                            </a>
                        </div>
                    `;
                });
            }

            listBox.innerHTML = html;
        })
        .catch(() => {
            listBox.innerHTML = `<p style="color:red;">حدث خطأ أثناء تحميل المستخدمين.</p>`;
        });
}

function closeUsersModal() {
    const modal = document.getElementById("users-modal");
    if (modal) modal.style.display = "none";
}

// إغلاق عند النقر خارج الصندوق
function closeUsersModalOnOverlay(event) {
    if (event.target.id === "users-modal") closeUsersModal();
}

// إغلاق بزر Escape
document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closeUsersModal();
});



// ===============================
//  TOAST SYSTEM
// ===============================

function showToast(message) {
    let toast = document.getElementById("toast");

    if (!toast) {
        toast = document.createElement("div");
        toast.id = "toast";
        toast.className = "so-toast";
        document.body.appendChild(toast);
    }

    toast.textContent = message;
    toast.classList.add("show");

    setTimeout(() => {
        toast.classList.remove("show");
    }, 2000);
}



// ===============================
//  RESET RBAC (مع توست)
// ===============================

function resetRBAC(tenantId) {
    if (!confirm("هل أنت متأكد من إعادة بناء الصلاحيات؟")) return;

    fetch(`/system-owner/companies/${tenantId}/reset-rbac`, {
        method: "POST"
    }).then(() => {
        showToast("تمت إعادة بناء الصلاحيات بنجاح");
        setTimeout(() => window.location.reload(), 900);
    });
}