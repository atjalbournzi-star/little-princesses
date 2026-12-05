import React from 'react';
import DataTable from '../../../components/ui/DataTable.jsx';

export function ExpensesTable({
  expenses = [],
  currencyDisplay = 'YER ',
  onDeleteExpense,
  onPrintExpense,
  onApproveExpense,
  approvingId = null
}) {
  const icoBtn = 'w-6 h-6 rounded-full bg-white dark:bg-slate-800 hover:bg-slate-100 dark:hover:bg-slate-700 border border-slate-200 dark:border-slate-700 flex items-center justify-center transition cursor-pointer shrink-0';

  if (!expenses || expenses.length === 0) {
    return (
      <div className="text-center py-12 text-slate-500 dark:text-slate-400 text-xs font-bold rounded-2xl border border-dashed border-slate-200 dark:border-slate-800">
        لا توجد مصروفات تطابق شروط البحث الحالية
      </div>
    );
  }

  return (
    <DataTable
      variant="financial"
      dir="rtl"
      wrapperClassName="overflow-x-auto custom-scrollbar rounded-2xl border border-slate-200/80 dark:border-slate-800 bg-white dark:bg-[#111C38] select-none"
      theadClassName="sticky top-0 z-10 bg-slate-50/80 dark:bg-[#0F172A] border-b border-slate-200 dark:border-slate-800"
      theadRowClassName="h-9"
      thClassName="py-2 px-3 text-[11px] font-bold text-slate-700 dark:text-slate-300 whitespace-nowrap"
      tbodyClassName="divide-y divide-slate-200/70 dark:divide-slate-800/60 bg-white dark:bg-transparent"
      rowClassName="h-9 hover:bg-fuchsia-50/40 dark:hover:bg-slate-800/40 transition-colors text-[11.5px]"
      rows={expenses}
      rowKey={(e, idx) => e.id || e.expense_no || idx}
      columns={[
        { key: 'category', header: 'البند / التصنيف', align: 'right', nowrap: true, cellClassName: 'font-bold text-slate-900 dark:text-white', render: (e) => (<div className="flex items-center gap-1.5"><span>{e.exp_category || e.category || 'مصروف تشغيلي'}</span>{e.isVoucher && <span className="text-[9.5px] bg-amber-50 dark:bg-amber-950/50 text-amber-700 dark:text-amber-300 font-bold px-2 py-0.2 rounded-full border border-amber-200 dark:border-amber-700/40">سند صرف</span>}</div>) },
        { key: 'notes', header: 'البيان / الشرح', align: 'right', cellClassName: 'text-slate-700 dark:text-slate-200 max-w-xs truncate', cellTitle: (e) => e.notes || '', render: (e) => e.notes || '—' },
        { key: 'amount', header: 'المبلغ الصافي', numeric: true, nowrap: true, cellClassName: 'font-extrabold text-rose-700 dark:text-rose-400', render: (e) => <>{(parseFloat(e.net_amount || e.amount || 0)).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })} <span className="text-[9.5px] font-sans font-semibold text-slate-400">{e.currency || currencyDisplay}</span></> },
        { key: 'account', header: 'حساب الصرف', align: 'right', mono: true, nowrap: true, cellClassName: 'text-slate-600 dark:text-slate-300 text-[11px]', render: (e) => e.account_id || e.payment_source || '—' },
        { key: 'method', header: 'طريقة الدفع', align: 'right', nowrap: true, cellClassName: 'text-slate-700 dark:text-slate-200', render: (e) => e.payment_method || e.pay_method || 'نقد (كاش)' },
        { key: 'status', header: 'حالة الاعتماد', align: 'center', nowrap: true, headerClassName: 'px-2', cellClassName: 'px-2', render: (e) => ((e.status || '').toLowerCase() === 'draft' ? <span className="inline-flex px-2 py-0.5 rounded-full text-[10px] font-bold bg-amber-50 dark:bg-amber-500/20 text-amber-700 dark:text-amber-300 border border-amber-200 dark:border-amber-500/40">مسودة</span> : <span className="inline-flex px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-50 dark:bg-emerald-500/20 text-emerald-700 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-500/40">مرحل ومعتمد</span>) },
        { key: 'date', header: 'التاريخ', align: 'center', mono: true, nowrap: true, headerClassName: 'px-2', cellClassName: 'px-2 text-slate-500 dark:text-slate-400 text-[10.5px]', render: (e) => e.date || e.expense_date || '—' },
        { key: 'actions', header: 'إجراءات', align: 'center', nowrap: true, headerClassName: 'px-2', cellClassName: 'px-2', render: (e) => {
          const isDraft = (e.status || '').toLowerCase() === 'draft';
          return (
            <div className="flex items-center justify-center gap-1">
              {isDraft && onApproveExpense && <button type="button" disabled={approvingId === (e.id || e.expense_no)} onClick={() => onApproveExpense(e)} title="اعتماد وترحيل المصروف" className="lp-brand-cta no-lift h-6 px-2.5 rounded-full text-[10px] font-bold cursor-pointer disabled:opacity-50">{approvingId === (e.id || e.expense_no) ? 'جاري...' : 'اعتماد'}</button>}
              {onPrintExpense && <button type="button" onClick={() => onPrintExpense(e)} title="طباعة سند صرف المصروف" className={icoBtn} style={{ color: 'var(--lp-ws-medallion-fg)' }}><svg className="w-3 h-3" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M17 17h2a2 2 0 002-2v-4a2 2 0 00-2-2H5a2 2 0 00-2 2v4a2 2 0 002 2h2m2 4h6a2 2 0 002-2v-4a2 2 0 00-2-2H9a2 2 0 00-2 2v4a2 2 0 002 2zm8-12V5a2 2 0 00-2-2H9a2 2 0 00-2 2v4h10z" /></svg></button>}
              {onDeleteExpense && <button type="button" onClick={() => onDeleteExpense(e)} title="حذف المصروف وإلغاء القيد المالي" className="w-6 h-6 rounded-full bg-rose-50 hover:bg-rose-100 dark:bg-rose-950/40 dark:hover:bg-rose-900/60 text-rose-600 dark:text-rose-400 border border-rose-200 dark:border-rose-800/60 flex items-center justify-center transition cursor-pointer"><svg className="w-3 h-3" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" /></svg></button>}
            </div>
          );
        } },
      ]}
    />
  );
}
export const ExpenseTable = ExpensesTable;
export default ExpensesTable;
