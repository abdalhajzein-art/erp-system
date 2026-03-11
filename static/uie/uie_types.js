/* ============================================================
   CUSTOMER TYPES — النسخة الأساسية
============================================================ */
window.CustomerTypes = {
    individual: {
        label: "فرد",
        icon: "👤",
        group: "personal",
        order: 1
    },
    company: {
        label: "شركة",
        icon: "🏢",
        group: "business",
        order: 2
    },
    hospital: {
        label: "مستشفى",
        icon: "🏥",
        group: "medical",
        order: 3
    },
    school: {
        label: "مدرسة",
        icon: "🏫",
        group: "education",
        order: 4
    },
    institution: {
        label: "مؤسسة",
        icon: "🏛️",
        group: "institution",
        order: 5
    }
};

/* ============================================================
   UIE TYPES ENGINE — CALM PRO
============================================================ */
window.UIETypes = {

    getAll() {
        return Object.entries(window.CustomerTypes)
            .map(([key, data]) => ({ key, ...data }))
            .sort((a, b) => (a.order || 999) - (b.order || 999));
    },

    groupBySector() {
        const groups = {};
        this.getAll().forEach(type => {
            if (!groups[type.group]) groups[type.group] = [];
            groups[type.group].push(type);
        });
        return groups;
    },

    renderSelector(container, onSelect, selectedType = null) {
        const groups = this.groupBySector();
        container.innerHTML = "";

        Object.entries(groups).forEach(([group, types]) => {
            const title = document.createElement("div");
            title.className = "uie-type-group-title";
            title.textContent = this.getGroupLabel(group);
            container.appendChild(title);

            types.forEach(t => {
                const item = document.createElement("div");
                item.className = "uie-type-item";

                if (t.key === selectedType) {
                    item.classList.add("selected");
                }

                item.innerHTML = `
                    <span class="icon">${t.icon}</span>
                    <span class="label">${t.label}</span>
                `;

                item.onclick = () => onSelect(t.key);
                container.appendChild(item);
            });
        });
    },

    getGroupLabel(group) {
        return {
            personal: "القطاع الفردي / المهني",
            medical: "القطاع الطبي",
            business: "القطاع التجاري",
            education: "القطاع التعليمي",
            institution: "القطاع المؤسسي"
        }[group] || "أنواع أخرى";
    }
};