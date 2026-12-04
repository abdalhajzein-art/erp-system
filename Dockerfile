FROM python:3.12-slim

# منع بايثون من توليد ملفات .pyc وتفعيل الإخراج المباشر للسجلات
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=7860

WORKDIR /app

# الاعتماديات أولاً (طبقة تُخزَّن مؤقتاً)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt gunicorn

# باقي المشروع
COPY . .

# 🔥 UID=1000 — Hugging Face Spaces يشغّل الحاوية بالمستخدم 1000
RUN useradd -u 1000 -m appuser \
    && mkdir -p /app/instance \
    && chown -R appuser:appuser /app \
    && chmod 777 /app/instance

USER appuser

EXPOSE 7860

# 🔥 عامل واحد × 16 خيط:
#   - كل اتصال SSE (تبويب مفتوح) يحجز خيطاً دائماً → الخيوط الكثيرة ضرورية
#   - عملية واحدة = ~120MB فقط — مناسب حتى للبيئات محدودة الذاكرة
#   --preload يسرّع الإقلاع (مهم لفحوص الصحة على المنصات السحابية)
CMD ["sh", "scripts/start.sh"]
