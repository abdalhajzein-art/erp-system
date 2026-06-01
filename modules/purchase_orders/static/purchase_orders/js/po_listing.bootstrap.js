// =============================
//  BOOTSTRAP — START LISTING ENGINE
// =============================
document.addEventListener("DOMContentLoaded", () => {
    POListing.init();

    const url = new URL(window.location.href);
    const openId = url.searchParams.get("open");

    if (openId) {
        const wait = setInterval(() => {
            if (window.FullView &&
                typeof FullView.open === "function" &&
                POListing._listLoaded) {

                clearInterval(wait);
                FullView.open("po", openId);
            }
        }, 150);
    }
});