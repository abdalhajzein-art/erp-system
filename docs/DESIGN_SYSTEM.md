# دليل نظام التصميم — DNA ERP (UIE 2.0)

> **الغرض:** مرجع واحد لأي مطوّر أو مساعد ذكي يعدّل الواجهة، حتى لا يعود التشتت.
> **القاعدة الذهبية:** الألوان والمسافات والأنصاف والحركة تأتي من `static/uie/tokens.css`،
> والأيقونات من `static/uie/icons.js`، ولا شيء مكتوب يدوياً في ملفات الوحدات.

---

## 1) لماذا هذا الملف؟

مسح 2026-12-30 (قبل UIE 2.0) وجد في الكود:

| المؤشر | قبل | المعنى |
|---|---|---|
| ألوان ثابتة (hex) في CSS الوحدات | 1,392 (299 درجة مختلفة) | نظام الرموز شكلي؛ كل وحدة تلون وحدها |
| إيموجي كأيقونات | 710 موضعاً في 147 ملفاً | أيقونات تختلف بين الأجهزة، بلا حجم ولا لون موحّد |
| `!important` | 161 | صراع خاصوصية بين الملفات |
| أنماط مضمّنة `style=` | 551 | تنسيق خارج CSS لا يمكن إعادة استخدامه |
| ملفات CSS متطابقة منسوخة | 7 أزواج (عملاء/موردون، بيع/شراء) | أي تعديل يُنسخ مرتين وينسى |
| نقاط تكيّف مختلفة | 9 (480/576/600/700/768/769/900/1024…) | لا يوجد سلم موحّد؛ ثغرة 769–899px بلا تنقّل |
| `alert()` أصلي | 113 موضعاً | حجب للواجهة ومظهر مختلف على كل جهاز |

كل ذلك يُقاس آلياً الآن: `python scripts/design_lint.py` (وفي CI على كل push).

## 2) البنية

```
static/uie/
  tokens.css      ← الرموز (الألوان الدلالية، المسافات، الأنصاف، الطباعة، الظلال، z-index، الحركة)
  shell.css       ← هيكل التطبيق: شريط علوي، تنقّل سفلي، درج، رؤوس صفحات، أزرار، حقول، شارات، حالات
  shell.js        ← سلوك الهيكل: الدرج، الرابط النشط، alert()→تنبيه، UIE.confirm، التحميل الكسول
  icons.js        ← 103 أيقونات خطية موحّدة (24×24، سماكة 1.75) + هيدرات data-icon
  uie_modal_core.* ← محرك المودالات (ورقة سفلية على الجوال، حبس تركيز، إرجاع تركيز)
  uie_*.css/js    ← مكونات الواجهة القديمة (تبقى للتوافق)
```

ترتيب التحميل في `templates/base.html`: `theme.css` → `tokens.css` → `uie/*.css` → `shell.css` (الأخير يفوز عند تساوي الخصوصية).

## 3) الرموز (Design Tokens)

| العائلة | أمثلة | الاستخدام |
|---|---|---|
| الأسطح | `--surface-base / raised / card / hover / sunken` | خلفيات الصفحة والبطاقات والحقول |
| النص | `--text-primary / secondary / muted / disabled / on-brand` | نصوص بثلاث درجات هرمية |
| الحدود | `--border-subtle / default / strong / focus` | حدود وحلقات تركيز |
| العلامة | `--brand-50 … --brand-700` | الأزرار الرئيسية، الرابط النشط |
| الحالات | `--success-fg/bg/brd`, `--warning-*`, `--danger-*`, `--info-*`, `--neutral-*` | شارات، مؤشرات، تنبيهات |
| المسافات | `--sp-1 … --sp-12` (سلّم 4px) | كل الهوامش |
| الأنصاف | `--radius-xs … xl, pill` | |
| الطباعة | `--font-sans`, `--fs-xs … 3xl`, `--fw-*` | |
| الظلال | `--shadow-sm / md / lg` | |
| الطبقات | `--z-sticky / topbar / overlay / drawer / modal / toast` | لا أرقام z-index يدوية |
| الحركة | `--motion-fast / base / slow`, `--ease-out` | وتُصفَّر تلقائياً مع `prefers-reduced-motion` |

الأسماء القديمة (`--bg`, `--bg-card`, `--accent`, `--border`, `--text-soft`…) ما زالت تعمل وتشير إلى الرموز الجديدة. **لا تستخدمها في كود جديد.**

الوضع الفاتح **مفعَّل** منذ المرحلة 5: `static/uie/theme_toggle.js` يضبط `data-theme="light"` على `<html>`
من `localStorage` (وزر الشمس/القمر في رأس القائمة الجانبية والشريط العلوي)، وسكربت مبكّر في `base.html`
يمنع الوميض. صار كل CSS الوحدات يعتمد الرموز، فلا جزيرة داكنة.

