import React from 'react';
import { TreasuryAccountSelect } from '../../../components/shared/TreasuryAccountSelect.jsx';

export function PayrollFilterBar({
  filterType = 'all', setFilterType,
  filterRole = 'all', setFilterRole,
  filterStatus = 'all', setFilterStatus,
  roles = [], pendingCount = 0, isSubmitting = false, onDisburseBulk,
  payrollAccountId = '', setPayrollAccountId, currencyDisplay = 'YER',
}) {
  const sel = 'h-8 px-2.5 text-[11px] font-semibold bg-white dark:bg-slate-800 text-slate-800 dark:text-slate-200 border border-slate-200 dark:border-slate-700 rounded-xl outline-none cursor-pointer';
  return (
    <div className="lp-crm-section-box shrink-0 flex flex-wrap items-center justify-between gap-2 bg-slate-50 dark:bg-slate-900/90 border border-slate-200 dark:border-slate-800 px-3 py-2 rounded-2xl select-none">
      <div className="flex items-center gap-1.5 flex-wrap">
        <span className="text-[11px] font-bold text-slate-600 dark:text-slate-400 shrink-0">تصفية المسير:</span>
        <select value={filterType} onChange={(e) => setFilterType(e.target.value)} className={sel}>
          <option value="all">نوع الأجر: الكل</option>
          <option value="بالقطعة">بالقطعة (Piece Rate)</option>
          <option value="راتب شهري">راتب شهري (Monthly)</option>
        </select>
        <select value={filterRole} onChange={(e) => setFilterRole(e.target.value)} className={sel}>
          <option value="all">القسم / الدور: الكل</option>
          {roles.map((r) => <option key={r} value={r}>{r}</option>)}
        </select>
        <select value={filterStatus} onChange={(e) => setFilterStatus(e.target.value)} className={sel}>
          <option value="all">حالة الصرف: الكل</option>
          <option value="معلق">بانتظار الصرف ({pendingCount})</option>
          <option value="تم الصرف">تم الصرف</option>
        </select>
      </div>

      <div className="shrink-0 flex items-center gap-2 flex-wrap">
        <TreasuryAccountSelect value={payrollAccountId} onChange={setPayrollAccountId} mode="all" currency={currencyDisplay || 'YER'} className={`${sel} max-w-[210px]`} />
        <button
          type="button" onClick={onDisburseBulk} disabled={pendingCount === 0 || isSubmitting}
          className="lp-brand-cta no-lift h-8 px-3.5 text-[11px] font-bold rounded-full shadow-xs flex items-center gap-1.5 transition cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed shrink-0"
        >
          <span>{isSubmitting ? 'جاري الصرف...' : 'اعتماد وصرف المسير المجمع'}</span>
          {pendingCount > 0 && !isSubmitting && <span className="bg-white/25 px-1.5 py-0.2 rounded-full font-mono text-[10px]">{pendingCount}</span>}
        </button>
      </div>
    </div>
  );
}
export default PayrollFilterBar;
