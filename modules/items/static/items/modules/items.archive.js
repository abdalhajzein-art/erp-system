/* ============================================================
   ITEMS ARCHIVE — FINAL CLEAN VERSION (Unified Status System)
============================================================ */

window.ItemsArchive = {

    /* ============================================================
       ARCHIVE
    ============================================================ */
    async archive(id) {
        if (!(window.UIE && window.UIE.confirm ? await window.UIE.confirm({ message: "هل أنت متأكد من أرشفة هذا العنصر؟", danger: true }) : window.confirm("هل أنت متأكد من أرشفة هذا العنصر؟"))) return;

        const res = await ItemsAPI.archive(id);

        if (!res || !res.ok) {
            UIE.toast.error("تعذر أرشفة العنصر");
            return;
        }

        UIE.toast.success("تمت الأرشفة بنجاح");
        EventBus.emit("items:changed");
        window.location.reload();
    },

    /* ============================================================
       RESTORE (من الأرشيف)
    ============================================================ */
    async restore(id) {
        if (!(window.UIE && window.UIE.confirm ? await window.UIE.confirm({ message: "استعادة هذا العنصر؟", danger: false }) : window.confirm("استعادة هذا العنصر؟"))) return;

        const res = await ItemsAPI.restore(id);

        if (!res || !res.ok) {
            UIE.toast.error("تعذر استعادة العنصر");
            return;
        }

        UIE.toast.success("تمت الاستعادة بنجاح");
        EventBus.emit("items:changed");
        window.location.reload();
    },

    /* ============================================================
       MOVE TO RECYCLE (من الأرشيف → السلة)
       ⚠ الآن recycle = deleted
    ============================================================ */
    async recycle(id) {
        if (!(window.UIE && window.UIE.confirm ? await window.UIE.confirm({ message: "نقل هذا العنصر إلى سلة المحذوفات؟", danger: true }) : window.confirm("نقل هذا العنصر إلى سلة المحذوفات؟"))) return;

        const res = await ItemsAPI.recycle(id); // ← هذا يستدعي move_to_recycle → deleted

        if (!res || !res.ok) {
            UIE.toast.error("تعذر نقل العنصر إلى السلة");
            return;
        }

        UIE.toast.success("تم النقل إلى السلة");
        EventBus.emit("items:changed");
        window.location.reload();
    },

    /* ============================================================
       RESTORE FROM RECYCLE (من السلة)
    ============================================================ */
    async recycleRestore(id) {
        if (!(window.UIE && window.UIE.confirm ? await window.UIE.confirm({ message: "استعادة هذا العنصر من سلة المحذوفات؟", danger: false }) : window.confirm("استعادة هذا العنصر من سلة المحذوفات؟"))) return;

        const res = await ItemsAPI.restore(id); 
        // ⚠ restore يعيد العنصر إلى active مباشرة

        if (!res || !res.ok) {
            UIE.toast.error("تعذر استعادة العنصر من السلة");
            return;
        }

        UIE.toast.success("تمت الاستعادة بنجاح");
        EventBus.emit("items:changed");
        window.location.reload();
    },

    /* ============================================================
       PURGE (DELETE FOREVER)
    ============================================================ */
    async purge(id) {
        if (!(window.UIE && window.UIE.confirm ? await window.UIE.confirm({ message: "حذف نهائي؟ لا يمكن التراجع.", danger: true }) : window.confirm("حذف نهائي؟ لا يمكن التراجع."))) return;

        const res = await ItemsAPI.purge(id);

        if (!res || !res.ok) {
            UIE.toast.error("تعذر الحذف النهائي");
            return;
        }

        UIE.toast.success("تم الحذف النهائي");
        EventBus.emit("items:changed");
        window.location.reload();
    },

    /* ============================================================
       ARCHIVE → RECYCLE (BULK)
       ⚠ الآن recycle = deleted
    ============================================================ */
    async archiveSendAllToRecycle() {
        if (!(window.UIE && window.UIE.confirm ? await window.UIE.confirm({ message: "إرسال جميع العناصر المؤرشفة إلى السلة؟", danger: true }) : window.confirm("إرسال جميع العناصر المؤرشفة إلى السلة؟"))) return;

        const res = await ItemsAPI.archiveSendAllToRecycle();

        if (!res || !res.ok) {
            UIE.toast.error("تعذر تنفيذ العملية");
            return;
        }

        UIE.toast.success("تم إرسال جميع العناصر إلى السلة");
        EventBus.emit("items:changed");
        window.location.reload();
    },

    /* ============================================================
       RECYCLE → PURGE ALL
    ============================================================ */
    async recycleDeleteAllForever() {
        if (!(window.UIE && window.UIE.confirm ? await window.UIE.confirm({ message: "حذف جميع العناصر نهائيًا؟ لا يمكن التراجع.", danger: true }) : window.confirm("حذف جميع العناصر نهائيًا؟ لا يمكن التراجع."))) return;

        const res = await ItemsAPI.purgeAll();

        if (!res || !res.ok) {
            UIE.toast.error("تعذر تنفيذ العملية");
            return;
        }

        UIE.toast.success("تم حذف جميع العناصر نهائيًا");
        EventBus.emit("items:changed");
        window.location.reload();
    }
};

/* ============================================================
   EVENT LISTENERS (GLOBAL)
============================================================ */
document.addEventListener("item:archive", e => ItemsArchive.archive(e.detail));
document.addEventListener("item:recycle", e => ItemsArchive.recycle(e.detail));
document.addEventListener("item:purge", e => ItemsArchive.purge(e.detail));