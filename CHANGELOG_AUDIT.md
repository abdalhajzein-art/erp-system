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

## 6) نسخة المستثمر والموبايل الاحترافية (Enterprise Release)

- **نقطة بيع سريعة (POS) كاملة** (`modules/pos/`):
  - مسار `/pos/` مع بحث لحظي ودعم ماسح الباركود (`Enter`)، سلة لمس سريعة، خصم، طرق دفع (`نقدي` / `بطاقة` / `تحويل`)، وحساب الباقي.
  - حفظ فعلي للمبيعات في جدول `pos_sales` (يُنشأ تلقائياً عبر `db.create_all()`) + **إيصال حراري 80mm** قابل للطباعة (`/pos/receipt/<sale_id>`).
- **سندات قبض وصرف مبسّطة فوق القيد المزدوج** (`modules/accounting/routes/voucher_routes.py`):
  - مسار `/accounting/vouchers/`: واجهة سهلة لأصحاب المحلات والمشاريع الصغيرة تولّد وتُرحّل تلقائياً قيد يومية مزدوج متوازن (`مدين`/`دائن`).
- **تحديث الأيقونات وإصلاح جميع مشاكل الموبايل من الفيديو**:
  - استبدال إيموجيات الشريط الجانبي بأيقونات **Lucide SVG** خطية أحادية اللون (مع الحفاظ على خفتها وسرعتها).
  - إضافة `static/uie/uie_polish.css`: شبكة زرّين متوازنة في بطاقة الشركة على الهاتف، لف البريد الإلكتروني بلا قص في جدول المستخدمين، تمرير أفقي سلس لجدول القيود اليومية، وتحويل سطور نموذج **«قيد يومية جديد»** إلى بطاقات مريحة من صفّين على الهواتف.

---

## 7) إغلاق الفجوات الوظيفية الأساسية (Complete Release)

- **ربط نقطة البيع (POS) بالمخزون والمحاسبة تلقائياً** (`modules/pos/routes/pos_routes.py`):
  - كل عملية `/pos/checkout` تخصم الكمية تلقائياً من `InventoryItem.on_hand` وتوثّق حركة `OUT` في `StockMovement` (`reference_type="pos_sale"`).
  - تولّد تلقائياً قيد يومية مزدوج متوازن `JournalEntry` (`source="pos_sale"`, `status="posted"`) عند توفّر حساب أصول وحساب إيرادات في دليل الحسابات.
- **إكمال واجهات وحدة الشحن والتسليم (`shipments`)**:
  - بناء `modules/shipments/routes/shipments_pages.py` وقالب `modules/shipments/templates/shipments/index.html` مع شريط مؤشرات KPI وتصفية حسب الحالة، وتسجيل `shipments_pages_bp` في `app.py` ورابطه في الشريط الجانبي بأيقونة Lucide SVG.
- **توحيد لغة تصميم المؤشرات والحالات** في `static/uie/uie_polish.css`:
  - إضافة أصناف `.kpi-grid` / `.kpi-card` / `.status-pill` الموحدة عبر الأقسام.

---

## 8) دعم ثنائي اللغة (عربي RTL / إنجليزي LTR)

- إنشاء محرك `core/i18n.py` بدون اعتماديات خارجية (قراءة اللغة من `session["lang"]`).
- تسجيل مسار `/lang/<code>` (`ar` أو `en`) وحاقن `t()`, `current_lang`, `current_dir` في `app.py` مع حماية من open-redirect.
- جعل `<html lang="..." dir="...">` ديناميكياً في `templates/base.html` مع قواعد أمان `[dir="ltr"]` في `static/uie/uie_polish.css`.
- إضافة زر تبديل اللغة **`EN / العربية`** وترجمة الشريط الجانبي الكامل وشاشة تسجيل الدخول `login.html` كنواة قابلة للتوسعة لأي قالب جديد عبر `{{ t('key', 'النص العربي') }}`.

---

## 9) الفوترة والاشتراكات (SaaS Billing) + ربط المحرك الموحد

