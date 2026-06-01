window.TransfersLogModal = {

    open() {
        UIEModal.open({
            title: "سجل التحويلات",
            size: "md",
            closeOnBg: true,
            body: `
                <div id="transfersLogList"></div>

                <div id="transfersLogEmpty" class="uie-empty" style="display:none;">
                    لا يوجد تحويلات
                </div>
            `,
            onOpen: () => this.load()
        });
    },

    load() {
        const list = document.getElementById("transfersLogList");
        const empty = document.getElementById("transfersLogEmpty");

        list.innerHTML = `
            <div style="text-align:center; padding:20px; opacity:0.6;">
                جاري التحميل…
            </div>
        `;

        fetch("/customers/api/transfers-log")
            .then(res => res.json())
            .then(data => {
                if (!data.ok) return;

                const items = data.items;

                if (!items.length) {
                    list.innerHTML = "";
                    empty.style.display = "block";
                    return;
                }

                empty.style.display = "none";
                list.innerHTML = "";

                items.forEach(row => {
                    const div = document.createElement("div");
                    div.className = "uie-card uie-hover";
                    div.style.padding = "12px 14px";
                    div.style.marginBottom = "10px";

                    div.innerHTML = `
                        <div style="font-weight:600; margin-bottom:4px;">
                            ${row.old_customer_name} → ${row.new_customer_name}
                        </div>

                        <div style="opacity:0.8; margin-bottom:2px;">
                            عدد الطلبات: ${row.orders_count}
                        </div>

                        <div style="opacity:0.6; font-size:13px;">
                            ${row.created_at}
                        </div>
                    `;

                    list.appendChild(div);
                });
            })
            .catch(() => {
                list.innerHTML = `
                    <div style="text-align:center; padding:20px; color:red;">
                        فشل تحميل البيانات
                    </div>
                `;
            });
    }
};