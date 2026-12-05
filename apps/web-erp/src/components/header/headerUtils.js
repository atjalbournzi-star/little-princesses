import { getRoleBadgeColor } from '../../config/rbac.js';

/**
- ============================================================================
- headerUtils.js  Header Metadata, Role Badges & Formatter Helpers
- Architecture: Modular Header Component | Little Princesses ERP
- ============================================================================
 */

var TAB_METADATA_MAP = {
  dashboard: { title: "لوحة التحكم والعمليات التنفيذية", category: "الرئيسية" },
  customers: { title: "إدارة علاقات العملاء (CRM)", category: "العملاء و CRM" },
  products: { title: "المنتجات ومواصفات التشغيل (BOM)", category: "العمليات والمنتجات" },
  orders: { title: "أوامر المبيعات ونقاط البيع (POS)", category: "المبيعات" },
  factory: { title: "خطوط التصنيع والتشغيل (Shop Floor)", category: "الإنتاج والعمليات" },
  inventory: { title: "إدارة المخزون وسلاسل الإمداد", category: "المستودعات والمواد" },
  purchases: { title: "المشتريات وإدارة الموردين", category: "المشتريات" },
  accounts: { title: "شجرة الحسابات والدليل المالي", category: "المحاسبة والمالية" },
  vouchers: { title: "السندات والمعاملات المالية", category: "المحاسبة والمالية" },
  expenses: { title: "المصروفات التشغيلية والإدارية", category: "المحاسبة والمالية" },
  journal: { title: "دفتر القيود اليومية والأستاذ", category: "المحاسبة والمالية" },
  reports: { title: "القوائم والتقارير المالية والختامية", category: "التقارير" },
  marketing: { title: "محرك التسويق ونمو الأعمال", category: "النمو والتسويق" },
  hr: { title: "إدارة الموارد البشرية والرواتب", category: "الموارد البشرية" },
  feedback: { title: "إدارة الجودة الشاملة وتقييم الأداء", category: "ضمان الجودة" },
  settings: { title: "إعدادات النظام والحوكمة السحابية", category: "الإدارة والنظام" }
};

function getTabMetadata(activeTab) {
  return TAB_METADATA_MAP[activeTab] || { title: "لوحة التحكم", category: "ERP Master" };
}

function sanitizeDisplayName(name) {
  if (!name) return 'المدير التنفيذي';
  return String(name).replace(/👑|الأميرات|Little Princesses/g, '').trim() || 'المدير التنفيذي';
}

export const HeaderUtils = {
  getTabMetadata: getTabMetadata,
  getRoleBadgeColor: getRoleBadgeColor,
  sanitizeDisplayName: sanitizeDisplayName
};

export default HeaderUtils;
