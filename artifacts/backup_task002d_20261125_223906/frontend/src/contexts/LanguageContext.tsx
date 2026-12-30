import { createContext, useContext, useState, useEffect, useCallback } from 'react';
import type { ReactNode } from 'react';

type Locale = 'ar' | 'en';

interface Translations {
  [key: string]: string;
}

interface I18nConfig {
  locale: Locale;
  dir: 'rtl' | 'ltr';
  translations: Translations;
}

const translations: Record<Locale, Translations> = {
  ar: {
    // General
    appName: 'ميزانيفاي',
    welcome: 'مرحباً',
    login: 'تسجيل الدخول',
    logout: 'تسجيل الخروج',
    email: 'البريد الإلكتروني',
    password: 'كلمة المرور',
    submit: 'إرسال',
    cancel: 'إلغاء',
    save: 'حفظ',
    edit: 'تعديل',
    delete: 'حذف',
    create: 'إنشاء',
    search: 'بحث',
    filter: 'تصفية',
    loading: 'جاري التحميل...',
    error: 'حدث خطأ',
    success: 'تم بنجاح',
    confirm: 'تأكيد',
    back: 'رجوع',
    next: 'التالي',
    previous: 'السابق',
    close: 'إغلاق',
    yes: 'نعم',
    no: 'لا',
    or: 'أو',
    and: 'و',
    of: 'من',
    to: 'إلى',
    from: 'من',
    date: 'التاريخ',
    time: 'الوقت',
    status: 'الحالة',
    actions: 'الإجراءات',
    details: 'التفاصيل',
    overview: 'نظرة عامة',
    settings: 'الإعدادات',
    profile: 'الملف الشخصي',
    dashboard: 'لوحة التحكم',
    notifications: 'الإشعارات',
    language: 'اللغة',
    arabic: 'العربية',
    english: 'الإنجليزية',
    rtl: 'من اليمين لليسار',
    ltr: 'من اليسار لليمين',
    
    // Auth
    loginTitle: 'تسجيل الدخول إلى ميزانيفاي',
    loginSubtitle: 'أدخل بياناتك للوصول إلى حسابك',
    forgotPassword: 'نسيت كلمة المرور؟',
    rememberMe: 'تذكرني',
    loginButton: 'دخول',
    invalidCredentials: 'بيانات الدخول غير صحيحة',
    
    // Navigation
    home: 'الرئيسية',
    myRequests: 'طلباتي',
    newRequest: 'طلب جديد',
    services: 'الخدمات',
    family: 'العائلة',
    cases: 'الحالات',
    users: 'المستخدمون',
    reports: 'التقارير',
    audit: 'سجل التدقيق',
    
    // Requests
    requestNumber: 'رقم الطلب',
    requestStatus: 'حالة الطلب',
    requestDate: 'تاريخ الطلب',
    serviceType: 'نوع الخدمة',
    needDescription: 'وصف الحاجة',
    additionalInfo: 'معلومات إضافية',
    priority: 'الأولوية',
    draft: 'مسودة',
    submitted: 'مُرسل',
    underVerification: 'قيد التحقق',
    additionalInfoRequired: 'معلومات إضافية مطلوبة',
    underHumanReview: 'قيد المراجعة البشرية',
    inFollowUp: 'قيد المتابعة',
    closed: 'مغلق',
    cancelled: 'ملغي',
    submitRequest: 'إرسال الطلب',
    saveDraft: 'حفظ كمسودة',
    viewDetails: 'عرض التفاصيل',
    noRequests: 'لا توجد طلبات',
    createFirstRequest: 'إنشاء أول طلب',
    
    // Profile
    personalInfo: 'معلومات شخصية',
    fullName: 'الاسم الكامل',
    phone: 'رقم الهاتف',
    nationalId: 'الرقم الوطني',
    dateOfBirth: 'تاريخ الميلاد',
    gender: 'النوع',
    address: 'العنوان',
    city: 'المدينة',
    district: 'الحي',
    postalCode: 'الرمز البريدي',
    householdSize: 'حجم الأسرة',
    monthlyIncome: 'الدخل الشهري',
    incomeSource: 'مصدر الدخل',
    housingType: 'نوع السكن',
    hasDisability: 'إعاقة',
    disabilityDetails: 'تفاصيل الإعاقة',
    medicalConditions: 'الحالات الطبية',
    specialCircumstances: 'ظروف خاصة',
    consent: 'الموافقة',
    consentGiven: 'تمت الموافقة',
    consentRequired: 'الموافقة مطلوبة',
    
    // Family
    familyMembers: 'أفراد العائلة',
    addMember: 'إضافة فرد',
    memberName: 'اسم الفرد',
    relationship: 'العلاقة',
    dependent: 'معال',

    // Household
    household: 'الأسرة',
    householdProfile: 'ملف الأسرة',
    householdOverview: 'نظرة عامة على الأسرة',
    householdReference: 'رقم الأسرة',
    primaryContact: 'المستفيد الرئيسي',
    contactInformation: 'معلومات الاتصال',
    contactPhone: 'هاتف التواصل',
    contactEmail: 'بريد التواصل',
    location: 'الموقع',
    area: 'المنطقة',
    householdComposition: 'تكوين الأسرة',
    housingSituation: 'الوضع السكني',
    housingStatus: 'حالة السكن',
    livingConditions: 'ظروف المعيشة',
    informationStatus: 'حالة المعلومات',
    recordStatus: 'حالة السجل',
    unknown: 'غير معروف',
    notProvided: 'غير مقدم',
    notApplicable: 'غير منطبق',
    confirmed: 'مؤكد',
    supportNeeds: 'الاحتياجات',
    notes: 'ملاحظات',
    memberStatus: 'حالة الفرد',
    deactivate: 'إلغاء التفعيل',
    deactivateMember: 'إلغاء تفعيل الفرد',
    confirmDeactivate: 'تأكيد إلغاء التفعيل',
    confirmDeactivateMember: 'هل تريد إلغاء تفعيل {name}؟',
    householdDescription: 'بيانات الأسرة والظروف المعيشية',
    editHousehold: 'تعديل بيانات الأسرة',
    noHousehold: 'لا يوجد ملف أسرة',
    householdLoadError: 'تعذر تحميل بيانات الأسرة',
    stable: 'مستقر',
    atRisk: 'معرّض للخطر',
    homeless: 'بلا مأوى',
    members: 'الأفراد',
    viewFamily: 'عرض العائلة',
    showInactive: 'إظهار غير النشطين',

    // Services catalogue
    serviceDirectory: 'دليل الخدمات',
    searchServices: 'بحث عن خدمة',
    allCategories: 'جميع الفئات',
    availability: 'التوفر',
    available: 'متاح',
    limitedAvailability: 'توفر محدود',
    temporarilyUnavailable: 'غير متاح مؤقتاً',
    unknownAvailability: 'غير معروف',
    viewService: 'عرض الخدمة',
    serviceDetails: 'تفاصيل الخدمة',
    requirements: 'المتطلبات',
    requirement: 'متطلب',
    requirementType: 'نوع المتطلب',
    required: 'مطلوب',
    optional: 'اختياري',
    published: 'منشور',
    suspended: 'موقوف',
    archived: 'مؤرشف',
    publish: 'نشر',
    suspend: 'إيقاف',
    archive: 'أرشفة',
    serviceStatus: 'حالة الخدمة',
    serviceCode: 'رمز الخدمة',
    department: 'الإدارة المسؤولة',
    coverageArea: 'نطاق التغطية',
    publishedConditions: 'الشروط المنشورة',
    addRequirement: 'إضافة متطلب',
    editRequirement: 'تعديل المتطلب',
    requirementTitle: 'عنوان المتطلب',
    requirementInstructions: 'تعليمات المتطلب',
    manageCategories: 'إدارة الفئات',
    addCategory: 'إضافة فئة',
    categoryName: 'اسم الفئة',
    noRequirements: 'لا توجد متطلبات',
    noServicesFound: 'لا توجد خدمات مطابقة',
    servicePublished: 'تم نشر الخدمة',
    serviceSuspended: 'تم إيقاف الخدمة',
    serviceArchived: 'تمت أرشفة الخدمة',
    confirmSuspend: 'تأكيد الإيقاف',
    confirmArchive: 'تأكيد الأرشفة',
    confirmSuspendText: 'هل تريد إيقاف هذه الخدمة؟',
    confirmArchiveText: 'هل تريد أرشفة هذه الخدمة؟',
    selectAvailability: 'اختر التوفر',
    selectStatus: 'اختر الحالة',
    availabilityUpdated: 'تم تحديث التوفر',
    serviceUpdated: 'تم تحديث الخدمة',
    serviceCreated: 'تم إنشاء الخدمة',
    requirementSaved: 'تم حفظ المتطلب',
    categoryAdded: 'تمت إضافة الفئة',
    
    // Services
    availableServices: 'الخدمات المتاحة',
    serviceDescription: 'وصف الخدمة',
    eligibility: 'شروط الأهلية',
    requiredDocuments: 'المستندات المطلوبة',
    maxAmount: 'الحد الأقصى للمبلغ',
    duration: 'المدة',
    
    // Case Worker
    incomingCases: 'الحالات الواردة',
    assignedCases: 'الحالات المسندة',
    caseDetails: 'تفاصيل الحالة',
    internalNotes: 'ملاحظات داخلية',
    addNote: 'إضافة ملاحظة',
    editNote: 'تعديل الملاحظة',
    requestInfo: 'طلب معلومات',
    updateStatus: 'تحديث الحالة',
    assignWorker: 'إسناد موظف',
    caseHistory: 'تاريخ الحالة',
    
    // Admin
    userManagement: 'إدارة المستخدمين',
    organizationSettings: 'إعدادات المؤسسة',
    rolesOverview: 'نظرة عامة على الأدوار',
    addUser: 'إضافة مستخدم',
    editUser: 'تعديل مستخدم',
    deactivateUser: 'إلغاء تفعيل المستخدم',
    role: 'الدور',
    beneficiary: 'مستفيد',
    caseWorker: 'موظف حالة',
    supervisor: 'مشرف',
    orgAdmin: 'مسؤول مؤسسة',
    platformAdmin: 'مسؤول المنصة',
    organization: 'المؤسسة',
    isActive: 'نشط',
    
    // Status
    active: 'نشط',
    inactive: 'غير نشط',
    pending: 'معلق',
    approved: 'مقبول',
    rejected: 'مرفوض',
    verified: 'مُحقق',
    
    // Errors
    accessDenied: 'الوصول مرفوض',
    insufficientPermissions: 'ليس لديك صلاحيات كافية للوصول إلى هذه الصفحة',
    notFound: 'غير موجود',
    serverError: 'خطأ في الخادم',
    networkError: 'خطأ في الشبكة',
    sessionExpired: 'انتهت الجلسة، يرجى تسجيل الدخول مرة أخرى',
    
    // AI
    aiAnalysis: 'التحليل الذكي',
    aiSummary: 'ملخص الحالة',
    aiNeeds: 'الاحتياجات المذكورة',
    aiConstraints: 'القيود والظروف',
    aiMissingInfo: 'المعلومات الناقصة',
    aiDiscrepancies: 'الاختلافات',
    aiPriority: 'الأولوية المقترحة',
    aiUncertainty: 'مستوى عدم اليقين',
    aiHumanReview: 'نقاط تحتاج مراجعة بشرية',
    aiUnavailable: 'خدمة التحليل الذكي غير متاحة',
    aiNotConfigured: 'مفتاح Gemini API غير مُكوّن',
  },
  en: {
    // General
    appName: 'MIZANIFY',
    welcome: 'Welcome',
    login: 'Login',
    logout: 'Logout',
    email: 'Email',
    password: 'Password',
    submit: 'Submit',
    cancel: 'Cancel',
    save: 'Save',
    edit: 'Edit',
    delete: 'Delete',
    create: 'Create',
    search: 'Search',
    filter: 'Filter',
    loading: 'Loading...',
    error: 'An error occurred',
    success: 'Success',
    confirm: 'Confirm',
    back: 'Back',
    next: 'Next',
    previous: 'Previous',
    close: 'Close',
    yes: 'Yes',
    no: 'No',
    or: 'Or',
    and: 'And',
    of: 'of',
    to: 'to',
    from: 'from',
    date: 'Date',
    time: 'Time',
    status: 'Status',
    actions: 'Actions',
    details: 'Details',
    overview: 'Overview',
    settings: 'Settings',
    profile: 'Profile',
    dashboard: 'Dashboard',
    notifications: 'Notifications',
    language: 'Language',
    arabic: 'Arabic',
    english: 'English',
    rtl: 'Right to Left',
    ltr: 'Left to Right',
    
    // Auth
    loginTitle: 'Login to MIZANIFY',
    loginSubtitle: 'Enter your credentials to access your account',
    forgotPassword: 'Forgot password?',
    rememberMe: 'Remember me',
    loginButton: 'Sign In',
    invalidCredentials: 'Invalid credentials',
    
    // Navigation
    home: 'Home',
    myRequests: 'My Requests',
    newRequest: 'New Request',
    services: 'Services',
    family: 'Family',
    cases: 'Cases',
    users: 'Users',
    reports: 'Reports',
    audit: 'Audit Log',
    
    // Requests
    requestNumber: 'Request Number',
    requestStatus: 'Request Status',
    requestDate: 'Request Date',
    serviceType: 'Service Type',
    needDescription: 'Need Description',
    additionalInfo: 'Additional Information',
    priority: 'Priority',
    draft: 'Draft',
    submitted: 'Submitted',
    underVerification: 'Under Verification',
    additionalInfoRequired: 'Additional Info Required',
    underHumanReview: 'Under Human Review',
    inFollowUp: 'In Follow-up',
    closed: 'Closed',
    cancelled: 'Cancelled',
    submitRequest: 'Submit Request',
    saveDraft: 'Save as Draft',
    viewDetails: 'View Details',
    noRequests: 'No requests found',
    createFirstRequest: 'Create your first request',
    
    // Profile
    personalInfo: 'Personal Information',
    fullName: 'Full Name',
    phone: 'Phone',
    nationalId: 'National ID',
    dateOfBirth: 'Date of Birth',
    gender: 'Gender',
    address: 'Address',
    city: 'City',
    district: 'District',
    postalCode: 'Postal Code',
    householdSize: 'Household Size',
    monthlyIncome: 'Monthly Income',
    incomeSource: 'Income Source',
    housingType: 'Housing Type',
    hasDisability: 'Disability',
    disabilityDetails: 'Disability Details',
    medicalConditions: 'Medical Conditions',
    specialCircumstances: 'Special Circumstances',
    consent: 'Consent',
    consentGiven: 'Consent Given',
    consentRequired: 'Consent Required',
    
    // Family
    familyMembers: 'Family Members',
    addMember: 'Add Member',
    memberName: 'Member Name',
    relationship: 'Relationship',
    dependent: 'Dependent',

    // Household
    household: 'Household',
    householdProfile: 'Household Profile',
    householdOverview: 'Household Overview',
    householdReference: 'Household Reference',
    primaryContact: 'Primary Contact',
    contactInformation: 'Contact Information',
    contactPhone: 'Contact Phone',
    contactEmail: 'Contact Email',
    location: 'Location',
    area: 'Area',
    householdComposition: 'Household Composition',
    housingSituation: 'Housing Situation',
    housingStatus: 'Housing Status',
    livingConditions: 'Living Conditions',
    informationStatus: 'Information Status',
    recordStatus: 'Record Status',
    unknown: 'Unknown',
    notProvided: 'Not Provided',
    notApplicable: 'Not Applicable',
    confirmed: 'Confirmed',
    supportNeeds: 'Support Needs',
    notes: 'Notes',
    memberStatus: 'Member Status',
    deactivate: 'Deactivate',
    deactivateMember: 'Deactivate Member',
    confirmDeactivate: 'Confirm Deactivation',
    confirmDeactivateMember: 'Deactivate {name}?',
    householdDescription: 'Household information and living conditions',
    editHousehold: 'Edit Household',
    noHousehold: 'No household profile',
    householdLoadError: 'Failed to load household data',
    stable: 'Stable',
    atRisk: 'At Risk',
    homeless: 'Homeless',
    members: 'Members',
    viewFamily: 'View Family',
    showInactive: 'Show inactive',

    // Services catalogue
    serviceDirectory: 'Service Directory',
    searchServices: 'Search services',
    allCategories: 'All Categories',
    availability: 'Availability',
    available: 'Available',
    limitedAvailability: 'Limited availability',
    temporarilyUnavailable: 'Temporarily unavailable',
    unknownAvailability: 'Unknown',
    viewService: 'View Service',
    serviceDetails: 'Service Details',
    requirements: 'Requirements',
    requirement: 'Requirement',
    requirementType: 'Requirement Type',
    required: 'Required',
    optional: 'Optional',
    published: 'Published',
    suspended: 'Suspended',
    archived: 'Archived',
    publish: 'Publish',
    suspend: 'Suspend',
    archive: 'Archive',
    serviceStatus: 'Service Status',
    serviceCode: 'Service Code',
    department: 'Responsible Department',
    coverageArea: 'Geographic Coverage',
    publishedConditions: 'Published Conditions',
    addRequirement: 'Add Requirement',
    editRequirement: 'Edit Requirement',
    requirementTitle: 'Requirement Title',
    requirementInstructions: 'Instructions',
    manageCategories: 'Manage Categories',
    addCategory: 'Add Category',
    categoryName: 'Category Name',
    noRequirements: 'No requirements',
    noServicesFound: 'No matching services',
    servicePublished: 'Service published',
    serviceSuspended: 'Service suspended',
    serviceArchived: 'Service archived',
    confirmSuspend: 'Confirm Suspension',
    confirmArchive: 'Confirm Archival',
    confirmSuspendText: 'Suspend this service?',
    confirmArchiveText: 'Archive this service?',
    selectAvailability: 'Select availability',
    selectStatus: 'Select status',
    availabilityUpdated: 'Availability updated',
    serviceUpdated: 'Service updated',
    serviceCreated: 'Service created',
    requirementSaved: 'Requirement saved',
    categoryAdded: 'Category added',
    
    // Services
    availableServices: 'Available Services',
    serviceDescription: 'Service Description',
    eligibility: 'Eligibility',
    requiredDocuments: 'Required Documents',
    maxAmount: 'Max Amount',
    duration: 'Duration',
    
    // Case Worker
    incomingCases: 'Incoming Cases',
    assignedCases: 'Assigned Cases',
    caseDetails: 'Case Details',
    internalNotes: 'Internal Notes',
    addNote: 'Add Note',
    editNote: 'Edit Note',
    requestInfo: 'Request Information',
    updateStatus: 'Update Status',
    assignWorker: 'Assign Worker',
    caseHistory: 'Case History',
    
    // Admin
    userManagement: 'User Management',
    organizationSettings: 'Organization Settings',
    rolesOverview: 'Roles Overview',
    addUser: 'Add User',
    editUser: 'Edit User',
    deactivateUser: 'Deactivate User',
    role: 'Role',
    beneficiary: 'Beneficiary',
    caseWorker: 'Case Worker',
    supervisor: 'Supervisor',
    orgAdmin: 'Org Admin',
    platformAdmin: 'Platform Admin',
    organization: 'Organization',
    isActive: 'Active',
    
    // Status
    active: 'Active',
    inactive: 'Inactive',
    pending: 'Pending',
    approved: 'Approved',
    rejected: 'Rejected',
    verified: 'Verified',
    
    // Errors
    accessDenied: 'Access Denied',
    insufficientPermissions: 'You do not have sufficient permissions to access this page',
    notFound: 'Not Found',
    serverError: 'Server Error',
    networkError: 'Network Error',
    sessionExpired: 'Session expired, please login again',
    
    // AI
    aiAnalysis: 'AI Analysis',
    aiSummary: 'Case Summary',
    aiNeeds: 'Needs Mentioned',
    aiConstraints: 'Constraints & Circumstances',
    aiMissingInfo: 'Missing Information',
    aiDiscrepancies: 'Discrepancies',
    aiPriority: 'Proposed Priority',
    aiUncertainty: 'Uncertainty Level',
    aiHumanReview: 'Needs Human Review',
    aiUnavailable: 'AI Analysis Service Unavailable',
    aiNotConfigured: 'Gemini API Key Not Configured',
  },
};

