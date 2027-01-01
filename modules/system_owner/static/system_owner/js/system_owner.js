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

async function resetRBAC(tenantId) {
    if (!(window.UIE && window.UIE.confirm ? await window.UIE.confirm({ message: "هل أنت متأكد من إعادة بناء الصلاحيات؟", danger: true }) : window.confirm("هل أنت متأكد من إعادة بناء الصلاحيات؟"))) return;

    fetch(`/system-owner/companies/${tenantId}/reset-rbac`, {
        method: "POST"
    }).then(() => {
        showToast("تمت إعادة بناء الصلاحيات بنجاح");
        setTimeout(() => window.location.reload(), 900);
    });
}


// ===============================
//  CSRF HELPER
// ===============================
function getCsrfToken() {
    const meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.getAttribute("content") : "";
}

// ===============================
//  OWNER INVITE LINK MODAL
// ===============================
function generateOwnerInvite(tenantId) {
    fetch(`/system-owner/companies/${tenantId}/invite-owner`, {
        method: "POST",
        headers: {
            "X-CSRFToken": getCsrfToken(),
            "Accept": "application/json",
        },
    })
    .then(async (res) => {
        const data = await res.json().catch(() => ({}));
        if (!res.ok || !data.ok) {
            throw new Error(data.error || "تعذر إنشاء رابط الدعوة");
        }
        return data;
    })
    .then((data) => {
        openSoDynamicModal(
            "🔗 رابط دعوة مالك الشركة",
            `
            <p style="margin:0 0 8px;color:#cbd5e1;">الشركة: <strong>${data.company || "-"}</strong></p>
            <p style="margin:0 0 12px;color:#cbd5e1;">البريد: <strong>${data.email || "-"}</strong></p>
            <p style="margin:0 0 6px;font-size:13px;color:#94a3b8;">رابط تفعيل صالح لمرة واحدة (${data.expires_hours || 48} ساعة):</p>
            <input type="text" readonly value="${data.invite_url}" id="so-invite-url-input"
                   style="width:100%;padding:10px 12px;border-radius:10px;border:1px solid #334155;background:#0f172a;color:#e2e8f0;direction:ltr;box-sizing:border-box;">
            <div style="display:flex;gap:8px;margin-top:14px;flex-wrap:wrap;">
                <button type="button" class="btn-so btn-so-success btn-sm" onclick="copyInviteUrl()"><span class="uie-icon uie-icon-sm" data-icon="clipboard-list"></span> نسخ الرابط</button>
                <button type="button" class="btn-so btn-so-danger btn-sm" onclick="closeSoDynamicModal()">إغلاق</button>
            </div>
            `
        );
    })
    .catch((err) => {
        showToast(err.message || "حدث خطأ أثناء إنشاء الدعوة");
    });
}

function copyInviteUrl() {
    const inp = document.getElementById("so-invite-url-input");
    if (!inp) return;
    inp.select();
    inp.setSelectionRange(0, 99999);
    if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(inp.value).then(() => showToast("تم نسخ الرابط بنجاح"));
    } else {
        document.execCommand("copy");
        showToast("تم نسخ الرابط بنجاح");
    }
}

// ===============================
//  SAAS SETTINGS MODAL
// ===============================
const ALL_SAAS_MODULES = [
    ["customers", "العملاء"],
    ["suppliers", "الموردون"],
    ["items", "المنتجات"],
    ["inventory", "المخزون"],
    ["sales_orders", "أوامر البيع"],
    ["purchase_orders", "أوامر الشراء"],
    ["pos", "نقطة البيع (POS)"],
    ["shipments", "الشحن والتسليم"],
    ["expenses", "المصاريف"],
    ["accounting", "المحاسبة"],
    ["hr", "الموارد البشرية"],
];

