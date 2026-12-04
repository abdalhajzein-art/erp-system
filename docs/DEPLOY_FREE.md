# 🚀 دليل النشر المجاني الكامل — بيئة أفضل من Render

## لماذا كان Render ينهار؟

| المشكلة | التفصيل |
|---|---|
| الذاكرة ضيقة | الخطة المجانية = 512MB فقط، والتطبيق مع عاملَي gunicorn يستهلك ~300MB قبل أن يفتح المستخدم أي صفحة |
| اختناق الخيوط | كل تبويب مفتوح يحجز **خيطاً دائماً** (اتصال SSE للإشعارات) — كان لدينا 4 خيوط فقط، فتبويبان + تحميل صفحات = اختناق |
| المعالج ضعيف | CPU مشترك جداً — صفحات القوالب الثقيلة تستغرق ثواني لكل طلب |

**تم إصلاح نصف المشكلة داخل الكود** (عامل واحد × 16 خيط + preload → التطبيق الآن يستهلك ~120MB فقط ويتحمل ~15 تبويباً مفتوحاً) — لكن Render تبقى ضعيفة البنية.

**الحل الموصى به: Hugging Face Spaces (2 vCPU + 16GB رام!) + Neon Postgres — كلاهما مجاني 100% بدون بطاقة بنكية.**

---

## ✅ الطريق الموصى به: Hugging Face Spaces + Neon

### الموارد التي ستحصل عليها (مقارنة)

| المورد | Render مجاني | HF Spaces مجاني |
|---|---|---|
| الرام | 512 MB | **16 GB** (32 ضعف) |
| المعالج | CPU مشترك ضعيف | **2 vCPU** حصريان |
| النوم | بعد 15 دقيقة خمول | بعد 48 ساعة (ويستيقظ تلقائياً عند الزيارة) |
| بطاقة بنكية | لا | لا |

### الخطوة 1 — إنشاء Space (دقيقتان)

1. ادخل [huggingface.co](https://huggingface.co) وسجّل حساباً (البريد يكفي، لا بطاقة).
2. اضغط على صورتك (أعلى اليمين) ← **New Space**.
3. املأ:
   - **Space name**: `erp-system`
   - **License**: اختر ما تحب (مثلاً apache-2.0)
   - **Select the Space SDK**: **Docker** ← Blank
   - Space hardware: **CPU basic — 2 vCPU, 16GB — FREE**
   - دع "Docker template" على Blank
4. اضغط **Create Space**.
5. من إعدادات حسابك: **Settings ← Access Tokens ← New token** ←
   الاسم: `deploy` — النوع: **write** — انسخ التوكن (`hf_...`).

### الخطوة 2 (اختيارية لكن موصى بها) — قاعدة بيانات Neon مجانية للثبات

قرص HF مؤقت: البيانات تُصفَّر عند كل إعادة تشغيل. إذا أردت بياناتك تبقى:

1. ادخل [neon.com](https://neon.com) ← **Sign Up** بحساب Google/GitHub (مجاني، لا بطاقة).
2. أنشئ مشروعاً باسم `erp`.
3. من صفحة المشروع اضغط **Connect** ← اختر **General connection string**.
4. انسخ الرابط (شكله هكذا):
   ```
   postgresql://user:password@ep-xxxx-xxxx.region.aws.neon.tech/neondb?sslmode=require
   ```

> الخطة المجانية في Neon: 512MB تخزين + حسابات فرعية — أكثر من كافٍ لنظام ERP صغير.

### الخطوة 3 — النشر (أمر واحد)

من جهازك (أو أي بيئة فيها المشروع):

```bash
cd erp-system
HF_TOKEN=hf_ضع_التوكن HF_USERNAME=اسم_حسابك bash tools/deploy_hf.sh
```

السكريبت يجهّز الحزمة ويدفعها إلى الـ Space — سيبدأ البناء تلقائياً (~3-5 دقائق).

### الخطوة 4 — الإعدادات السرية (مهمة)

من صفحة الـ Space: **Settings ← Variables and secrets ← New secret**:

| الاسم | القيمة | ملاحظة |
|---|---|---|
| `SECRET_KEY` | أي نص عشوائي طويل | **إلزامي** لأمان الجلسات |
| `DATABASE_URL` | رابط Neon من الخطوة 2 | اختياري — بدونها يعمل SQLite مؤقت |

بعد إضافة أي secret: **Settings ← Factory rebuild** ليقرأها التطبيق.

### الخطوة 5 — التشغيل

رابط تطبيقك: `https://اسم-حسابك-erp-system.hf.space`

بيانات الدخول التجريبية: `admin@demo.local` / `Demo#12345`

---

## 🔄 الطريقة اليدوية (بديلة عن السكريبت)

إذا فضّلت الدفع اليدوي:

```bash
git clone https://huggingface.co/spaces/اسم-حسابك/erp-system hf-space
# انسخ ملفات المشروع داخل hf-space (بدون .git و .venv و instance)
# أضف ملف README.md ببيانات الـ Space — انظر tools/deploy_hf.sh لأخذ المحتوى الجاهز
cd hf-space
git add -A && git commit -m "نشر ERP" && git push
```

---

## 🟡 الخطة البديلة: PythonAnywhere (الأبسط، لكن أضعف)

مناسبة إذا أردت نشراً بضغطات زر بدون Docker:

1. سجّل في [pythonanywhere.com](https://www.pythonanywhere.com) (حساب مجاني).
2. من تبويب **Consoles ← Bash**: `git clone https://github.com/abdalhajzein-art/erp-system.git`
3. أنشئ Web app ← Manual configuration ← **Python 3.10** (اختر الأحدث المتاح).
4. WSGI file: وجّهه إلى `wsgi:app` (استخدم `sys.path.insert` إلى مجلد المشروع).
5. ملاحظات: الرام 512MB أيضاً لكن القرص **دائم** (SQLite يبقى)، والتطبيق لا ينام أبداً.
6. عيبه: سقف CPU يومي محدود (~100 ثانية burst) — كافٍ للتجربة، ليس للاستخدام الفعلي.

---

## 🩹 ماذا فعلنا أيضاً لتحسين Render نفسها؟

إن أردت البقاء على Render مؤقتاً:

- `render.yaml`: أصبح عامل واحد × 16 خيط + preload (كان 2×4).
- إذا أنشأت الخدمة يدوياً: من لوحة Render ← Settings ← Start Command حدّثه إلى:
  ```
  gunicorn wsgi:app --bind 0.0.0.0:$PORT --workers 1 --threads 16 --timeout 120 --preload
  ```
- أُضيف درايفر Postgres (`psycopg[binary]`) — يمكنك ربط Render PostgreSQL مجانية لاحقاً عبر `DATABASE_URL` في Environment.

> خطة Postgres المجانية على Render تنتهي بعد 30 يوماً (تحتاج بطاقة للتحقق) — لذلك Neon هي الخيار الأفضل للثبات.

---

## 🧭 الخلاصة

| هدفك | اذهب إلى |
|---|---|
| أقوى موارد مجانية (16GB رام) + بيانات ثابتة | **HF Spaces + Neon** ← الموصى به |
| أبسط نشر + بيانات ثابتة + لا ينام | PythonAnywhere |
| البقاء على Render | محسّن بالفعل، لكن يبقى الأضعف |
| مستقبلاً: بيئة احترافية دائمة مجانية | Oracle Cloud Always Free (4 أنوية ARM + 24GB رام — يتطلب بطاقة للتحقق فقط، لا يُخصم منها شيء) |
