// suiteRegistry.js — Dynamic 6-Suite Mapping for the 17 Existing ERP Screens + RBAC Filtering

import { ALL_TABS } from './navigationTabs.js';
import { canAccessTab } from './rbac.js';

export const SUITE_DEFINITIONS = [
  {
    id: 'sales',
    title: 'المبيعات والعملاء',
    subtitle: 'إدارة العملاء، نقاط البيع، وكتالوج المنتجات',
    iconKey: 'sales',
    tabIds: ['customers', 'orders', 'products'],
  },
  {
    id: 'atelier',
    title: 'المعمل والجودة',
    subtitle: 'خطوط الإنتاج، استوديو المقاسات A4، وضبط الجودة',
    iconKey: 'atelier',
    tabIds: ['factory', 'measurement', 'feedback'],
  },
  {
    id: 'supply',
    title: 'المخزون والمشتريات',
    subtitle: 'إدارة المخزون، الأقمشة، وطلبات الموردين',
    iconKey: 'supply',
    tabIds: ['inventory', 'purchases'],
  },
  {
    id: 'finance',
    title: 'المحاسبة والمالية',
    subtitle: 'الدليل المحاسبي، السندات، القيود، والتقارير المالية',
    iconKey: 'finance',
    tabIds: ['accounts', 'vouchers', 'treasury_ops', 'expenses', 'fixed_assets', 'reports'],
  },
  {
    id: 'marketing',
    title: 'التسويق والنمو',
    subtitle: 'الحملات التسويقية وتحليلات النمو الذكية',
    iconKey: 'marketing',
    tabIds: ['marketing'],
  },
  {
    id: 'executive',
    title: 'الإدارة والقيادة',
    subtitle: 'لوحة العمليات، الموارد البشرية، وإعدادات الحوكمة',
    iconKey: 'executive',
    tabIds: ['dashboard', 'hr', 'settings'],
  },
];

const SCREEN_DESCRIPTIONS = {
  customers: 'سجلات العميلات والمقاسات والطلبات',
  orders: 'نقطة البيع الفورية والفواتير والعربون',
  products: 'كتالوج التصاميم والمواصفات والتكلفة',
  factory: 'متابعة القص والخياطة والتطريز',
  measurement: 'القياس الهندسي والطباعة بمقياس A4',
  inventory: 'الأقمشة والكماليات وحركات المستودع',
  purchases: 'فواتير الشراء والموردين واستلام المواد',
  accounts: 'الدليل المحاسبي والأرصدة ومراكز التكلفة',
  vouchers: 'سندات القبض والصرف وإقفال الصندوق',
  expenses: 'توثيق المصروفات التشغيلية والإدارية',
  journal: 'سجل القيود اليومية وميزان المراجعة',
  fixed_assets: 'سجل الأصول الثابتة، الإهلاك الشهري، والاستبعاد',
  treasury_ops: 'حافظة الشيكات (تحصيل/ارتداد) والتسوية البنكية والعمولات',
  reports: 'قائمة الدخل، المركز المالي، التدفقات النقدية، والقيود',
  marketing: 'إدارة الحملات التسويقية وتحليل النمو',
  dashboard: 'مؤشرات الأداء اللحظية والملخص التنفيذي',
  hr: 'ملفات الكادر والحضور ومسيرات الرواتب',
  feedback: 'مراجعة جودة التسليم وتقييمات العميلات',
  settings: 'الهوية التجارية والعملات وتفضيلات النظام',
};

function buildNavItemLookup(existingNavItems) {
  const source = Array.isArray(existingNavItems) && existingNavItems.length > 0
    ? existingNavItems
    : ALL_TABS;
  const map = new Map();

  source.forEach((entry) => {
    if (!entry) return;
    if (Array.isArray(entry.items)) {
      entry.items.forEach((child) => {
        if (child && child.id) map.set(child.id, child);
      });
    } else if (entry.id) {
      map.set(entry.id, entry);
    }
  });

  // Ensure lazy flags from ALL_TABS are preserved even if NAV_SECTIONS was passed
  ALL_TABS.forEach((baseTab) => {
    const existing = map.get(baseTab.id);
    if (!existing) {
      map.set(baseTab.id, baseTab);
    } else if (baseTab.lazy && !existing.lazy) {
      map.set(baseTab.id, { ...existing, lazy: true });
    }
  });

  return map;
}

export function getVisibleSuites(user, existingNavItems = ALL_TABS) {
  const lookup = buildNavItemLookup(existingNavItems);

  return SUITE_DEFINITIONS.map((suite) => {
    const screens = suite.tabIds
      .filter((tabId) => canAccessTab(user, tabId))
      .map((tabId) => {
        const navItem = lookup.get(tabId) || { id: tabId, label: tabId };
        return {
          id: navItem.id,
          label: navItem.label,
          description: navItem.description || SCREEN_DESCRIPTIONS[tabId] || '',
          path: navItem.path || `/${navItem.id}`,
          lazy: Boolean(navItem.lazy),
          icon: navItem.icon || null,
          suiteId: suite.id,
          suiteTitle: suite.title,
        };
      });

    return {
      id: suite.id,
      title: suite.title,
      subtitle: suite.subtitle,
      iconKey: suite.iconKey,
      screens,
    };
  }).filter((suite) => suite.screens.length > 0);
}

export function getSuiteById(user, suiteId, existingNavItems = ALL_TABS) {
  const normalized = String(suiteId || '').trim().toLowerCase();
  if (!normalized) return null;
  return getVisibleSuites(user, existingNavItems).find((s) => s.id === normalized) || null;
}

export function getVisibleScreensFlat(user, existingNavItems = ALL_TABS) {
  return getVisibleSuites(user, existingNavItems).flatMap((suite) => suite.screens);
}

export default SUITE_DEFINITIONS;