const i18nConfigs: Record<Locale, I18nConfig> = {
  ar: {
    locale: 'ar',
    dir: 'rtl',
    translations: translations.ar,
  },
  en: {
    locale: 'en',
    dir: 'ltr',
    translations: translations.en,
  },
};

interface LanguageContextType {
  i18n: I18nConfig;
  locale: Locale;
  setLanguage: (locale: Locale) => void;
  t: (key: string, params?: Record<string, string | number>) => string;
}

const LanguageContext = createContext<LanguageContextType | undefined>(undefined);

export function LanguageProvider({ children }: { children: ReactNode }) {
  const [locale, setLocale] = useState<Locale>(() => {
    const saved = localStorage.getItem('locale') as Locale;
    return saved || 'ar';
  });

  const i18n = i18nConfigs[locale];

  const setLanguage = useCallback((newLocale: Locale) => {
    setLocale(newLocale);
    localStorage.setItem('locale', newLocale);
  }, []);

  const t = useCallback((key: string, params?: Record<string, string | number>) => {
    let text = i18n.translations[key] || key;
    if (params) {
      for (const [k, v] of Object.entries(params)) {
        text = text.replace(new RegExp(`\\{${k}\\}`, 'g'), String(v));
      }
    }
    return text;
  }, [i18n]);

  useEffect(() => {
    document.documentElement.dir = i18n.dir;
    document.documentElement.lang = i18n.locale;
  }, [i18n]);

  return (
    <LanguageContext.Provider value={{ i18n, locale, setLanguage, t }}>
      {children}
    </LanguageContext.Provider>
  );
}

export function useLanguage() {
  const context = useContext(LanguageContext);
  if (!context) {
    throw new Error('useLanguage must be used within a LanguageProvider');
  }
  return context;
}