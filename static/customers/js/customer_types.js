/* ============================================================
   UIE CUSTOMER TYPES — CALM PRO FINAL VERSION
   - متوافق 100% مع UIE Types + Filters + Listing + View Modal
   - ألوان موحدة
   - ترتيب مضبوط
   - وصف + كلمات مفتاحية
============================================================ */

const CustomerTypes = {

    /* ------------------------------------------------------------
       PERSONAL SECTOR — القطاع الفردي / المهني
    ------------------------------------------------------------ */
    individual: {
        label: "فرد",
        short: "فرد",
        group: "personal",
        icon: "👤",
        color: "#4A90E2",
        badgeColor: "#4A90E2",
        description: "عميل فردي بدون صفة مهنية",
        keywords: ["فرد", "شخص", "عميل"],
        order: 1
    },

    engineer: {
        label: "مهندس",
        short: "مهندس",
        group: "personal",
        icon: "🧱",
        color: "#3B7DD8",
        badgeColor: "#3B7DD8",
        description: "مهندس مسجل بنقابة المهندسين",
        keywords: ["مهندس", "هندسة", "نقابة"],
        order: 2
    },

    lawyer: {
        label: "محامي",
        short: "محامي",
        group: "personal",
        icon: "⚖️",
        color: "#3B7DD8",
        badgeColor: "#3B7DD8",
        description: "محامي مسجل بنقابة المحامين",
        keywords: ["محامي", "قانون", "نقابة"],
        order: 3
    },

    representative: {
        label: "مندوب",
        short: "مندوب",
        group: "personal",
        icon: "🚗",
        color: "#4A90E2",
        badgeColor: "#4A90E2",
        description: "مندوب مبيعات أو خدمات",
        keywords: ["مندوب", "مبيعات", "توصيل"],
        order: 4
    },

    agent: {
        label: "وكيل",
        short: "وكيل",
        group: "personal",
        icon: "📌",
        color: "#4A90E2",
        badgeColor: "#4A90E2",
        description: "وكيل معتمد لجهة أو شركة",
        keywords: ["وكيل", "تفويض", "اعتماد"],
        order: 5
    },

    partner: {
        label: "شريك",
        short: "شريك",
        group: "personal",
        icon: "🤝",
        color: "#4A90E2",
        badgeColor: "#4A90E2",
        description: "شريك تجاري أو إداري",
        keywords: ["شريك", "تجارة", "إدارة"],
        order: 6
    },

    /* ------------------------------------------------------------
       MEDICAL SECTOR — القطاع الطبي
    ------------------------------------------------------------ */
    doctor: {
        label: "طبيب",
        short: "طبيب",
        group: "medical",
        icon: "🩺",
        color: "#27AE60",
        badgeColor: "#27AE60",
        description: "طبيب مختص أو عام",
        keywords: ["طبيب", "عيادة", "طب"],
        order: 1
    },

    patient: {
        label: "مريض",
        short: "مريض",
        group: "medical",
        icon: "🧑‍⚕️",
        color: "#2ECC71",
        badgeColor: "#2ECC71",
        description: "مريض يتلقى خدمات طبية",
        keywords: ["مريض", "طب", "علاج"],
        order: 2
    },

    pharmacy: {
        label: "صيدلية",
        short: "صيدلية",
        group: "medical",
        icon: "💊",
        color: "#27AE60",
        badgeColor: "#27AE60",
        description: "صيدلية خاصة أو عامة",
        keywords: ["صيدلية", "دواء", "علاج"],
        order: 3
    },

    lab: {
        label: "مختبر",
        short: "مختبر",
        group: "medical",
        icon: "🔬",
        color: "#27AE60",
        badgeColor: "#27AE60",
        description: "مختبر تحاليل طبية",
        keywords: ["مختبر", "تحاليل", "طب"],
        order: 4
    },

    hospital: {
        label: "مستشفى",
        short: "مستشفى",
        group: "medical",
        icon: "🏥",
        color: "#27AE60",
        badgeColor: "#27AE60",
        description: "مستشفى حكومي أو خاص",
        keywords: ["مستشفى", "طب", "علاج"],
        order: 5
    },

    /* ------------------------------------------------------------
       BUSINESS SECTOR — القطاع التجاري
    ------------------------------------------------------------ */
    company: {
        label: "شركة",
        short: "شركة",
        group: "business",
        icon: "🏢",
        color: "#F39C12",
        badgeColor: "#F39C12",
        description: "شركة تجارية أو خدمية",
        keywords: ["شركة", "تجارة", "عمل"],
        order: 1
    },

    trader: {
        label: "تاجر",
        short: "تاجر",
        group: "business",
        icon: "🛒",
        color: "#F1C40F",
        badgeColor: "#F1C40F",
        description: "تاجر تجزئة أو جملة",
        keywords: ["تاجر", "بيع", "شراء"],
        order: 2
    },

    supplier: {
        label: "مورد",
        short: "مورد",
        group: "business",
        icon: "🚚",
        color: "#F39C12",
        badgeColor: "#F39C12",
        description: "مورد بضائع أو خدمات",
        keywords: ["مورد", "توريد", "بضائع"],
        order: 3
    },

    wholesale: {
        label: "زبون جملة",
        short: "جملة",
        group: "business",
        icon: "📦",
        color: "#F39C12",
        badgeColor: "#F39C12",
        description: "زبون يشتري بكميات كبيرة",
        keywords: ["جملة", "كميات", "تجارة"],
        order: 4
    },

    retail: {
        label: "زبون تجزئة",
        short: "تجزئة",
        group: "business",
        icon: "🛍️",
        color: "#F1C40F",
        badgeColor: "#F1C40F",
        description: "زبون يشتري بكميات صغيرة",
        keywords: ["تجزئة", "شراء", "بيع"],
        order: 5
    },

    service: {
        label: "مزود خدمة",
        short: "خدمة",
        group: "business",
        icon: "🛠️",
        color: "#F39C12",
        badgeColor: "#F39C12",
        description: "مزود خدمات مهنية أو تقنية",
        keywords: ["خدمة", "تقنية", "مهنية"],
        order: 6
    },

    /* ------------------------------------------------------------
       EDUCATION SECTOR — القطاع التعليمي
    ------------------------------------------------------------ */
    school: {
        label: "مدرسة",
        short: "مدرسة",
        group: "education",
        icon: "🏫",
        color: "#9B59B6",
        badgeColor: "#9B59B6",
        description: "مدرسة حكومية أو خاصة",
        keywords: ["مدرسة", "تعليم", "طلاب"],
        order: 1
    },

    university: {
        label: "جامعة",
        short: "جامعة",
        group: "education",
        icon: "🎓",
        color: "#8E44AD",
        badgeColor: "#8E44AD",
        description: "جامعة حكومية أو خاصة",
        keywords: ["جامعة", "تعليم", "طلاب"],
        order: 2
    },

    /* ------------------------------------------------------------
       INSTITUTION SECTOR — القطاع المؤسسي
    ------------------------------------------------------------ */
    organization: {
        label: "منظمة",
        short: "منظمة",
        group: "institution",
        icon: "🏛️",
        color: "#34495E",
        badgeColor: "#34495E",
        description: "منظمة محلية أو دولية",
        keywords: ["منظمة", "مؤسسة", "جمعية"],
        order: 1
    }
};

/* 🔥 ربط الكائن مع window لاستخدامه في كل مكان */
window.CustomerTypes = CustomerTypes;