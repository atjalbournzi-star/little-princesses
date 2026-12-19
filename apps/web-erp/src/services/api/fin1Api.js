// fin1Api.js - Unified API Client for UI-FIN1 (AR/AP Aging, Budgets, FX, Intercompany, Auditor, HR Accruals)
import { apiFetch } from './apiClient.js';
import { ecoReq, formatEcoNum, getActiveStoredUser } from './eco1Api.js';

export { formatEcoNum as formatFinNum, getActiveStoredUser };

// --- AR/AP Aging, Credit Limits & Multi-Invoice Payment Allocations ---
export const fetchAgingReport = (kind = 'AR', query = {}) =>
  ecoReq(kind === 'AP' ? '/api/reports/aging/ap' : '/api/reports/aging/ar', { query, fallback: 'تعذر جلب تقرير أعمار الذمم' });

export const updatePartyCreditLimit = (partyType, partyId, payload) =>
  ecoReq(`/api/${partyType === 'supplier' ? 'suppliers' : 'customers'}/${encodeURIComponent(partyId)}/credit-limit`, {
    method: 'PUT', body: payload, fallback: 'تعذر تحديث حد الائتمان وشروط السداد',
  });

export const fetchPaymentAllocations = (query = {}) =>
  ecoReq('/api/payment-allocations', { query, fallback: 'تعذر جلب سجل توزيع الدفعات' });

export const allocatePaymentInvoices = (payload) =>
  ecoReq('/api/payments/allocate', { method: 'POST', body: payload, fallback: 'تعذر توزيع الدفعة على الفواتير' });

// --- Budgets, Transfers & Budget-vs-Actual Variance ---
export const fetchBudgets = (query = {}) =>
  ecoReq('/api/budgets', { query, fallback: 'تعذر جلب قائمة الموازنات التقديرية' });

export const createBudgetRecord = (payload) =>
  ecoReq('/api/budgets', { method: 'POST', body: payload, fallback: 'تعذر إنشاء الموازنة التقديرية' });

export const fetchBudgetDetail = (budgetId) =>
  ecoReq(`/api/budgets/${encodeURIComponent(budgetId)}`, { fallback: 'تعذر جلب تفاصيل الموازنة' });

export const upsertBudgetLinesApi = (budgetId, payload) =>
  ecoReq(`/api/budgets/${encodeURIComponent(budgetId)}/lines`, { method: 'POST', body: payload, fallback: 'تعذر حفظ بنود الموازنة' });

export const activateBudgetApi = (budgetId, payload = {}) =>
  ecoReq(`/api/budgets/${encodeURIComponent(budgetId)}/activate`, { method: 'POST', body: payload, fallback: 'تعذر تفعيل الموازنة' });

export const updateBudgetControlModeApi = (budgetId, control_mode) =>
  ecoReq(`/api/budgets/${encodeURIComponent(budgetId)}/control-mode`, {
    method: 'PATCH', body: { control_mode }, fallback: 'تعذر تحديث نمط الرقابة',
  });

export const transferBudgetApi = (budgetId, payload) =>
  ecoReq(`/api/budgets/${encodeURIComponent(budgetId)}/transfers`, { method: 'POST', body: payload, fallback: 'تعذر تنفيذ المناقلة بين البنود' });

export const fetchBudgetVariance = (budgetId, query = {}) =>
  ecoReq(budgetId ? `/api/budgets/${encodeURIComponent(budgetId)}/variance` : '/api/reports/budget-vs-actual', {
    query, fallback: 'تعذر جلب تقرير انحراف الموازنة',
  });

// --- IAS 21 FX Revaluation ---
export const fetchFxRevalRuns = (limit = 50) =>
  ecoReq('/api/accounting/fx-revaluation/runs', { query: { limit }, fallback: 'تعذر جلب سجل إعادة تقييم العملات' });

export const previewFxReval = (payload = {}) =>
  ecoReq('/api/accounting/fx-revaluation/preview', { method: 'POST', body: payload, fallback: 'تعذر معاينة إعادة تقييم العملات' });

