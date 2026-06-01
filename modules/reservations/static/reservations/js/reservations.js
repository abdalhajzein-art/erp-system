document.addEventListener("DOMContentLoaded", () => {
    loadReservations();
});

function loadReservations() {
    fetch("/api/reservations/")
        .then(r => r.json())
        .then(data => {
            const tbody = document.getElementById("reservationsTable");
            tbody.innerHTML = "";

            if (!data || data.length === 0) {
                tbody.innerHTML = `
                    <tr>
                        <td colspan="7" class="text-center py-3">
                            لا توجد حجوزات مسجلة حالياً
                        </td>
                    </tr>
                `;
                return;
            }

            data.forEach(r => {
                tbody.innerHTML += `
                    <tr>
                        <td>${r.id}</td>
                        <td>${r.order_item_id}</td>
                        <td>${r.item_name}</td>
                        <td>${r.warehouse_name}</td>
                        <td>${r.qty}</td>
                        <td>${r.status}</td>
                        <td>${r.created_at}</td>
                    </tr>
                `;
            });
        });
}