// authApi.js — Authentication, Users RBAC, Multi-Tenancy & Audit Logs API (ES Module)

import { BrandService } from '../brandService.js';
import { getActiveTenantInfo, setActiveTenant } from './apiCore.js';

export const authAPI = {
  login: async (username, password) => {
    try {
      const res = await fetch('/api/auth/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username, password }),
      }).then((r) => r.json());
      if (res && res.success && res.user) {
        localStorage.setItem('erp_active_user', JSON.stringify(res.user));
        localStorage.setItem('erp_auth_token', res.token || '');
      }
      return res;
    } catch (e) {
      console.error('authAPI.login error:', e);
      return { success: false, message: 'تعذر الاتصال بخادم المصادقة' };
    }
  },
  getCurrentUser: async () => {
    try {
      const token = localStorage.getItem('erp_auth_token');
      if (!token) return null;
      const resp = await fetch('/api/auth/me', {
        headers: { Authorization: `Bearer ${token}` },
        timeoutMs: 25000,
        skipDedup: true,
      });
      if (!resp.ok) {
        ['erp_active_user', 'erp_auth_token', 'lp_erp_token', 'erp_token'].forEach((k) => localStorage.removeItem(k));
        return null;
      }
      const res = await resp.json();
      if (res && res.success && res.user) {
        localStorage.setItem('erp_active_user', JSON.stringify(res.user));
        if (res.token) localStorage.setItem('erp_auth_token', res.token);
        return res.user;
      }
    } catch (e) {}
    return null;
  },
  logout: () => {
    ['erp_active_user', 'erp_auth_token', 'lp_erp_token', 'erp_token'].forEach((k) => localStorage.removeItem(k));
  },
};

export const usersAPI = {
  getUsers: async () => {
    try {
      const res = await fetch('/api/users').then((r) => r.json());
      return res && res.users ? res.users : [];
    } catch (e) {
      return [];
    }
  },
  saveUser: async (userData) => {
    try {
      return await fetch('/api/users/save', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(userData),
      }).then((r) => r.json());
    } catch (e) {
      return { success: false, message: String(e) };
    }
  },
  deleteUser: async (userId) => {
    try {
      return await fetch('/api/users/delete', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id: userId }),
      }).then((r) => r.json());
    } catch (e) {
      return { success: false, message: String(e) };
    }
  },
  syncUsers: async () => {
    try {
      return await fetch('/api/users/sync', { method: 'POST' }).then((r) => r.json());
    } catch (e) {
      return { success: true };
    }
  },
};

export const tenantAPI = {
  getTenants: async () => {
    try {
      const res = await fetch('/api/tenants/list').then((r) => r.json());
      if (res && res.success && Array.isArray(res.data)) return res.data;
    } catch (e) {}
    const b = BrandService.getProfile();
    return [{ id: 'main_tenant', name: b ? b.shortName || b.name : 'ERP Master', plan: 'Enterprise', currency: 'YER' }];
  },
  getCurrentTenant: async () => {
    try {
      const res = await fetch('/api/tenants/current').then((r) => r.json());
      if (res && res.success && res.data) return res.data;
    } catch (e) {}
    return getActiveTenantInfo();
  },
  createTenant: async (data) => fetch('/api/tenants/create', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  }).then((r) => r.json()),
  switchTenant: async (tenantId) => {
    const res = await fetch('/api/tenants/switch', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ tenant_id: tenantId }),
    }).then((r) => r.json());
    if (res && res.success) setActiveTenant(res.tenant || tenantId);
    return res;
  },
};

export const auditAPI = {
  getLogs: async (params = {}) => {
    try {
      const q = new URLSearchParams(params).toString();
      const res = await fetch(`/api/audit-logs?${q}`).then((r) => r.json());
      if (res && res.success) return res;
    } catch (e) {}
    return { success: true, logs: [], total: 0 };
  },
  logAction: async (actionData) => {
    try {
      return await fetch('/api/audit-logs', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(actionData),
      }).then((r) => r.json());
    } catch (e) {
      return { success: false };
    }
  },
};

export const sequenceAPI = {
  getSequences: async () => {
    try {
      const res = await fetch('/api/number-sequences').then((r) => r.json());
      if (res && res.success && Array.isArray(res.data)) return res.data;
    } catch (e) {}
    return [];
  },
};
