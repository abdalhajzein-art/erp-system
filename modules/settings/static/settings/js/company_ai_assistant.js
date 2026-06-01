// ===============================
// AI Assistant — Company Profile
// ===============================

// عناصر الواجهة
const chatLog = document.getElementById("ai_chat_log");
const userInput = document.getElementById("ai_user_message");
const sendBtn = document.getElementById("ai_send_btn");

const finalDescription = document.getElementById("ai_final_description");
const useDescriptionBtn = document.getElementById("use_ai_description");
const businessDescription = document.getElementById("business_description");

// ===============================
// حالة المحادثة
// ===============================
let mode = "initial";              // initial → final → done
let originalDescription = "";      // الوصف الأول من المستخدم

// ===============================
// 1) إضافة رسالة إلى سجل الدردشة
// ===============================
function addMessage(sender, text) {
    const wrapper = document.createElement("div");
    wrapper.classList.add("ai-msg");

    const label = document.createElement("div");
    label.classList.add("ai-msg-label");
    label.textContent = sender === "user" ? "أنت:" : "النظام:";

    const body = document.createElement("div");
    body.classList.add("ai-msg-body");
    body.textContent = text;

    wrapper.appendChild(label);
    wrapper.appendChild(body);

    chatLog.appendChild(wrapper);
    chatLog.scrollTop = chatLog.scrollHeight;
}

// ===============================
// 2) إرسال رسالة المستخدم للـ API
// ===============================
async function sendMessage() {
    const message = userInput.value.trim();
    if (!message) return;

    // عرض رسالة المستخدم
    addMessage("user", message);
    userInput.value = "";
    sendBtn.disabled = true;

    // حفظ الوصف الأول إذا كنا في المرحلة الأولى
    if (mode === "initial") {
        originalDescription = message;
    }

    try {
        const response = await fetch("/api/settings/ai/chat", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                message,
                mode,
                original_description: originalDescription
            })
        });

        const data = await response.json();

        // عرض رد النظام
        addMessage("system", data.reply);

        // تحديث المرحلة
        mode = data.next_mode || "initial";

        // إذا الرد النهائي جاهز
        if (data.final_description) {
            finalDescription.value = data.final_description;
        }

    } catch (err) {
        addMessage("system", "صار في مشكلة بالاتصال… جرّب بعد شوي.");
    }

    sendBtn.disabled = false;
}

// ===============================
// 3) زر الإرسال
// ===============================
sendBtn.addEventListener("click", sendMessage);

userInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        sendMessage();
    }
});

// ===============================
// 4) زر "استخدام هذا الوصف"
// ===============================
useDescriptionBtn.addEventListener("click", () => {
    const text = finalDescription.value.trim();
    if (!text) return;

    businessDescription.value = text;

    addMessage("system", "تمام… استخدمت الوصف المقترح ضمن الحقول الرسمية.");
});