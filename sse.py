from flask import Blueprint, Response, request, stream_with_context
import os
import time

sse_bp = Blueprint("sse", __name__)

# تخزين الاتصالات حسب user_id
# كل مستخدم → قائمة من الـ queues (جلسات متعددة)
sse_connections = {}

# 🔥 مفتاح إيقاف SSE للبيئات ذات العامل الواحد (مثل PythonAnywhere المجانية):
# كل اتصال SSE يحجز خيطاً/عاملاً دائماً — عطّله بمتغير البيئة SSE_ENABLED=0
SSE_ENABLED = os.environ.get("SSE_ENABLED", "1") != "0"


@sse_bp.route("/sse/session")
def sse_session():
    user_id = request.args.get("uid")
    if not user_id:
        return "Missing uid", 400

    # ⛔ بيئة بلا SSE: أرسل رسالة OFF واحدة ثم أغلق الاتصال نهائياً
    # (المتصفح يقرأها ويوقف محاولات إعادة الاتصال — راجع force_logout_sse.js)
    if not SSE_ENABLED:
        def off_stream():
            yield "data: OFF\n\n"
        return Response(stream_with_context(off_stream()), mimetype="text/event-stream")

    def event_stream():
        # قائمة رسائل خاصة بهذه الجلسة فقط
        queue = []

        # ✨ السماح بعدة جلسات لنفس المستخدم
        sse_connections.setdefault(user_id, []).append(queue)

        try:
            while True:
                if queue:
                    msg = queue.pop(0)
                    yield f"data: {msg}\n\n"
                time.sleep(0.1)
        finally:
            # ✨ إزالة هذه الجلسة فقط
            if user_id in sse_connections:
                if queue in sse_connections[user_id]:
                    sse_connections[user_id].remove(queue)

                # إذا ما بقي جلسات → احذف المفتاح
                if not sse_connections[user_id]:
                    del sse_connections[user_id]

    return Response(stream_with_context(event_stream()), mimetype="text/event-stream")