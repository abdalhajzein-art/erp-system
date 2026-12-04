#!/bin/bash
# ============================================================
#   deploy_hf.sh — نشر النظام على Hugging Face Spaces
#
#   ⚠️ تحديث ديسمبر 2026: HF حوّلت Docker Spaces إلى خطة PRO المدفوعة
#   ($9/شهر) للحسابات المجانية — هذا السكريبت يعمل فقط مع اشتراك PRO.
#   البديل المجاني الموصى به: docs/DEPLOY_FREE.md (Render / PythonAnywhere)
#
#   المتطلبات (مرة واحدة):
#     1. حساب على huggingface.co مع اشتراك PRO
#     2. إنشاء Space:  New Space ← اسم: erp-system ← Docker ← Blank
#     3. Access Token (صلاحية write):
#        Settings ← Access Tokens ← New token ← Role: write
#
#   الاستخدام:
#     HF_TOKEN=hf_xxx HF_USERNAME=yourname bash tools/deploy_hf.sh
#
#   ماذا يفعل السكريبت؟
#     - ينسخ كود المشروع إلى مجلد نظيف
#     - يضيف README.md بوصف Space (مطلوب من HF: sdk=docker + port 7860)
#     - يدفع الكود إلى مستودع الـ Space ← يبدأ البناء والنشر تلقائياً
#     - الإعدادات (SECRET_KEY / DATABASE_URL) تُضبط من
#       Settings ← Variables and secrets في صفحة الـ Space
# ============================================================
set -e

# --- التحقق من المدخلات ---
if [ -z "$HF_TOKEN" ] || [ -z "$HF_USERNAME" ]; then
    echo "❌ يجب تمرير HF_TOKEN و HF_USERNAME"
    echo "   مثال: HF_TOKEN=hf_xxx HF_USERNAME=yourname bash tools/deploy_hf.sh"
    exit 1
fi

SPACE_NAME="${HF_SPACE_NAME:-erp-system}"
SRC_DIR="$(cd "$(dirname "$0")/.." && pwd)"     # جذر المشروع
STAGE_DIR="/tmp/hf_space_$$"                     # مجلد تجهيز نظيف
SPACE_URL="https://huggingface.co/spaces/${HF_USERNAME}/${SPACE_NAME}"
SPACE_GIT="https://${HF_TOKEN}@huggingface.co/spaces/${HF_USERNAME}/${SPACE_NAME}"

echo "📦 تجهيز الحزمة من: $SRC_DIR"

# --- نسخ الملفات (بدون .git / instance / .venv / __pycache__) ---
mkdir -p "$STAGE_DIR"
cd "$SRC_DIR"
tar --exclude='.git' \
    --exclude='instance' \
    --exclude='.venv' \
    --exclude='__pycache__' \
    --exclude='.pytest_cache' \
    --exclude='.env.local' \
    --exclude='.env' \
    -cf - . | (cd "$STAGE_DIR" && tar -xf -)

# --- README.md الخاص بالـ Space (بيانات وصفية يقرؤها HF) ---
cat > "$STAGE_DIR/README.md" << 'EOF'
---
title: DNA ERP System
emoji: 🧬
colorFrom: blue
colorTo: indigo
sdk: docker
app_port: 7860
pinned: false
---

# نظام ERP — إدارة الموارد

نظام ERP عربي كامل: مبيعات، مشتريات، مخزون، محاسبة (قيود مزدوجة وتقارير مالية)،
وموارد بشرية (حضور، إجازات، رواتب).

## بيانات الدخول التجريبية
- مدير الشركة: `admin@demo.local` / `Demo#12345`

## ملاحظة
البيانات على القرص المؤقت تُصفَّر عند إعادة التشغيل —
اربط قاعدة Neon Postgres مجانية من Variables and secrets:
`DATABASE_URL = postgresql://...`
EOF

# --- الدفع إلى مستودع الـ Space ---
cd "$STAGE_DIR"
git init -q
git checkout -q -b main
git add -A

if ! git -c user.name="deploy" -c user.email="deploy@local" commit -qm "نشر نظام ERP"; then
    echo "❌ لا يوجد ما يُضاف — هل المشروع فارغ؟"
    exit 1
fi

echo "🚀 الدفع إلى ${SPACE_URL} ..."
if git push -q "$SPACE_GIT" main 2>/dev/null; then
    echo ""
    echo "✅ تم النشر — سيستغرق البناء ~3-5 دقائق"
    echo "   الرابط: https://${HF_USERNAME}-${SPACE_NAME}.hf.space"
    echo ""
    echo "🔑 خطوة مهمة بعد النشر — من صفحة الـ Space:"
    echo "   Settings ← Variables and secrets ← New secret:"
    echo "     SECRET_KEY   = مفتاح عشوائي طويل"
    echo "     (اختياري للثبات) DATABASE_URL = رابط Neon Postgres"
    echo "   بعد إضافة أي secret توقف الـ Space (Factory rebuild) ليعيد القراءة"
else
    echo "❌ فشل الدفع — تأكد من:"
    echo "   1. وجود الـ Space باسم: ${SPACE_NAME} (أو مرر HF_SPACE_NAME=الاسم)"
    echo "   2. صلاحية التوكن write"
    echo "   3. اسم المستخدم صحيح: ${HF_USERNAME}"
    exit 1
fi

# --- تنظيف ---
rm -rf "$STAGE_DIR"
