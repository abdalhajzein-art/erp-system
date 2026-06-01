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
    document.getElementById("users-modal").style.display = "none";
}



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



// ===============================
//  🔥 RE-ANALYZE COMPANY (LLM)
// ===============================

function reanalyzeCompany(tenantId) {
    const box = document.getElementById("llm-box-" + tenantId);
    box.innerHTML = "⏳ جاري إعادة التحليل...";

    fetch(`/system-owner/companies/${tenantId}/reanalyze`, {
        method: "POST"
    })
    .then(r => r.json())
    .then(data => {
        box.innerHTML = data.analysis || "⚠ لم يتم استلام تحليل جديد";
        showToast("تم تحديث تحليل الذكاء الاصطناعي");
    })
    .catch(() => {
        box.innerHTML = "⚠ حدث خطأ أثناء إعادة التحليل";
    });
}