export const executeFxReval = (payload = {}) =>
  ecoReq('/api/accounting/fx-revaluation/execute', { method: 'POST', body: payload, fallback: 'تعذر ترحيل إعادة تقييم العملات' });

// --- Multi-Branch, Intercompany Transfers & Consolidation ---
export const fetchBranches = (includeInactive = false) =>
  ecoReq('/api/branches', { query: includeInactive ? { include_inactive: 'true' } : {}, fallback: 'تعذر جلب سجل الفروع' });

export const createBranchApi = (payload) =>
  ecoReq('/api/branches', { method: 'POST', body: payload, fallback: 'تعذر إنشاء الفرع الجديد' });

export const fetchIcTransfers = (query = {}) =>
  ecoReq('/api/intercompany/transfers', { query, fallback: 'تعذر جلب التحويلات البينية' });

export const postIcTransferApi = (payload) =>
  ecoReq('/api/intercompany/transfers', { method: 'POST', body: payload, fallback: 'تعذر ترحيل التحويل البيني' });

export const reverseIcTransferApi = (transferId, reason = '') =>
  ecoReq(`/api/intercompany/transfers/${encodeURIComponent(transferId)}/reverse`, {
    method: 'POST', body: { reason }, fallback: 'تعذر عكس التحويل البيني',
  });

export const fetchConsolidationPackage = (query = {}) =>
  ecoReq('/api/consolidation/package', { query, fallback: 'تعذر جلب حزمة القوائم الموحدة' });

// --- Cryptographic Audit Chain & External Auditor Export ---
export async function verifyAuditChainApi() {
  const resp = await apiFetch('/api/audit/chain/verify');
  const parsed = await resp.json().catch(() => ({}));
  if ((resp.ok || resp.status === 409) && parsed?.data) return parsed.data;
  throw new Error(parsed?.error || parsed?.message || 'تعذر التحقق من سلسلة التدقيق');
}

export const fetchAuditorPackageJson = (query = {}) =>
  ecoReq('/api/audit/export-package', { query: { ...query, format: 'json' }, fallback: 'تعذر تجهيز حزمة المدقق الخارجي' });

export async function downloadAuditorPackageZip(query = {}) {
  const qs = new URLSearchParams({ format: 'zip' });
  if (query.start_date) qs.set('start_date', query.start_date);
  if (query.end_date) qs.set('end_date', query.end_date);
  const resp = await apiFetch(`/api/audit/export-package?${qs.toString()}`);
  if (!resp.ok) {
    const err = await resp.json().catch(() => ({}));
    throw new Error(err?.error || err?.message || 'تعذر تنزيل حزمة المدقق ZIP');
  }
  const blob = await resp.blob();
  const cd = resp.headers.get('content-disposition') || '';
  const match = cd.match(/filename="?([^";]+)"?/i);
  const filename = match ? match[1] : `auditor_package_${query.start_date || 'all'}_${query.end_date || 'now'}.zip`;
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
  return filename;
}

// --- HR IAS 19 Accruals, Settlement & Locked Payslips ---
export const fetchHrProvisionBalances = (query = {}) =>
  ecoReq('/api/hr/accruals/balances', { query, fallback: 'تعذر جلب أرصدة مخصصات الموظفين' });

export const fetchHrAccrualEntries = (query = {}) =>
  ecoReq('/api/hr/accruals/entries', { query, fallback: 'تعذر جلب سجل قيود المخصصات' });

export const runMonthlyHrAccrualsApi = (payload) =>
  ecoReq('/api/hr/accruals/run', { method: 'POST', body: payload, fallback: 'تعذر تشغيل استحقاق المخصصات الشهري' });

export const settleHrBenefitsApi = (payload) =>
  ecoReq('/api/hr/settlements', { method: 'POST', body: payload, fallback: 'تعذر تصفية مستحقات الموظف' });

export const fetchLockedPayslip = (itemId) =>
  ecoReq(`/api/hr/payslips/${encodeURIComponent(itemId)}`, { fallback: 'تعذر جلب قسيمة الراتب المقفلة' });
