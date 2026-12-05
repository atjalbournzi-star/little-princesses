// navigationTabs.js — Navigation Tabs Definition & RBAC-Driven Filtering

import { Icons } from '../components/Icons.jsx';
import { canAccessTab } from './rbac.js';

export const ALL_TABS = [
  { id: 'dashboard', label: 'لوحة التحكم والعمليات', icon: Icons.Dashboard },
  { id: 'customers', label: 'العملاء وإدارة العلاقات (CRM)', icon: Icons.Users },
  { id: 'orders', label: 'أوامر المبيعات ونقاط البيع (POS)', icon: Icons.ShoppingBag },
  { id: 'products', label: 'المنتجات ومواصفات التشغيل', icon: Icons.Calculator },
  { id: 'factory', label: 'خطوط التصنيع والتشغيل', icon: Icons.Factory },
  { id: 'measurement', label: 'استوديو المقاسات (A4)', icon: Icons.Scissors, lazy: true },
  { id: 'inventory', label: 'المخزون وسلاسل الإمداد', icon: Icons.Scissors },
  { id: 'purchases', label: 'المشتريات وإدارة الموردين', icon: Icons.Purchases },
  { id: 'accounts', label: 'شجرة الحسابات والدليل المالي', icon: Icons.Accounts },
  { id: 'vouchers', label: 'السندات والمعاملات المالية', icon: Icons.Vouchers },
  { id: 'expenses', label: 'المصروفات التشغيلية', icon: Icons.Expenses },
  { id: 'fixed_assets', label: 'الأصول الثابتة والإهلاك', icon: Icons.Accounts, lazy: true },
  { id: 'treasury_ops', label: 'الشيكات والتسوية البنكية', icon: Icons.Vouchers, lazy: true },
  { id: 'reports', label: 'التقارير المالية والتشغيلية', icon: Icons.Reports },
  { id: 'marketing', label: 'التسويق ونمو الأعمال', icon: Icons.Marketing, lazy: true },
  { id: 'hr', label: 'الموارد البشرية والرواتب', icon: Icons.HR },
  { id: 'feedback', label: 'إدارة الجودة الشاملة (QA)', icon: Icons.Star },
  { id: 'settings', label: 'إعدادات النظام والحوكمة', icon: Icons.Settings },
];

export function getVisibleTabsForUser(user) {
  return ALL_TABS.filter((tab) => canAccessTab(user, tab.id));
}

export default ALL_TABS;