function openSaasSettingsModal(tenantId, status, plan, tier, maxUsers, activeModules) {
    const selectedSet = new Set(Array.isArray(activeModules) ? activeModules : []);
    const allActiveByDefault = !Array.isArray(activeModules) || activeModules.length === 0;

    const moduleCheckboxes = ALL_SAAS_MODULES.map(([key, label]) => {
        const checked = (allActiveByDefault || selectedSet.has(key)) ? "checked" : "";
        return `
            <label style="display:flex;align-items:center;gap:8px;background:#1e293b;border:1px solid #334155;padding:8px 10px;border-radius:10px;cursor:pointer;color:#f1f5f9;font-size:13px;">
                <input type="checkbox" name="saas_module" value="${key}" ${checked} style="width:16px;height:16px;">
                <span>${label}</span>
            </label>
        `;
    }).join("");

    openSoDynamicModal(
        "⚙️ إعدادات SaaS والوحدات",
        `
        <form id="so-saas-form" onsubmit="return submitSaasSettings(event, ${tenantId})">
            <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-bottom:12px;">
                <label style="display:flex;flex-direction:column;gap:4px;font-size:13px;color:#cbd5e1;">
                    <span>الحالة</span>
                    <select name="status" style="padding:10px;border-radius:10px;background:#0f172a;color:#f1f5f9;border:1px solid #334155;">
                        <option value="active" ${status === "active" ? "selected" : ""}>نشط (Active)</option>
                        <option value="trial" ${status === "trial" ? "selected" : ""}>تجريبي (Trial)</option>
                        <option value="suspended" ${status === "suspended" ? "selected" : ""}>موقوف (Suspended)</option>
                    </select>
                </label>
                <label style="display:flex;flex-direction:column;gap:4px;font-size:13px;color:#cbd5e1;">
                    <span>الباقة</span>
                    <select name="plan" style="padding:10px;border-radius:10px;background:#0f172a;color:#f1f5f9;border:1px solid #334155;">
                        <option value="starter" ${plan === "starter" ? "selected" : ""}>Starter</option>
                        <option value="growth" ${plan === "growth" ? "selected" : ""}>Growth</option>
                        <option value="enterprise" ${plan === "enterprise" ? "selected" : ""}>Enterprise</option>
                    </select>
                </label>
                <label style="display:flex;flex-direction:column;gap:4px;font-size:13px;color:#cbd5e1;">
                    <span>مستوى التعقيد</span>
                    <select name="complexity_tier" style="padding:10px;border-radius:10px;background:#0f172a;color:#f1f5f9;border:1px solid #334155;">
                        <option value="micro" ${tier === "micro" ? "selected" : ""}>Micro</option>
                        <option value="smb" ${tier === "smb" ? "selected" : ""}>SMB</option>
                        <option value="enterprise" ${tier === "enterprise" ? "selected" : ""}>Enterprise</option>
                    </select>
                </label>
                <label style="display:flex;flex-direction:column;gap:4px;font-size:13px;color:#cbd5e1;">
                    <span>الحد الأقصى للمستخدمين</span>
                    <input type="number" name="max_users" min="1" value="${maxUsers || 10}"
                           style="padding:10px;border-radius:10px;background:#0f172a;color:#f1f5f9;border:1px solid #334155;">
                </label>
            </div>
            <p style="margin:6px 0 8px;font-size:13px;color:#cbd5e1;font-weight:600;">الوحدات المفعّلة للشركة:</p>
            <div style="display:grid;grid-template-columns:repeat(auto-fill, minmax(140px, 1fr));gap:8px;max-height:220px;overflow-y:auto;margin-bottom:14px;">
                ${moduleCheckboxes}
            </div>
            <div style="display:flex;gap:8px;justify-content:flex-end;flex-wrap:wrap;">
                <button type="button" class="btn-so btn-so-danger btn-sm" onclick="closeSoDynamicModal()">إلغاء</button>
                <button type="submit" class="btn-so btn-so-success btn-sm" id="so-saas-save-btn"><span class="uie-icon uie-icon-sm" data-icon="save"></span> حفظ التغييرات</button>
            </div>
        </form>
        `
    );
}

function submitSaasSettings(event, tenantId) {
    event.preventDefault();
    const form = event.target;
    const btn = document.getElementById("so-saas-save-btn");
    if (btn) {
        btn.disabled = true;
        btn.textContent = "جاري الحفظ...";
    }

    const activeModules = Array.from(form.querySelectorAll('input[name="saas_module"]:checked'))
        .map((el) => el.value);

    const payload = {
        status: form.status.value,
        plan: form.plan.value,
        complexity_tier: form.complexity_tier.value,
        max_users: parseInt(form.max_users.value, 10) || 10,
        active_modules: activeModules,
    };

    fetch(`/system-owner/companies/${tenantId}/saas-settings`, {
        method: "POST",
        headers: {
            "Content-Type": "application/json",
            "X-CSRFToken": getCsrfToken(),
            "Accept": "application/json",
        },
        body: JSON.stringify(payload),
    })
    .then(async (res) => {
        const data = await res.json().catch(() => ({}));
        if (!res.ok || !data.ok) {
            throw new Error(data.error || "تعذر حفظ الإعدادات");
        }
        showToast("تم تحديث إعدادات SaaS بنجاح");
        closeSoDynamicModal();
        setTimeout(() => window.location.reload(), 600);
    })
    .catch((err) => {
        if (btn) {
            btn.disabled = false;
            btn.textContent = "💾 حفظ التغييرات";
        }
        showToast(err.message || "حدث خطأ أثناء الحفظ");
    });

    return false;
}

// ===============================
//  LIGHTWEIGHT DYNAMIC MODAL
// ===============================
function openSoDynamicModal(title, bodyHtml) {
    let overlay = document.getElementById("so-dynamic-modal");
    if (!overlay) {
        overlay = document.createElement("div");
        overlay.id = "so-dynamic-modal";
        overlay.className = "modal-overlay";
        overlay.style.cssText = "position:fixed;inset:0;background:rgba(0,0,0,0.68);z-index:2000;display:flex;align-items:center;justify-content:center;padding:16px;";
        overlay.addEventListener("click", (e) => {
            if (e.target === overlay) closeSoDynamicModal();
        });
        document.body.appendChild(overlay);
    }

    overlay.innerHTML = `
        <div class="modal-box" style="width:100%;max-width:520px;max-height:90vh;overflow-y:auto;background:#111827;border:1px solid #334155;border-radius:16px;padding:20px;color:#f1f5f9;box-shadow:0 20px 50px rgba(0,0,0,0.6);" onclick="event.stopPropagation()">
            <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:14px;">
                <h3 class="modal-title" style="margin:0;font-size:17px;font-weight:700;">${title}</h3>
                <button type="button" onclick="closeSoDynamicModal()" aria-label="إغلاق"
                        style="background:transparent;border:none;color:#94a3b8;font-size:20px;cursor:pointer;line-height:1;"><span class="uie-icon uie-icon-sm" data-icon="x"></span></button>
            </div>
            <div>${bodyHtml}</div>
        </div>
    `;
    overlay.style.display = "flex";
}

function closeSoDynamicModal() {
    const overlay = document.getElementById("so-dynamic-modal");
    if (overlay) overlay.style.display = "none";
}

document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closeSoDynamicModal();
});