- **وحدة الفوترة والاشتراكات (`modules/billing/`)**:
  - نموذج `SubscriptionInvoice` في `modules/billing/models/billing_model.py` (يُنشأ تلقائياً عبر `db.create_all()`).
  - لوحة تحكم مالك المنصة **`/billing/`**: عرض `MRR` والمدفوع والمعلّق، إصدار فاتورة شهرية بضغطة واحدة، تأكيد الدفع (يفعّل الشركة ويحدّث باقتها وحد المستخدمين تلقائياً)، وإيقاف الشركات المتأخرة.
  - صفحة الشركة **`/billing/my-plan`**: تعرض الباقة الحالية والحالة وحد المستخدمين وسجل فواتير الاشتراك.
- **تفعيل المحرّك الموحّد `UIEDocumentEngine`** داخل صفحتي `sales_orders/index.html` و`purchase_orders/index.html` عبر زر **`⚡ إنشاء سريع (المحرّك الموحّد)`**، مع الإبقاء على ملفات JS القديمة سليمة حتى التحقق الحي من كافة سلاسل الموافقات والمرتجعات.

---

## 10) الامتثال الضريبي (VAT / ZATCA QR) + قفل الفترات + استيراد Excel/CSV

- **وحدة الضرائب والامتثال (`modules/tax_compliance/` ← `/compliance/`)**:
  - إعدادات `TaxSetting` مع قوالب دول جاهزة (السعودية 15% ZATCA، مصر 14% ETA، الإمارات 5%، الأردن 16%، البحرين 10%، عُمان 5%، سوريا/مخصص).
  - مولّد حمولة **ZATCA Phase-1 QR (TLV Base64)** مدمج بلا حزم خارجية ومربوط تلقائياً بإيصال نقطة البيع الحراري `/pos/receipt/<sale_id>` مع تفصيل ضريبة القيمة المضافة.
  - تقرير إقرار ضريبة المخرجات (`Output VAT`) المحسوب من مبيعات POS.
  - **قفل الفترات المحاسبية / السنة المالية (`FiscalPeriodLock`)**: يمنع ترحيل السندات (`voucher_routes.py`) داخل أي فترة مقفلة.
- **مركز استيراد Excel / CSV (`modules/import_center/` ← `/import/`)**:
  - استيراد بضغطة واحدة لملفات `.xlsx` و`.csv` للأصناف والعملاء مع دعم العناوين العربية والإنجليزية، وتخطي التكرارات، وقوالب CSV جاهزة للتنزيل.

---

## 10) محرك VAT كامل + QR زكوي حقيقي + سلسلة السلامة المالية + إغلاق ثغرات

### إصلاح انحدار (regression) كشفه تشغيل جناح الاختبارات
- **النسخة السابقة كانت تعطي 14 فشلاً / 49 نجاحاً وليس 63/63**: hotfix سابق حذف سطر `TESTING` من
  `config.py`، فعادت حماية CSRF تعمل داخل الاختبارات وردّت كل POST مجرّد بـ 403. أُعيد السطر؛
  **النتيجة الآن 96/96** (63 أصلياً + 33 جديداً).
- **الدرس**: لا يُرفع أي commit قبل `pytest tests/`. لاحظ أيضاً: `pytest` وحده يجمع سكربتات
  `tools/test_*.py` الغير مخصصة للاختبار ويفشل — الاستخدام الصحيح `pytest tests/`.

### محرك ضريبة القيمة المضافة (`services/vat_engine.py`)
- إقرار **حسب الفترة** (شهر / ربع / سنة / مخصص) بعد أن كان تجميعاً من بداية الزمن.
- **ضريبة المخرجات** (مبيعات POS + أوامر البيع المعتمدة) و**ضريبة المدخلات** (أوامر الشراء
  المعتمدة/المستلمة — تُستخدم `tax_amount` المسجلة على الأمر إن وُجدت) و**الصافي المستحق**.
