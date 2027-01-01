# tools/legacy — سكربتات مؤرشفة (غير جزء من التطبيق)

ملفات نُقلت من جذر المستودع في PR #4 (المرحلة 3) للتنظيف. **لا تُستخدم في الإنتاج
ولا يُشير إليها أي كود أو مستند**، وبعضها يستورد وحدات لم تعد موجودة (`models.*`) فلا
يعمل كما هو — حُفظت للمرجعية فقط:

| الملف | ما كان يفعله | ملاحظة |
|---|---|---|
| `seed_purchase_orders.py` | بيانات أوامر شراء تجريبية | يستورد `models.purchase_orders` غير الموجود؛ البديل الرسمي: `scripts/bootstrap_demo.py` |
| `seed_test_data.py` | بيانات مورد/صنف/أمر شراء تجريبية | يستورد `from app import create_app, db` و`models` غير الموجود؛ البديل: `scripts/bootstrap_demo.py` |
| `merge_suppliers.py` | إضافة مجموعات الموردين إلى `trade.kg.json` | سكربت تحرير KG لمرة واحدة (يقرأ الملف من مجلد العمل الحالي) |
| `sse.py` | Blueprint قديم للمسار `/sse/session` | غير مستورد في أي مكان؛ المسار الفعلي معرّف داخل `app.py` |

`pytest.ini` يجمع الاختبارات من `tests/` فقط، و`compileall` في CI يفحص `app.py wsgi.py core modules`
فهذه الملفات خارج نطاق التشغيل والفحص.
