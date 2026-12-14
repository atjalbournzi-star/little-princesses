// rbac.js - Role-Based Access Control (RBAC) Matrix & SSOT Role Catalog for Little Princesses ERP

import contracts from '@contracts/erp_contracts.json';

export const ROLES = Object.freeze({ ...contracts.roles });
export const MODULE_PERMISSIONS = Object.freeze({ ...(contracts.module_permissions || {}) });
export const ACTION_PERMISSIONS = Object.freeze({ ...(contracts.action_permissions || {}) });

const VALID_ROLES = new Set(Object.values(ROLES));
const ROLE_ALIASES = Object.freeze({ ...(contracts.role_aliases || {}) });

export const ROLE_CATALOG = Object.freeze([
  {
    value: ROLES.PLATFORM_SUPER_ADMIN,
    label: 'مدير المنصة السيادي (Platform Super Admin)',
    shortLabel: 'مدير المنصة',
    desc: 'إدارة وتأسيس المستأجرين على مستوى المنصة',
    badge: 'bg-[#1E1B4B] text-[#E0E7FF] border-[#4338CA]',
    compactBadge: 'منصة',
  },
  {
    value: ROLES.ADMIN,
    label: 'المدير العام (وصول كامل)',
    shortLabel: 'المدير العام',
    desc: 'صلاحيات كاملة وغير مقيدة على كامل مفاصل النظام',
    badge: 'bg-[#FCE8F2] text-[#B0005A] border-[#F2A4CB]',
    compactBadge: 'تنفيذي',
  },
  {
    value: ROLES.ACCOUNTANT,
    label: 'المحاسب المالي (المالية، الرواتب، والتقارير)',
    shortLabel: 'المحاسب المالي',
    desc: 'القيود، السندات، المشتريات، المخزون، الرواتب، الضريبة، والفترات',
    badge: 'bg-[#E2F5F7] text-[#007F8C] border-[#C5ECF0]',
    compactBadge: 'محاسب',
  },
  {
    value: ROLES.DATA_ENTRY,
    label: 'مسؤول المعرض والمبيعات (الطلبات والعملاء)',
    shortLabel: 'مسؤول المعرض والمبيعات',
    desc: 'إدارة الطلبات، نقاط البيع، العملاء، المقاسات الأولية، ومتابعة العربون',
    badge: 'bg-[#FFF1DC] text-[#F28A00] border-[#FFE4B9]',
    compactBadge: 'مدخل',
  },
  {
    value: ROLES.SALES_REP,
    label: 'مندوب المبيعات (العملاء والطلبات والتسويق)',
    shortLabel: 'مندوب مبيعات',
    desc: 'إدارة العملاء، إنشاء الطلبات، ومتابعة الحملات التسويقية',
    badge: 'bg-[#ECFDF5] text-[#047857] border-[#A7F3D0]',
    compactBadge: 'مبيعات',
  },
  {
    value: ROLES.WORKSHOP_MANAGER,
    label: 'مدير الورشة والمعمل (الإنتاج والتفصيل)',
    shortLabel: 'مدير الورشة والمعمل',
    desc: 'أوامر التشغيل، اعتماد المقاسات A4، صرف القماش، والجودة',
    badge: 'bg-[#F2E7F3] text-[#8F2A87] border-[#E5CEE7]',
    compactBadge: 'تشغيل',
  },
  {
    value: ROLES.TAILOR,
    label: 'خياط / فني تفصيل (أوامر التشغيل والمقاسات)',
    shortLabel: 'خياط / فني تفصيل',
    desc: 'متابعة قطع التشغيل المسندة وعرض المقاسات الفنية للطلبات',
    badge: 'bg-[#EEF2FF] text-[#4338CA] border-[#C7D2FE]',
    compactBadge: 'خياط',
  },
]);

export const ORDER_CREATOR_ROLES = Object.freeze([...(ACTION_PERMISSIONS['orders:create'] || [])]);

export function normalizeRole(role) {
  if (!role) return '';
  const raw = String(role).trim();
  if (!raw) return '';
  const lower = raw.toLowerCase();
  if (VALID_ROLES.has(lower)) return lower;
  return ROLE_ALIASES[raw] || ROLE_ALIASES[lower] || '';
}

export function getRoleBadgeColor(role) {
  const norm = normalizeRole(role);
  const found = ROLE_CATALOG.find((r) => r.value === norm);
  return found ? found.badge : 'bg-slate-100 text-slate-600 border-slate-200';
}

export function getRoleShortBadge(role) {
  const norm = normalizeRole(role);
  const found = ROLE_CATALOG.find((r) => r.value === norm);
  return found ? found.compactBadge : 'غير مصنف';
}

export function resolveRoleFlags(rawRole) {
  const r = normalizeRole(rawRole);
  const isPlatformSuperAdmin = r === ROLES.PLATFORM_SUPER_ADMIN;
  const isAdmin = isPlatformSuperAdmin || r === ROLES.ADMIN;
  const isWorkshopMgr = isAdmin || r === ROLES.WORKSHOP_MANAGER;
  const isAccountant = isAdmin || r === ROLES.ACCOUNTANT;
  const isDataEntry = isAdmin || r === ROLES.DATA_ENTRY || r === ROLES.SALES_REP;
  const isSalesRep = isAdmin || r === ROLES.SALES_REP;
  const isTailor = isAdmin || r === ROLES.TAILOR;
  return { isPlatformSuperAdmin, isAdmin, isWorkshopMgr, isAccountant, isDataEntry, isSalesRep, isTailor };
}

export function canAccessTab(user, tabId) {
  const role = normalizeRole(user?.role);
  if (!role) return false;
  if (role === ROLES.ADMIN || role === ROLES.PLATFORM_SUPER_ADMIN) return true;
  const allowed = MODULE_PERMISSIONS[tabId];
  return Array.isArray(allowed) ? allowed.includes(role) : false;
}

export function canPerformAction(user, actionId) {
  const role = normalizeRole(user?.role);
  if (!role) return false;
  if (role === ROLES.ADMIN || role === ROLES.PLATFORM_SUPER_ADMIN) return true;
  const allowed = ACTION_PERMISSIONS[actionId];
  return Array.isArray(allowed) ? allowed.includes(role) : false;
}

export function canAccessSettingsTab(user, tabId) {
  const norm = tabId === 'general' ? 'company' : String(tabId || '').trim();
  return canPerformAction(user, `settings:${norm}`);
}

export function getAllowedTabs(user) {
  return Object.keys(MODULE_PERMISSIONS).filter((tabId) => canAccessTab(user, tabId));
}

export function getDefaultTabForUser(user) {
  if (canAccessTab(user, 'dashboard')) return 'dashboard';
  const tabs = getAllowedTabs(user);
  return tabs[0] || 'dashboard';
}

export function canCreateCustomer(user) {
  return canPerformAction(user, 'customers:create');
}

export function canCreateOrder(user) {
  return canPerformAction(user, 'orders:create');
}