- تصدير CSV مع BOM (يفتح بالعربية في Excel) من `/compliance/vat/export.csv`.
- **غير مشمول بعد**: المرتجعات، الإعفاءات، الآلية العكسية.

### رمز ZATCA QR حقيقي (`services/zatca_service.py`)
- كان النص Base64 يُطبع كنص غير قابل للمسح. الآن **SVG مضمّن** يُرسم من مصفوفة `qrcode`
  (بايثون خالص، بلا PIL). **مُتحقق منه بفك الترميز فعلياً**: اختبار مؤتمت يرسم المصفوفة
  PNG ويفكّها بـ OpenCV، ويفك ترميز QR من **لقطة شاشة الإيصال الفعلية** بنجاح.
- **المرحلة الثانية (Phase 2) غير منفَّذة**: التوقيع التشفيري (CSID) وإرسال الفاتورة لواجهة
  فاتورة. الموجود هو Phase 1 كامل + UUID الفاتورة. **لا يُدَّعى امتثال Phase 2 قبل الربط.**

### سلسلة السلامة المالية (`services/fiscal_chain.py`)
- كل فاتورة POS تُختم عند الإصدار: `invoice_uuid` + `prev_hash` + `doc_hash`
  (SHA-256 فوق بصمة السابقة + المستند المُطبَّع). تُعرض على الإيصال.
- `verify_chain()` يكشف: **تعديل مبلغ/بند بعد الإصدار** (`tampered`)، **حذف فاتورة من المنتصف**
  أو إعادة ترتيب (`chain_break`). الفواتير القديمة تُبلَّغ «غير مختومة» ولا تكسر السلسلة.
- نفس الأساس المضاد للتلاعب في أنظمة الصناديق المقنّنة (فرنسا مثلاً) — وهو **كشف لا منع**:
  من يعيد كتابة الجدول كله يستطيع إعادة الختم. التثبيت الخارجي خارج النطاق عمداً.
- ترقية آمنة لقواعد البيانات القائمة: الأعمدة تُضاف تلقائياً عند الإقلاع (مُتحقق منه على
  قاعدة قديمة Schema بإجراء smoke test — البيانات القديمة سليمة، والإقلاع مرتين idempotent).

### قفل الفترات أصبح بأسنان
- كان مفروضاً على السندات فقط. الآن على **طبقة الخدمة المحاسبية**: `post_journal_entry`،
  `create_journal_entry(auto_post=True)`، و**إلغاء قيد مرحّل** داخل فترة مقفلة — فتشمل
  الواجهة والـ API والقيد التلقائي. و**POS checkout** يردّ 409 ولا يُنشئ فاتورة.

### إغلاق ثغرة الصلاحيات + سجل تدقيق
- كانت `/compliance/*` محمية بـ `login_required` فقط: أي Viewer كان يغيّر نسبة الضريبة ويفتح
  فترة مقفلة. الآن `compliance.view` (قراءة) و`compliance.manage` (إعدادات/قفل).
- **إسناد تلقائي idempotent** للأدوار القائمة: من يملك `accounting.post` يحصل على
  `compliance.manage`، ومن يملك `accounting.view` على `compliance.view` — فلا تُقفل الصفحة
  عن مالكي الشركات الحاليين (`backfill_inherited_permissions`).
- **`ComplianceAuditLog`**: كل تغيير إعدادات/قفل يسجّل من ومتى وماذا تغيّر (قبل/بعد) والـ IP.

### اختبارات جديدة (`tests/test_tax_compliance.py` — 33 اختباراً، منها fallback غياب مكتبة qrcode)
TLV round-trip وطول البايتات العربية، فك ترميز QR فعلي، حساب VAT والفترات، تصفية الفترة
والصافي، السلسلة (سليمة/عبث/حذف/قديمة)، ختم checkout والـ QR بالإيصال، 409 عند القفل،
قفل القيود (ترحيل/إلغاء/إنشاء)، RBAC (403/قراءة فقط/إدارة)، التدقيق، تصدير CSV، الإسناد.
