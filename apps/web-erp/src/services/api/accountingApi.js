// accountingApi.js — Chart of Accounts, Journal, Expenses & Reports API (ES Module)

export async function suggestAccountCode(parentId) {
  try {
    const res = await fetch(`/api/accounts/suggest-code?parent_id=${parentId || ''}`).then((r) => r.json());
    return res.code || '101';
  } catch (e) {
    return '101';
  }
}

export async function saveAccount(payload) {
  try {
    return await fetch('/api/accounts/save', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }).then((r) => r.json());
  } catch (e) {
    return { success: false, error: e.message };
  }
}

export async function deleteAccount(payload) {
  try {
    return await fetch('/api/accounts/delete', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }).then((r) => r.json());
  } catch (e) {
    return { success: false, error: e.message };
  }
}

export async function getAccountAuditLogs() {
  try {
    const res = await fetch('/api/accounts/audit-log').then((r) => r.json());
    return res.data || [];
  } catch (e) {
    return [];
  }
}

export const journalAPI = {
  getJournalEntries: async () => {
    try {
      const res = await fetch('/api/journal').then((r) => r.json());
      return res && Array.isArray(res.data) ? res.data : [];
    } catch (e) {
      return [];
    }
  },
  createJournalEntry: async (data) => fetch('/api/journal/create', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  }).then((r) => r.json()),
};

export const expenseAPI = {
  getExpenses: async () => {
    try {
      const res = await fetch('/api/finance/expenses').then((r) => r.json());
      if (res && res.success && Array.isArray(res.data)) return res.data;
    } catch (e) {}
    try {
      const res = await fetch('/api/expenses').then((r) => r.json());
      if (res && res.success && Array.isArray(res.data)) return res.data;
    } catch (e) {}
    return [];
  },
  createExpense: async (data) => {
    const res = await fetch('/api/finance/expenses', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    });
    const json = await res.json().catch(() => ({}));
    if (!res.ok || json?.success === false) {
      throw new Error(res.extractedError || json?.error || json?.message || `خطأ (${res.status})`);
    }
    return json;
  },
  deleteExpense: async (data) => {
    const payload = typeof data === 'object' ? data : { id: data, expense_no: data };
    return await fetch('/api/finance/expenses/delete', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }).then((r) => r.json());
  },
  approveExpense: async (data) => {
    const payload = typeof data === 'object' ? data : { id: data, expense_id: data };
    const res = await fetch('/api/finance/expenses/approve', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    const json = await res.json().catch(() => ({}));
    if (!res.ok || json?.success === false) {
      throw new Error(res.extractedError || json?.error || json?.message || 'تعذر الاتصال بالسيرفر');
    }
    return json;
  },
};

export const expensesAPI = expenseAPI;

export const reportsAPI = {
  getFinancialStatements: async (params = {}) => {
    try {
      const res = await fetch(`/api/reports/financial-statements?${new URLSearchParams(params)}`).then((r) => r.json());
      return res && res.success ? res : null;
    } catch (e) { return null; }
  },
  getTrialBalance: async (params = {}) => {
    try {
      const res = await fetch(`/api/reports/trial-balance?${new URLSearchParams(params)}`).then((r) => r.json());
      return res && res.success ? res : null;
    } catch (e) { return null; }
  },
  getGeneralLedger: async (params = {}) => {
    try {
      const res = await fetch(`/api/reports/general-ledger?${new URLSearchParams(params)}`).then((r) => r.json());
      return res && res.success ? res : null;
    } catch (e) { return null; }
  },
  getReconciliations: async (params = {}) => {
    try {
      const res = await fetch(`/api/reports/reconciliations?${new URLSearchParams(params)}`).then((r) => r.json());
      return res && res.success ? res : null;
    } catch (e) { return null; }
  },
  getCashFlow: async (params = {}) => {
    try {
      const res = await fetch(`/api/reports/cash-flow?${new URLSearchParams(params)}`).then((r) => r.json());
      return res && res.success ? res : null;
    } catch (e) { return null; }
  },
  getVatReturn: async (params = {}) => {
    try {
      const res = await fetch(`/api/reports/vat-return?${new URLSearchParams(params)}`).then((r) => r.json());
      return res && res.success ? res : null;
    } catch (e) { return null; }
  },
};

export const taxNotesAPI = {
  list: async (params = {}) => {
    try {
      const qs = new URLSearchParams(params).toString();
      const res = await fetch(`/api/tax-notes${qs ? `?${qs}` : ''}`).then((r) => r.json());
      return res && Array.isArray(res.data) ? res.data : [];
    } catch (e) { return []; }
  },
  getDetail: async (noteId) => {
    const res = await fetch(`/api/tax-notes/${encodeURIComponent(noteId)}`).then((r) => r.json());
    if (!res || res.success === false) throw new Error(res?.error || 'تعذر تحميل تفاصيل الإشعار الضريبي');
    return res.data;
  },
  create: async (payload) => {
    const res = await fetch('/api/tax-notes', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    const json = await res.json().catch(() => ({}));
    if (!res.ok || json?.success === false) {
      throw new Error(res.extractedError || json?.error || json?.message || `خطأ (${res.status})`);
    }
    return json.data;
  },
};
