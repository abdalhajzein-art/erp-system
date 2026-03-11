/* ============================================================
   UIE CUSTOMER DYNAMIC FIELDS — CALM PRO FINAL VERSION
   - كل الحقول الإضافية لكل نوع عميل
   - متوافقة 100% مع UIE + Filters + Listing + Modals
============================================================ */

window.CustomerDynamicFields = {

    types: {

        /* 👤 فرد */
        individual: [
            { key: "national_id", label: "الرقم الوطني" },
            { key: "birthdate", label: "تاريخ الميلاد" },
            { key: "gender", label: "الجنس" },
            { key: "job", label: "المهنة" },
            { key: "notes", label: "ملاحظات" }
        ],

        /* 🏢 شركة */
        company: [
            { key: "company_name", label: "اسم الشركة" },
            { key: "registration", label: "السجل التجاري" },
            { key: "tax_number", label: "الرقم الضريبي" },
            { key: "industry", label: "القطاع" },
            { key: "employees_count", label: "عدد الموظفين" },
            { key: "billing_address", label: "عنوان الفاتورة" },
            { key: "payment_terms", label: "شروط الدفع" },
            { key: "credit_limit", label: "سقف الائتمان" },
            { key: "contact_person", label: "الشخص المسؤول" },
            { key: "contact_phone", label: "هاتف المسؤول" }
        ],

        /* 🩺 طبيب */
        doctor: [
            { key: "specialty", label: "الاختصاص" },
            { key: "license_number", label: "رقم الترخيص الطبي" },
            { key: "clinic_phone", label: "هاتف العيادة" },
            { key: "clinic_address", label: "عنوان العيادة" },
            { key: "work_hours", label: "أوقات الدوام" },
            { key: "hospital_affiliation", label: "المستشفى المرتبط" },
            { key: "professional_email", label: "البريد المهني" }
        ],

        /* 🚚 مورد */
        supplier: [
            { key: "supply_type", label: "نوع التوريد" },
            { key: "company_name", label: "اسم الشركة" },
            { key: "registration", label: "رقم السجل" },
            { key: "contact_person", label: "الشخص المسؤول" },
            { key: "contact_phone", label: "هاتف المسؤول" },
            { key: "delivery_days", label: "أيام التوريد" },
            { key: "payment_terms", label: "شروط الدفع" }
        ],

        /* 🧑‍⚕️ مريض */
        patient: [
            { key: "medical_id", label: "الرقم الطبي" },
            { key: "birthdate", label: "تاريخ الميلاد" },
            { key: "blood_type", label: "فصيلة الدم" },
            { key: "chronic", label: "الأمراض المزمنة" },
            { key: "allergy", label: "الحساسية" },
            { key: "insurance_company", label: "شركة التأمين" },
            { key: "insurance_number", label: "رقم التأمين" },
            { key: "last_visit", label: "آخر زيارة" }
        ],

        /* 💊 صيدلية */
        pharmacy: [
            { key: "pharmacy_name", label: "اسم الصيدلية" },
            { key: "license_number", label: "رقم الترخيص" },
            { key: "pharmacist", label: "اسم الصيدلاني" },
            { key: "pharmacy_phone", label: "هاتف الصيدلية" },
            { key: "address", label: "العنوان" },
            { key: "work_hours", label: "ساعات العمل" },
            { key: "delivery_service", label: "خدمة التوصيل" }
        ],

        /* 🔬 مختبر */
        lab: [
            { key: "lab_name", label: "اسم المختبر" },
            { key: "accreditation", label: "رقم الاعتماد" },
            { key: "technical_manager", label: "المدير الفني" },
            { key: "lab_phone", label: "رقم التواصل" },
            { key: "analysis_types", label: "أنواع التحاليل" }
        ],

        /* 🏥 مستشفى */
        hospital: [
            { key: "hospital_name", label: "اسم المستشفى" },
            { key: "hospital_type", label: "نوع المستشفى" },
            { key: "license_number", label: "رقم الترخيص" },
            { key: "director", label: "المدير العام" },
            { key: "reception_phone", label: "رقم الاستقبال" },
            { key: "beds_count", label: "عدد الأسرة" },
            { key: "services", label: "الخدمات المتوفرة" }
        ],

        /* 🛒 تاجر */
        trader: [
            { key: "trade_type", label: "نوع التجارة" },
            { key: "registration", label: "رقم السجل" },
            { key: "shop_name", label: "اسم المتجر" },
            { key: "monthly_volume", label: "حجم المبيعات الشهري" },
            { key: "preferred_payment", label: "طريقة الدفع المفضلة" }
        ],

        /* 🏛 منظمة */
        organization: [
            { key: "org_name", label: "اسم المنظمة" },
            { key: "org_type", label: "نوع المنظمة" },
            { key: "license_number", label: "رقم الترخيص" },
            { key: "contact_person", label: "الشخص المسؤول" },
            { key: "country", label: "الدولة" },
            { key: "funding_type", label: "نوع التمويل" }
        ],

        /* 🏫 مدرسة */
        school: [
            { key: "school_name", label: "اسم المدرسة" },
            { key: "level", label: "المرحلة" },
            { key: "director", label: "المدير" },
            { key: "students_count", label: "عدد الطلاب" },
            { key: "school_type", label: "نوع المدرسة" }
        ],

        /* 🎓 جامعة */
        university: [
            { key: "university_name", label: "اسم الجامعة" },
            { key: "faculty", label: "الكلية" },
            { key: "department", label: "القسم" },
            { key: "students_count", label: "عدد الطلاب" },
            { key: "university_type", label: "نوع الجامعة" }
        ],

        /* 🛠 مزود خدمة */
        service: [
            { key: "service_type", label: "نوع الخدمة" },
            { key: "provider_name", label: "اسم المزود" },
            { key: "experience_years", label: "سنوات الخبرة" },
            { key: "service_area", label: "نطاق الخدمة" }
        ],

        /* 📦 جملة */
        wholesale: [
            { key: "goods_type", label: "نوع البضاعة" },
            { key: "shop_name", label: "اسم المتجر" },
            { key: "min_order", label: "الحد الأدنى للطلب" },
            { key: "discount_terms", label: "شروط الخصم" }
        ],

        /* 🛍 تجزئة */
        retail: [
            { key: "activity", label: "نوع النشاط" },
            { key: "shop_name", label: "اسم المتجر" },
            { key: "avg_purchase", label: "متوسط المشتريات" }
        ],

        /* 🤝 شريك */
        partner: [
            { key: "share_percent", label: "نسبة الشراكة" },
            { key: "partnership_type", label: "نوع الشراكة" },
            { key: "start_date", label: "تاريخ بدء الشراكة" }
        ],

        /* 📌 وكيل */
        agent: [
            { key: "agency_area", label: "منطقة الوكالة" },
            { key: "agency_type", label: "نوع الوكالة" },
            { key: "duration", label: "مدة الوكالة" }
        ],

        /* 🚗 مندوب */
        representative: [
            { key: "region", label: "المنطقة" },
            { key: "car_number", label: "رقم السيارة" },
            { key: "clients_count", label: "عدد العملاء" }
        ],

        /* 🧱 مهندس */
        engineer: [
            { key: "specialty", label: "الاختصاص" },
            { key: "syndicate_number", label: "رقم النقابة" },
            { key: "experience_years", label: "سنوات الخبرة" },
            { key: "workplace", label: "جهة العمل" }
        ],

        /* ⚖ محامي */
        lawyer: [
            { key: "syndicate_number", label: "رقم النقابة" },
            { key: "office_name", label: "اسم المكتب" },
            { key: "case_types", label: "نوع القضايا" },
            { key: "experience_years", label: "سنوات الخبرة" }
        ]
    },

    getFieldsForType(type) {
        return this.types[type] || [];
    }
};