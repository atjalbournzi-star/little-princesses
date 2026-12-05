// authApi.js - Authentication, Users RBAC, Multi-Tenancy & Audit Logs API (ES Module)

import { getActiveTenantInfo, setActiveTenant, clearTenantAndSessionCache } from './apiCore.js';

export const authAPI = {
  login: async (username, password, tenantSlug = '') => {
    try {
      const slug = String(tenantSlug || '').trim();
      const body = { username, password };
      if (slug) {
        body.tenant_slug = slug;
        body.subdomain = slug;
      }
      const res = await fetch('/api/auth/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      }).then((r) => r.json());
      if (res && res.success && res.user) {
        clearTenantAndSessionCache();
        localStorage.setItem('erp_active_user', JSON.stringify(res.user));
        localStorage.setItem('erp_auth_token', res.token || '');
        const tid = res.user.tenant_id || 'TENANT-01';
        const sub = res.user.tenant_subdomain || slug || '';
        if (sub) localStorage.setItem('lp_last_tenant_slug', sub);
        setActiveTenant({ id: tid, subdomain: sub, name: res.user.tenant_name || sub || tid, plan: 'Enterprise' });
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
        clearTenantAndSessionCache();
        return null;
      }
      const res = await resp.json();
      if (res && res.success && res.user) {
        localStorage.setItem('erp_active_user', JSON.stringify(res.user));
        if (res.token) localStorage.setItem('erp_auth_token', res.token);
        if (res.user.tenant_id) {
          const cur = getActiveTenantInfo();
          if (cur.id !== res.user.tenant_id) {
            setActiveTenant({ id: res.user.tenant_id, subdomain: res.user.tenant_subdomain || '', name: res.user.tenant_subdomain || res.user.tenant_id, plan: 'Enterprise' });
          }
        }
        return res.user;
      }
    } catch (e) {}
    return null;
  },
  logout: () => {
    clearTenantAndSessionCache();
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
      const res = await fetch('/api/v1/platform/tenants').then((r) => r.json());
      if (res && res.success && Array.isArray(res.tenants || res.data)) return res.tenants || res.data;
    } catch (e) {}
    return [getActiveTenantInfo()];
  },
  getCurrentTenant: async () => {
    try {
      const res = await fetch('/api/v1/tenants/current').then((r) => r.json());
      const t = res && res.success ? (res.tenant || res.data) : null;
      if (t) {
        setActiveTenant(t);
        return t;
      }
    } catch (e) {}
    return getActiveTenantInfo();
  },
  createTenant: async (data) => fetch('/api/v1/platform/tenants', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  }).then((r) => r.json()),
  updateTenantStatus: async (tenantId, isActive) => fetch(`/api/v1/platform/tenants/${encodeURIComponent(tenantId)}/status`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ is_active: Boolean(isActive) }),
  }).then((r) => r.json()),
  switchTenant: async (tenantOrId) => {
    const slug = typeof tenantOrId === 'object' ? (tenantOrId?.subdomain || tenantOrId?.id || '') : String(tenantOrId || '');
    if (slug) localStorage.setItem('lp_last_tenant_slug', slug);
    clearTenantAndSessionCache();
    return { success: true, requiresRelogin: true, tenantSlug: slug };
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
