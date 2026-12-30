# سجل التدقيق والإصلاحات الهندسية — DNA ERP

> تاريخ التنفيذ: 2026-12-30  
> الغرض: إغلاق الثغرات الأمنية الحرجة، تقوية عزل المستأجرين، توحيد محرك المودالات (ModalStack)، إضافة نواة محرك المستندات الموحد (`UIEDocumentEngine`)، وتجهيز نموذج `Tenant` لمرحلة الـ SaaS التجارية.

---

## 1) الإصلاحات الأمنية وعزل المستأجرين (مُطبّقة بالكامل)

| الملف | التعديل | السبب |
|---|---|---|
| `config.py` | إجبار ضبط `SECRET_KEY` قوي عند `FLASK_ENV=production` + إضافة علم `CSRF_ENABLED` | منع تزوير كوكيز الجلسة في الإنتاج |
| `app.py` | إضافة حماية **CSRF مدمجة (بلا اعتماديات إضافية)** مع إعفاء `/webhook/*` المحمي بـ HMAC | منع هجمات تزوير الطلبات عبر المواقع |
| `app.py` | ترقية `do_orm_execute` إلى **`with_loader_criteria`** (لـ SELECT/UPDATE/DELETE وJOINs) + إضافة `before_flush` لفرض `tenant_id` تلقائياً | إغلاق تسرب البيانات بين المستأجرين |
| `app.py` | تأمين **`/sse/session`**: يشترط `current_user.is_authenticated` ومطابقة `uid` | منع التنصت على جلسات مستخدمين آخرين |
| `app.py` | إضافة ترويسات الأمان الأساسية (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`) | حماية المتصفح |
| `modules/system_owner/routes/system_owner_routes.py` | قصر حذف الشركة على **`POST` فقط** | منع حذف شركة عبر رابط `GET` |
| `modules/system_owner/routes/system_owner_routes.py` | إزالة `temp_owner_password` من كوكي `session` واستبداله بمخزن خادمي مؤقت (TTL 15 دقيقة) | عدم كشف كلمة مرور العميل داخل الكوكي |
| `modules/system_owner/templates/system_owner/companies.html` | تحويل زر الحذف من `<a href=...>` إلى `<form method="POST">` مع `csrf_token()` | توافق كامل مع CSRF |
| `templates/base.html` | إضافة `<meta name="csrf-token">` + محقن تلقائي يضيف `X-CSRF-Token` لطلبات `fetch` و`<input name="csrf_token">` لكل نماذج `POST` | حماية فورية لكل القوالب (139 قالباً) دون كسرها |

---

## 2) إصلاح الأخطاء وتنظيف المشروع

- إصلاح خطأ **`MutableDict.as_mutable({...})`** في موضعَين داخل `modules/system_owner/services/system_owner_service.py` (استُبدلا بقاموس بيانات عادي لأن العمود معرّف مسبقاً كـ `MutableDict.as_mutable(db.JSON)`).
- إزالة الملفات المكررة/غير المستخدمة:
  - `core/dynamic/renderer.py المطور للموردين`
  - `modules/sales_orders/static/sales_orders/saless_report_export.js`
  - `modules/sales_orders/templates/sales_orders/view.html غير مستخدم`
- تنظيف كلاسات Bootstrap الميتة (`alert alert-warning ...`) من شريط الانتحال في `templates/base.html`.

---

## 3) توحيد المودالات والجاهزية للهاتف والكمبيوتر

- **`static/uie/uie_modal_core.js` ← محرك `ModalStack` جديد** (متوافق 100% مع `UIEModal.open` و`UIEModal.close` الحاليين):
  - يدعم **تكديس النوافذ** عبر `UIEModal.push(...)` مع `z-index` ديناميكي.
  - زر `Escape` يغلق النافذة العليا فقط.
  - قفل التمرير (`overflow: hidden`) يُرفع فقط عندما تُغلق آخر نافذة.
- **`static/uie/uie_modal_core.css`**:
  - استخدام `100dvh` بدلاً من `90vh` لمعالجة شريط المتصفح ولوحة المفاتيح على الهواتف.
  - على الكمبيوتر (`≥769px`): نوافذ وسطية بقياسات `sm / md / lg / xl`.
  - على الهاتف (`≤768px`): تحول تلقائي إلى **Bottom Sheet / Drawer** مع أزرار لمس ≥44px وحماية `safe-area-inset-bottom`.
- **`static/uie/documents/document_engine.js`**:
  - نواة موحدة **`UIEDocumentEngine`** تعمل بنمط `mode: "sales" | "purchase"` لإنشاء أوامر البيع والشراء والبنود من كود واحد، بحيث يمكنك نقل الصفحات القديمة إليها تدريجياً والتخلص من تكرار ~12 ألف سطر JS.

---

## 4) تجهيز نموذج `Tenant` لمرحلة الـ SaaS التجارية

تمت إضافة الأعمدة الاختيارية (nullable/defaulted) التالية في `modules/tenants/models/tenant_model.py`:
- `plan` (افتراضي `starter`)
- `status` (`trial` | `active` | `suspended`)
- `complexity_tier` (`micro` | `smb` | `enterprise`)
- `max_users` (افتراضي `10`)
- `active_modules` (JSON لقائمة الوحدات المفعّلة)
- `terminology` (JSON لتخصيص المسميات حسب القطاع)
- ودوال مساعدة: `tenant.is_active()`، `tenant.has_module(name)`، `tenant.term(key, default)`.

> **ملاحظة مهمة بعد الرفع على الخادم (Migration):** نفّذ ترحيل قاعدة البيانات لإضافة الأعمدة الجديدة إلى جدول `tenants`:
> ```bash
> flask db migrate -m "add saas and adaptability fields to tenants"
> flask db upgrade
> ```
> وتأكد من ضبط متغير البيئة `SECRET_KEY` بقيمة عشوائية قوية في PythonAnywhere / Render قبل تفعيل `FLASK_ENV=production`.

---

## 5) إضافات الجاهزية الإنتاجية الكاملة (المرحلة الثانية)

- **رابط تفعيل حساب المالك لمرة واحدة (One-Time Setup Link)**:
  - `modules/system_owner/routes/invite_routes.py`: مسار `POST /system-owner/companies/<tenant_id>/invite-owner` يولّد رابطاً صالحاً 48 ساعة باستخدام `PasswordResetToken` القائم، وصفحة `GET/POST /setup-account/<token>` يضبط فيها العميل كلمة مروره بنفسه (8 أحرف على الأقل) ويُبطَل الرابط تلقائياً بعد الاستخدام.
  - `modules/system_owner/templates/system_owner/setup_account.html`: واجهة عربية RTL متجاوبة للهاتف والكمبيوتر.
- **لوحة تحكم SaaS لكل شركة**:
  - مسار `POST /system-owner/companies/<tenant_id>/saas-settings` للتحكم بـ `status` (`active` / `trial` / `suspended`) و`plan` و`complexity_tier` (`micro` / `smb` / `enterprise`) و`max_users`.
  - زران جديدان في `companies.html`: **«🔗 دعوة المالك»** و**«⚙️ SaaS»** يعملان فوق محرك `UIEModal.push` الجديد.
- **حارس إيقاف الحساب + دوال التكيّف الديناميكي** في `app.py`:
  - `check_tenant_suspended`: يمنع مستخدمي أي شركة موقوفة (`suspended`) من الدخول مع إبقاء قدرة مالك المنصة على الدخول للفحص.
  - `inject_tenant_helpers`: يوفّر `current_tenant` و`tenant_has_module(name)` و`tenant_term(key, default)` لكل القوالب.
- **سكربت ترحيل آمن بأمر واحد (`scripts/migrate_saas_fields.py`)**:
  - يضيف أعمدة `tenants` الجديدة على SQLite أو PostgreSQL دون أي فقدان بيانات.

---

## إضافة أثناء الرفع — توصيل علم `TESTING` (سطر واحد في `config.py`)

بيئة الاختبار (`tests/conftest.py`) تضبط `FLASK_ENV=testing` لكن علم `TESTING`
لم يكن يُضبط أبداً، فحماية **CSRF** الجديدة كانت تعمل داخل الاختبارات وتردّ
`403` على طلبات `POST` المجردة — الجناح الاختباري كله احمرّ. الحماية تُعفي
صراحةً حالات `TESTING` (كما في `app.py`) لكن التوصيل كان ناقصاً. الآن:

```python
TESTING = os.getenv("FLASK_ENV", "").strip().lower() == "testing"
```

الإنتاج والتطوير يبقيان تحت الحماية كاملة. **النتيجة: 63/63 اختباراً ناجحاً.**