## 4) الهيكل على الجوال (Mobile-first)

| العنصر | < 768px (جوال) | 768–1023px (لوحي) | ≥ 1024px (سطح مكتب) |
|---|---|---|---|
| شريط علوي `uie-topbar` | قائمة + الشعار + إشعارات + لغة | نفسه | مخفي |
| تنقّل سفلي `uie-bottomnav` | 4 وجهات حسب الصلاحيات + «المزيد» | نفسه | مخفي |
| القائمة الجانبية `#sidebar` | درج ينزلق من جهة البداية مع خلفية معتمة | درج | دائمة (260px) |
| المودال | ورقة سفلية بمقبض سحب، أزرار 48px | ورقة سفلية | نافذة حوارية وسطية |
| التنبيهات | أسفل الشاشة فوق شريط التنقل | | أعلى البداية |

آلية الدرج **واحدة**: `body.nav-open` + `#uie-overlay` (تُديرها `shell.js`). لا تضف آلية أخرى.

## 5) الأيقونات

```html
<span class="uie-icon" data-icon="users"></span>            <!-- 20px -->
<span class="uie-icon uie-icon-sm" data-icon="check"></span> <!-- 16px -->
<button class="uie-icon-btn" aria-label="الإشعارات"><span class="uie-icon" data-icon="bell"></span></button>
```
```js
UIE.icon('x')                 // يرجع نص SVG
UIE.hydrateIcons(container)   // يملأ أي data-icon جديد (يعمل تلقائياً عبر MutationObserver)
UIE.replaceEmoji(container)   // يحوّل الإيموجي المعروفة إلى أيقونات (للترحيل)
```
- لا إيموجي كأيقونة في واجهات النظام (الإيموجي مسموح في محتوى المستخدم نفسه فقط).
- لا `<i class="fa …">`: Font Awesome غير محمّل في المشروع (الرابط كان خاطئاً 404).

## 6) المكوّنات (أسماء الأصناف)

| المكوّن | الأصناف | ملاحظات |
|---|---|---|
| زر | `.uie-btn` + `.primary / .danger / .light / .small / .uie-btn-lg` | 44px على الجوال |
| حقل | `.uie-field > .uie-label + .uie-input/.uie-select/.uie-textarea + .uie-hint` | 16px على الجوال (منع تكبير iOS) |
| شارة | `.uie-badge` + `.primary / .success / .warning / .danger / .info / .muted` | خلفية ملطّفة + نص ملوّن + حد |
| مؤشر حالة | `.uie-dot` + `-success / -warning / -danger / -info / .live` | |
| شريحة فلتر | `.uie-chip` + `.is-active` | |
| تبديل أقسام | `.uie-segmented > button.is-active` | بديل صفوف التبويبات التي تتجاوز الشاشة |
| عدّاد | `.uie-count` | |
| قائمة صفوف | `.uie-list > .uie-list-item > .uie-list-lead / -main / -trail` | بديل الجداول على الجوال |
| حالة فارغة | `.uie-empty > .uie-icon + .uie-empty-title + .uie-empty-text` | |
| تحميل | `.uie-skeleton .uie-skeleton-line / -title / -card`، `.uie-spinner`، `.uie-loading` | |
| رأس صفحة | `.uie-page > .uie-header > .uie-title + .uie-subtitle` | يلتف ولا يقطع |
| شريط إجراءات ثابت | `.uie-sticky-actions` | للنماذج الطويلة |
| تنبيه | `UIE.notify.success/error/info/warning(msg)` | |
| تأكيد | `await UIE.confirm({title, message, danger: true})` → `boolean` | بديل `confirm()` الأصلي |
| مودال | `UIEModal.open({title, size, body, footer:[{label,type,action,icon,onClick}], onClose, initialFocus})` | `size`: sm/md/lg/xl/auto |
| لوحة الانتقال السريع | `Ctrl/⌘ + K` أو أي زر `[data-cmdk-open]` — `static/uie/cmdk.css` + `cmdk.js`، النتائج من `GET /api/quick-search?q=` | الوحدات تُقرأ من القائمة الجانبية (مفلترة بالصلاحيات) |
| مبدّل الوضع | `[data-theme-toggle]` — `static/uie/theme_toggle.js` | القيمة في `localStorage.dna-theme` |
| روابط عميقة | `/customers?open=<id>` · `/items?open=<id>` · `/suppliers?open=<id>` · `/sales-orders/?open=<id>` · `/purchase-orders/?open=<id>` · `?new=1` (أصناف/عملاء/موردون) | تفتح سجلًا أو نافذة إنشاء مباشرة بعد التحميل |
| نقطة البيع | `static/uie/uie_pos.css` (`.pos-*`) | أهداف لمس ≥ 44px، سلة لاصقة، ورقة سفلية على الجوال |
| لوحة القيادة | `modules/dashboard/static/dashboard_exec.css` (`.dx-*`) + `dashboard_charts.js` | ألوان الرسوم من الرموز وقت الرسم |

