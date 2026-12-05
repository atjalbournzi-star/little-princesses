// navSections.js — Shared Sidebar Navigation Sections with RBAC Permissions

import { Icons } from '../components/Icons.jsx';
import { canAccessTab } from './rbac.js';

export const NAV_SECTIONS = [
  {
    title: 'المبيعات والعملاء',
    items: [
      { id: 'dashboard', label: 'لوحة التحكم والعمليات', icon: Icons.Dashboard },
      { id: 'customers', label: 'العملاء وإدارة العلاقات (CRM)', icon: Icons.Users },
      { id: 'orders', label: 'أوامر المبيعات ونقاط البيع (POS)', icon: Icons.ShoppingBag },
    ],
  },
  {
    title: 'التصنيع والمخزون',
    items: [
      { id: 'products', label: 'المنتجات ومواصفات التشغيل', icon: Icons.Calculator },
      { id: 'factory', label: 'خطوط التصنيع والتشغيل', icon: Icons.Factory },
      { id: 'measurement', label: 'استوديو المقاسات (A4)', icon: Icons.Scissors },
      { id: 'inventory', label: 'المخزون وسلاسل الإمداد', icon: Icons.Scissors },
      { id: 'purchases', label: 'المشتريات وإدارة الموردين', icon: Icons.Purchases },
    ],
  },
  {
    title: 'المالية والمحاسبة',
    items: [
      { id: 'accounts', label: 'شجرة الحسابات والدليل المالي', icon: Icons.Accounts },
      { id: 'vouchers', label: 'السندات والمعاملات المالية', icon: Icons.Vouchers },
      { id: 'expenses', label: 'المصروفات التشغيلية', icon: Icons.Expenses },
      { id: 'fixed_assets', label: 'الأصول الثابتة والإهلاك', icon: Icons.Accounts },
      { id: 'treasury_ops', label: 'الشيكات والتسوية البنكية', icon: Icons.Vouchers },
      { id: 'reports', label: 'التقارير المالية والتشغيلية', icon: Icons.Reports },
    ],
  },
  {
    title: 'النمو والإدارة',
    items: [
      { id: 'marketing', label: 'التسويق ونمو الأعمال', icon: Icons.Marketing },
      { id: 'hr', label: 'الموارد البشرية والرواتب', icon: Icons.HR },
      { id: 'feedback', label: 'إدارة الجودة الشاملة (QA)', icon: Icons.Star },
      { id: 'settings', label: 'إعدادات النظام والحوكمة', icon: Icons.Settings },
    ],
  },
];

export function filterNavSectionsForUser(user) {
  return NAV_SECTIONS.map((section) => ({
    ...section,
    items: section.items.filter((item) => canAccessTab(user, item.id)),
  })).filter((section) => section.items.length > 0);
}
