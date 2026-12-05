// rbac.js — Role-Based Access Control (RBAC) Matrix for Little Princesses ERP

export const ROLES = {
  ADMIN: 'admin',
  ACCOUNTANT: 'accountant',
  WORKSHOP_MANAGER: 'workshop_manager',
  DATA_ENTRY: 'data_entry',
  SALES_REP: 'sales_rep',
  TAILOR: 'tailor',
};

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