## 7) قواعد إلزامية (يراقبها `design_lint.py`)

1. **لا قيم لون ثابتة** في CSS الوحدات — استخدم `var(--…)`.
2. **لا إيموجي** كأيقونة في القوالب أو JS — استخدم `data-icon`.
3. **لا `!important`** إلا الاستثناءات الخمسة المسموحة في `shell.css`:
   `[hidden]`، حجم خط الحقول 16px على الجوال (متطلب iOS)، وقواعد تقليل الحركة الثلاث.
4. **لا CDN غير مثبّت الإصدار** — المكتبات تُوضع محلياً في `static/libs/` (انظر `VERSIONS.txt`).
5. **لا `style=""`** في القوالب — أصناف أو رموز.
6. **لا `alert()`** في كود جديد — `UIE.notify` / `UIE.confirm` (القديم يعمل تلقائياً كتنبيه نظام).
7. **أهداف لمس ≥ 44px** و**حقول 16px** على الجوال.
8. كل الخصائص **اتجاهية** (`inset-inline-start`, `margin-inline`, `padding-inline`) لتعمل مع RTL/LTR.

## 8) حالة الترحيل (المرحلة 5 — 2027-01-02)

**مُرحَّل:** الألوان بالكامل — لا قيمة hex/rgb ثابتة خارج `tokens.css` (كانت 1,472 + 519). تمّ ذلك بأداة
`scripts/design_migrate.py` (تصنيف دلالي حسب الخاصية: نص/سطح/حد/ظل، وتطبيع القيم الاحتياطية داخل `var()`).
`!important` من 362 إلى 252: حُذف 110 إعلانًا بعد تدقيق بالمتصفح (`important_audit` يعبر 173 صفحة على عرضي
سطح المكتب والجوال، يزيل الأولوية ثم يتحقق أن الأنماط المحسوبة لم تتغير؛ ما بقي مطلوب فعلاً أو داخل مودالات
غير مفتوحة أو حالات `:hover`). الإيموجي من 654 إلى 330 عبر `scripts/design_emoji_migrate.py` (استبدال محافظ
في محتوى العناصر فقط). القوالب الأساسية (لوحة التحكم، نقطة البيع، الإيصال) بلا أي نمط مضمّن.

**لم يُرحَّل بعد (الأرقام الحالية في `scripts/design_baseline.json`):** 330 إيموجي (معظمها في تعليقات الكود
وسلاسل `console.error` وخارج محتوى العناصر)، 595 نمطاً مضمّناً في وحدات أخرى (أكثرها: tax_compliance،
setup_account، billing_admin، import_center)، 252 `!important` (مطلوبة أو غير قابلة للتحقق آليًا).

**طريقة الترحيل لوحدة:**
1. شغّل `python scripts/design_lint.py` وسجّل الأرقام.
2. الألوان: `python scripts/design_migrate.py` (تقرير) ثم `--apply path/to/module.css`.
3. الإيموجي: `python scripts/design_emoji_migrate.py --apply path/to/template.html`.
4. استبدل `alert()` بـ `UIE.notify`، و`confirm()` بـ `UIE.confirm` حيث يمكن.
5. احذف نسخ CSS المكررة واستخدم مكونات `shell.css`.
6. أعد تشغيل الفحص: يجب ألا ترتفع الأرقام (والأفضل أن تنخفض)، ثم `python scripts/design_lint.py --update` عند الانخفاض لتحديث الأساس.

**طريقة الترحيل لوحدة:**
1. شغّل `python scripts/design_lint.py` وسجّل الأرقام.
2. استبدل قيم الألوان في CSS الوحدة بالرموز (`#262626 → var(--surface-card)` …).
3. استبدل الإيموجي بـ `data-icon` (يمكن استخدام `UIE.replaceEmoji` كدليل للاستبدالات ثم تثبيتها في القالب).
4. استبدل `alert()` بـ `UIE.notify`، و`confirm()` بـ `UIE.confirm` حيث يمكن.
5. احذف نسخ CSS المكررة واستخدم مكونات `shell.css`.
6. أعد تشغيل الفحص: يجب ألا ترتفع الأرقام (والأفضل أن تنخفض)، ثم `python scripts/design_lint.py --update` عند الانخفاض لتحديث الأساس.
