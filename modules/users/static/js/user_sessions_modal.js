/* ============================================================
   USER SESSIONS MODAL — النسخة النهائية
   يعتمد على Client Hints (موديل الجهاز الحقيقي)
   بدون أي قواميس — تنظيف فقط
============================================================ */

const UserSessionsModal = {

    userId: null,
    modal: null,
    body: null,

    init() {
        this.modal = document.getElementById("user-sessions-modal");
        this.body  = document.getElementById("user-sessions-body");
    },

    getCurrentSessionId() {
        const match = document.cookie.match(/X-SESSION-ID=([^;]+)/);
        return match ? match[1] : null;
    },

    open(userId) {
        this.userId = userId;
        if (!this.modal) this.init();

        this.modal.style.display = "flex";
        this.body.innerHTML = `<div class="loader">جارٍ التحميل…</div>`;

        this.loadSessions();
    },

    close() {
        if (this.modal) this.modal.style.display = "none";
    },

    /* ============================================================
       LOAD SESSIONS
    ============================================================ */
    async loadSessions() {
        try {
            const res = await fetch(`/users/sessions/${this.userId}`);
            const data = await res.json();

            if (!Array.isArray(data) || data.length === 0) {
                this.body.innerHTML = `
                    <div class="empty-info" style="padding:20px; text-align:center;">
                        لا توجد جلسات نشطة لهذا المستخدم
                    </div>
                `;
                return;
            }

            // نضيف الموقع الجغرافي لكل جلسة
            for (let s of data) {
                s.geo = await this.lookupGeo(s.ip_address);
            }

            this.renderSessions(data);

        } catch (err) {
            this.body.innerHTML = `
                <div class="empty-info" style="padding:20px; text-align:center; color:#ff4444;">
                    حدث خطأ أثناء تحميل الجلسات
                </div>
            `;
        }
    },

    /* ============================================================
       GEO IP — جلب الموقع الجغرافي
    ============================================================ */
    async lookupGeo(ip) {
        if (!ip || ip === "127.0.0.1" || ip === "::1") {
            return { city: "Localhost", country: "Local" };
        }

        try {
            const res = await fetch(`https://ipapi.co/${ip}/json/`);
            const data = await res.json();
            return {
                city: data.city || "-",
                country: data.country_name || "-"
            };
        } catch {
            return { city: "-", country: "-" };
        }
    },

    /* ============================================================
       FORMAT TIME
    ============================================================ */
    formatTime(t) {
        return t ? new Date(t).toLocaleString("ar-EG") : "-";
    },

    formatDuration(lastActivity) {
        if (!lastActivity) return "-";

        const last = new Date(lastActivity);
        const now = new Date();
        const diff = Math.floor((now - last) / 1000);

        if (diff < 60) return "منذ ثوانٍ";
        if (diff < 3600) return `منذ ${Math.floor(diff / 60)} دقيقة`;
        if (diff < 86400) return `منذ ${Math.floor(diff / 3600)} ساعة`;
        return `منذ ${Math.floor(diff / 86400)} يوم`;
    },

    /* ============================================================
       CLEAN BROWSER STRING
    ============================================================ */
    cleanBrowser(uaString) {
        if (!uaString) return "-";

        // نلتقط Chrome فقط
        const match = uaString.match(/"Google Chrome";v="(\d+)"/);
        if (match) return `Chrome ${match[1]}`;

        // fallback: Chromium
        const match2 = uaString.match(/"Chromium";v="(\d+)"/);
        if (match2) return `Chromium ${match2[1]}`;

        return uaString;
    },

    /* ============================================================
       CLEAN OS VERSION
    ============================================================ */
    cleanOSVersion(v) {
        if (!v) return "";
        return v.split(".")[0]; // Android 14.0.0 → 14
    },

    /* ============================================================
       RENDER SESSIONS
    ============================================================ */
    renderSessions(list) {
        const currentSessionId = this.getCurrentSessionId();
        let html = "";

        list.forEach(s => {
            const duration = this.formatDuration(s.last_activity_at);
            const isCurrent = String(s.id) === String(currentSessionId);

            // 🔥 الجهاز الحقيقي
            const deviceLabel = s.device_model || "-";

            // 🔥 النظام الحقيقي (Android 14)
            const osLabel = (s.device_platform || "-") + " " + this.cleanOSVersion(s.device_platform_version);

            // 🔥 المتصفح الحقيقي (Chrome 146)
            const browserLabel = this.cleanBrowser(s.browser_full);

            html += `
                <div class="session-row ${isCurrent ? 'current-session' : ''}">
                    <div class="session-info">

                        <div><strong>الجهاز:</strong> ${deviceLabel}</div>
                        <div><strong>النظام:</strong> ${osLabel}</div>
                        <div><strong>المتصفح:</strong> ${browserLabel}</div>

                        <div><strong>IP:</strong> ${s.ip_address || "-"}</div>
                        <div><strong>الموقع:</strong> ${s.geo.city}, ${s.geo.country}</div>

                        <div><strong>وقت الدخول:</strong> ${this.formatTime(s.login_at)}</div>
                        <div><strong>آخر نشاط:</strong> ${duration}</div>
                        <div><strong>وقت الخروج:</strong> ${this.formatTime(s.logout_at)}</div>

                        ${s.hijack_detected ? `<div class="tag-danger">🚨 جلسة مشبوهة</div>` : ""}
                        ${s.rotation_required ? `<div class="tag-warn"><span class="uie-icon uie-icon-sm" data-icon="refresh-cw"></span> تحتاج إعادة تسجيل</div>` : ""}
                        ${isCurrent ? `<div class="tag-current">جلستك الحالية <span class="uie-icon uie-icon-sm" data-icon="lock"></span></div>` : ""}
                    </div>

                    ${
                        isCurrent
                        ? `<button class="uie-btn small disabled" disabled>لا يمكن طردها</button>`
                        : `<button class="uie-btn danger small" onclick="UserSessionsModal.terminate(${s.id})">طرد</button>`
                    }
                </div>
            `;
        });

        this.body.innerHTML = html;
    },

    /* ============================================================
       TERMINATE
    ============================================================ */
    async terminate(sessionId) {
        if (!(window.UIE && window.UIE.confirm ? await window.UIE.confirm({ message: "هل تريد طرد هذه الجلسة؟", danger: true }) : window.confirm("هل تريد طرد هذه الجلسة؟"))) return;

        await fetch(`/users/sessions/terminate/${sessionId}`, { method: "POST" });
        this.loadSessions();
    },

    async terminateAll() {
        if (!(window.UIE && window.UIE.confirm ? await window.UIE.confirm({ message: "هل تريد إنهاء جميع الجلسات؟", danger: true }) : window.confirm("هل تريد إنهاء جميع الجلسات؟"))) return;

        await fetch(`/users/sessions/terminate_all/${this.userId}`, { method: "POST" });
        this.loadSessions();
    }
};

document.addEventListener("DOMContentLoaded", () => UserSessionsModal.init());