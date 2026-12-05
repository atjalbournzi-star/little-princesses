// rbac.js  Role-Based Access Control (RBAC) Matrix & SSOT Role Catalog for Little Princesses ERP

import contracts from '@contracts/erp_contracts.json';

export const ROLES = Object.freeze({ ...contracts.roles });

export const ROLE_CATALOG = Object.freeze([
  {
    value: ROLES.ADMIN,
    label: 'المدير العام (وصول كامل) 🛡️',
    shortLabel: 'المدير العام',
    desc: 'صلاحيات كاملة وغير مقيدة على كامل مفاصل النظام',
    badge: 'bg-[#FCE8F2] text-[#B0005A] border-[#F2A4CB]',
    compactBadge: '🛡️ تنفيذي',
  },
  {
    value: ROLES.ACCOUNTANT,
    label: 'المحاسب المالي (المالية، القيود، والتقارير) 💼',
    shortLabel: 'المحاسب المالي',
    desc: 'القيود، السندات، شجرة الحسابات، والتقارير المالية',
    badge: 'bg-[#E2F5F7] text-[#007F8C] border-[#C5ECF0]',
    compactBadge: '💼 محاسب',
  },
  {
    value: ROLES.DATA_ENTRY,
    label: 'مسؤولة المعرض والمبيعات (الطلبات والعملاء) 🛍️',
    shortLabel: 'مسؤولة المعرض والمبيعات',
    desc: 'إدارة الطلبات، نقاط البيع، العملاء، ومتابعة العربون',
    badge: 'bg-[#FFF1DC] text-[#F28A00] border-[#FFE4B9]',
    compactBadge: 'مدخل',
  },
  {
    value: ROLES.WORKSHOP_MANAGER,
    label: 'مدير الورشة والمعمل (الإنتاج والتفصيل) 🧵',
    shortLabel: 'مدير الورشة والمعمل',
    desc: 'أوامر التشغيل، مراحل التفصيل، المخزون، والخياطين',
    badge: 'bg-[#F2E7F3] text-[#8F2A87] border-[#E5CEE7]',
    compactBadge: '⚙️ تشغيل',
  },
]);

export const ORDER_CREATOR_ROLES = Object.freeze([
  ROLES.ADMIN,
  ROLES.DATA_ENTRY,
  ROLES.SALES_REP,
  'cashier',
]);

export const MODULE_PERMISSIONS = {
  dashboard: [ROLES.ADMIN, ROLES.ACCOUNTANT, ROLES.WORKSHOP_MANAGER, ROLES.DATA_ENTRY, ROLES.SALES_REP],
  customers: [ROLES.ADMIN, ROLES.DATA_ENTRY, ROLES.SALES_REP],
  orders: [ROLES.ADMIN, ROLES.DATA_ENTRY, ROLES.SALES_REP],
  products: [ROLES.ADMIN, ROLES.WORKSHOP_MANAGER],
  factory: [ROLES.ADMIN, ROLES.WORKSHOP_MANAGER],
  measurement: [ROLES.ADMIN, ROLES.WORKSHOP_MANAGER, ROLES.DATA_ENTRY, ROLES.SALES_REP, ROLES.ACCOUNTANT],
  inventory: [ROLES.ADMIN, ROLES.WORKSHOP_MANAGER],
  purchases: [ROLES.ADMIN, ROLES.ACCOUNTANT],
  accounts: [ROLES.ADMIN, ROLES.ACCOUNTANT],
  vouchers: [ROLES.ADMIN, ROLES.ACCOUNTANT],
  expenses: [ROLES.ADMIN, ROLES.ACCOUNTANT],
  journal: [ROLES.ADMIN, ROLES.ACCOUNTANT],
  fixed_assets: [ROLES.ADMIN, ROLES.ACCOUNTANT],
  treasury_ops: [ROLES.ADMIN, ROLES.ACCOUNTANT],
  reports: [ROLES.ADMIN, ROLES.ACCOUNTANT],
  marketing: [ROLES.ADMIN, ROLES.DATA_ENTRY, ROLES.SALES_REP],
  hr: [ROLES.ADMIN],
  feedback: [ROLES.ADMIN, ROLES.WORKSHOP_MANAGER],
  settings: [ROLES.ADMIN, ROLES.ACCOUNTANT],
};

export function normalizeRole(role) {
  return String(role || ROLES.ADMIN).trim().toLowerCase() || ROLES.ADMIN;
}

export function getRoleBadgeColor(role) {
  const found = ROLE_CATALOG.find((r) => r.value === role);
  return found ? found.badge : 'bg-[#FFF1DC] text-[#F28A00] border-[#FFE4B9]';
}

export function getRoleShortBadge(role) {
  const found = ROLE_CATALOG.find((r) => r.value === role);
  return found ? found.compactBadge : 'مدخل';
}

export function resolveRoleFlags(rawRole) {
  const r = String(rawRole || ROLES.ADMIN).toLowerCase();
  const isAdmin = r.includes(ROLES.ADMIN) || r.includes('مدير عام') || r === 'owner';
  const isWorkshopMgr = isAdmin || r.includes('workshop') || r.includes('ورشة') || r.includes('مشغل');
  const isAccountant = isAdmin || r.includes(ROLES.ACCOUNTANT) || r.includes('محاسب');
  const isDataEntry = isAdmin || r.includes(ROLES.DATA_ENTRY) || r.includes('إدخال') || r.includes('مبيعات');
  return { isAdmin, isWorkshopMgr, isAccountant, isDataEntry };
}

export function canAccessTab(user, tabId) {
  const role = normalizeRole(user?.role);
  if (role === ROLES.ADMIN) return true;
  if (Array.isArray(user?.permissions) && user.permissions.includes(tabId)) return true;
  const allowed = MODULE_PERMISSIONS[tabId];
  return Array.isArray(allowed) ? allowed.includes(role) : false;
}

export function getAllowedTabs(user) {
  return Object.keys(MODULE_PERMISSIONS).filter((tabId) => canAccessTab(user, tabId));
}

export function canCreateCustomer(user) {
  if (!user || !user.role) return false;
  if (Array.isArray(user.permissions)) {
    return user.permissions.includes('customers:create');
  }
  return canAccessTab(user, 'customers');
}

export function canCreateOrder(user) {
  if (!user || !user.role) return false;
  if (Array.isArray(user.permissions)) {
    return user.permissions.includes('orders:create');
  }
  return canAccessTab(user, 'orders');
}
