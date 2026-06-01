window.UIEConfirm = {

    show(message, yesLabel, noLabel, onYes) {

        // إزالة أي صندوق سابق
        const oldBox = document.getElementById("uie-confirm-box");
        const oldOverlay = document.getElementById("uie-confirm-overlay");
        if (oldBox) oldBox.remove();
        if (oldOverlay) oldOverlay.remove();

        // الخلفية الضبابية (خارج الصندوق)
        const overlay = document.createElement("div");
        overlay.id = "uie-confirm-overlay";
        document.body.appendChild(overlay);

        // الصندوق
        const box = document.createElement("div");
        box.id = "uie-confirm-box";

        box.innerHTML = `
            <div>${message}</div>
            <div class="uie-confirm-buttons">
                <button id="uie-confirm-yes">${yesLabel}</button>
                <button id="uie-confirm-no">${noLabel}</button>
            </div>
        `;

        document.body.appendChild(box);

        // زر نعم
        document.getElementById("uie-confirm-yes").onclick = () => {
            box.remove();
            overlay.remove();
            if (onYes) onYes();
        };

        // زر لا
        document.getElementById("uie-confirm-no").onclick = () => {
            box.remove();
            overlay.remove();
        };
    }
};