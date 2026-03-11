window.ArchiveModal = {

    open() {
        UIEModal.open({
            title: "الأرشيف",
            size: "md",
            closeOnBg: true,
            body: `
                <div style="padding: 10px 0 15px;">
                    <input type="text" id="archiveSearch" placeholder="بحث في الأرشيف..." class="uie-input">
                </div>

                <div id="archiveCounter" style="margin-bottom:10px; opacity:0.8;">
                    0 عميل مؤرشف
                </div>

                <div id="archiveList"></div>

                <div id="archiveEmpty" class="uie-empty" style="display:none;">
                    لا يوجد عملاء مؤرشفون
                </div>
            `,
            onOpen: () => {
                this.load();
                this.bindSearch();
            }
        });
    },

    bindSearch() {
        const input = document.getElementById("archiveSearch");
        if (!input) return;

        input.addEventListener("input", () => this.filter());
    },

    load() {
        fetch("/customers/api/archived")
            .then(res => res.json())
            .then(data => this.render(data.items || []));
    },

    render(list) {
        const container = document.getElementById("archiveList");
        const empty = document.getElementById("archiveEmpty");
        const counter = document.getElementById("archiveCounter");

        if (!container) return;

        container.innerHTML = "";

        if (!list.length) {
            empty.style.display = "block";
            counter.textContent = "0 عميل مؤرشف";
            return;
        }

        empty.style.display = "none";
        counter.textContent = `${list.length} عميل مؤرشف`;

        list.forEach(c => {
            const div = document.createElement("div");
            div.className = "uie-card uie-hover";
            div.style.padding = "12px 14px";
            div.style.marginBottom = "10px";
            div.style.display = "flex";
            div.style.justifyContent = "space-between";
            div.style.alignItems = "center";

            div.innerHTML = `
                <div>
                    <strong>${c.name}</strong><br>
                    <span style="opacity:0.7">${c.phone || ""}</span>
                </div>

                <button class="uie-btn primary" onclick="ArchiveModal.restore(${c.id}, this)">
                    استعادة
                </button>
            `;

            container.appendChild(div);
        });
    },

    restore(id, btn) {
        btn.disabled = true;
        btn.textContent = "جاري...";

        fetch(`/customers/api/restore/${id}`, { method: "POST" })
            .then(res => res.json())
            .then(() => {
                this.load();

                if (window.listing) listing.load?.();
                if (window.customerView?.afterDelete) customerView.afterDelete();
            });
    },

    filter() {
        const q = document.getElementById("archiveSearch").value.toLowerCase();
        const items = document.querySelectorAll("#archiveList .uie-card");

        items.forEach(item => {
            const name = item.querySelector("strong").textContent.toLowerCase();
            item.style.display = name.includes(q) ? "flex" : "none";
        });
    }
};