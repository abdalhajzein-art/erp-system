function formatArabicDate(dateStr) {
    if (!dateStr) return "-";
    const d = new Date(dateStr);
    return `${d.getDate()} ${arabicMonths[d.getMonth()]} ${d.getFullYear()}`;
}

const PODetailsInline = {
    toggle(row, po) {
        const existing = row.querySelector(".po-details");
        if (existing) {
            existing.remove();
            return;
        }

        const box = document.createElement("div");
        box.className = "po-details";

        box.innerHTML = `
            <div class="po-details-grid">
                <div>
                    <div class="po-details-title">المورد</div>
                    ${po.supplier_name}
                </div>
                <div>
                    <div class="po-details-title">المستودع</div>
                    ${po.warehouse_name}
                </div>
                <div>
                    <div class="po-details-title">الحالة</div>
                    ${po.status_label}
                </div>
                <div>
                    <div class="po-details-title">التاريخ</div>
                    ${formatArabicDate(po.date)}
                </div>
            </div>

            <div class="po-details-title" style="margin-top:14px;">الأصناف</div>
            <table class="po-items-table">
                <tr><th>الصنف</th><th>الكمية</th><th>السعر</th></tr>
                ${po.items.map(i => `
                    <tr>
                        <td>${i.name}</td>
                        <td>${i.qty}</td>
                        <td>${i.price}</td>
                    </tr>
                `).join("")}
            </table>

            <div class="po-details-title" style="margin-top:14px;">الملفات</div>
            <div class="po-files">
                ${po.files.length === 0 ? "لا يوجد ملفات" : po.files.map(f => `
                    <div class="po-file">${f.filename}</div>
                `).join("")}
            </div>
        `;

        row.appendChild(box);
    }
};