FROM python:3.12-slim

# منع بايثون من توليد ملفات .pyc وتفعيل الإخراج المباشر للسجلات
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# الاعتماديات أولاً (طبقة تُخزَّن مؤقتاً)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt gunicorn

# باقي المشروع
COPY . .

# مستخدم غير جذري للأمان
RUN useradd -m appuser && chown -R appuser:appuser /app
USER appuser

# مجلد قاعدة البيانات المحلية (SQLite في بيئة العرض)
RUN mkdir -p instance

EXPOSE 8000

# gunicorn: عمّال بمعالج واحد لكل عامل — SQLite لا تتحمل التزامن الثقيل
CMD ["gunicorn", "wsgi:app", "--bind", "0.0.0.0:8000", "--workers", "2", "--threads", "4", "--timeout", "120"]
