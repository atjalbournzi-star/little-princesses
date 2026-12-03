import React from 'react';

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
    <div className="overflow-x-auto custom-scrollbar rounded-2xl border border-slate-200/80 dark:border-slate-800 bg-white dark:bg-[#111C38] select-none">
      <table className="w-full text-right border-collapse" dir="rtl">
        <thead className="sticky top-0 z-10 bg-slate-50/80 dark:bg-[#0F172A] border-b border-slate-200 dark:border-slate-800">
          <tr className="h-9">
            <th className="py-2 px-3 text-right text-[11px] font-bold text-slate-700 dark:text-slate-300 whitespace-nowrap">البند / التصنيف</th>
            <th className="py-2 px-3 text-right text-[11px] font-bold text-slate-700 dark:text-slate-300 whitespace-nowrap">البيان / الشرح</th>
            <th className="py-2 px-3 text-left text-[11px] font-bold text-slate-700 dark:text-slate-300 whitespace-nowrap">المبلغ الصافي</th>
            <th className="py-2 px-3 text-right text-[11px] font-bold text-slate-700 dark:text-slate-300 whitespace-nowrap">حساب الصرف</th>
            <th className="py-2 px-3 text-right text-[11px] font-bold text-slate-700 dark:text-slate-300 whitespace-nowrap">طريقة الدفع</th>
            <th className="py-2 px-2 text-center text-[11px] font-bold text-slate-700 dark:text-slate-300 whitespace-nowrap">حالة الاعتماد</th>
            <th className="py-2 px-2 text-center text-[11px] font-bold text-slate-700 dark:text-slate-300 whitespace-nowrap">التاريخ</th>
            <th className="py-2 px-2 text-center text-[11px] font-bold text-slate-700 dark:text-slate-300 whitespace-nowrap">إجراءات</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-200/70 dark:divide-slate-800/60 bg-white dark:bg-transparent">
          {expenses.map((e, idx) => {
            const rowKey = e.id || e.expense_no || idx;
            const amtNum = parseFloat(e.net_amount || e.amount || 0);
            const currText = e.currency || currencyDisplay;
            const isDraft = (e.status || '').toLowerCase() === 'draft';

            return (
              <tr key={rowKey} className="h-9 hover:bg-fuchsia-50/40 dark:hover:bg-slate-800/40 transition-colors text-[11.5px]">
                <td className="py-1.5 px-3 font-bold text-slate-900 dark:text-white whitespace-nowrap">
                  <div className="flex items-center gap-1.5">
                    <span>{e.exp_category || e.category || 'مصروف تشغيلي'}</span>
                    {e.isVoucher && <span className="text-[9.5px] bg-amber-50 dark:bg-amber-950/50 text-amber-700 dark:text-amber-300 font-bold px-2 py-0.2 rounded-full border border-amber-200 dark:border-amber-700/40">سند صرف</span>}
                  </div>
                </td>
                <td className="py-1.5 px-3 text-slate-700 dark:text-slate-200 max-w-xs truncate" title={e.notes || ''}>{e.notes || '—'}</td>
                <td className="py-1.5 px-3 text-left font-extrabold font-mono tabular-nums text-rose-700 dark:text-rose-400 whitespace-nowrap" dir="ltr">
                  {amtNum.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })} <span className="text-[9.5px] font-sans font-semibold text-slate-400">{currText}</span>
                </td>
                <td className="py-1.5 px-3 text-slate-600 dark:text-slate-300 font-mono text-[11px] whitespace-nowrap">{e.account_id || e.payment_source || '—'}</td>
                <td className="py-1.5 px-3 text-slate-700 dark:text-slate-200 whitespace-nowrap">{e.payment_method || e.pay_method || 'نقد (كاش)'}</td>
                <td className="py-1.5 px-2 text-center whitespace-nowrap">
                  {isDraft ? (
                    <span className="inline-flex px-2 py-0.5 rounded-full text-[10px] font-bold bg-amber-50 dark:bg-amber-500/20 text-amber-700 dark:text-amber-300 border border-amber-200 dark:border-amber-500/40">مسودة</span>
                  ) : (
                    <span className="inline-flex px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-50 dark:bg-emerald-500/20 text-emerald-700 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-500/40">مرحل ومعتمد</span>
                  )}
                </td>
                <td className="py-1.5 px-2 text-center text-slate-500 dark:text-slate-400 font-mono text-[10.5px] whitespace-nowrap">{e.date || e.expense_date || '—'}</td>
                <td className="py-1.5 px-2 text-center whitespace-nowrap">
                  <div className="flex items-center justify-center gap-1">
                    {isDraft && onApproveExpense && (
                      <button type="button" disabled={approvingId === (e.id || e.expense_no)} onClick={() => onApproveExpense(e)} title="اعتماد وترحيل المصروف" className="lp-brand-cta no-lift h-6 px-2.5 rounded-full text-[10px] font-bold cursor-pointer disabled:opacity-50">
                        {approvingId === (e.id || e.expense_no) ? 'جاري...' : 'اعتماد'}
                      </button>
                    )}
                    {onPrintExpense && (
                      <button type="button" onClick={() => onPrintExpense(e)} title="طباعة سند صرف المصروف" className={icoBtn} style={{ color: 'var(--lp-ws-medallion-fg)' }}>
                        <svg className="w-3 h-3" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M17 17h2a2 2 0 002-2v-4a2 2 0 00-2-2H5a2 2 0 00-2 2v4a2 2 0 002 2h2m2 4h6a2 2 0 002-2v-4a2 2 0 00-2-2H9a2 2 0 00-2 2v4a2 2 0 002 2zm8-12V5a2 2 0 00-2-2H9a2 2 0 00-2 2v4h10z" /></svg>
                      </button>
                    )}
                    {onDeleteExpense && (
                      <button type="button" onClick={() => onDeleteExpense(e)} title="حذف المصروف وإلغاء القيد المالي" className="w-6 h-6 rounded-full bg-rose-50 hover:bg-rose-100 dark:bg-rose-950/40 dark:hover:bg-rose-900/60 text-rose-600 dark:text-rose-400 border border-rose-200 dark:border-rose-800/60 flex items-center justify-center transition cursor-pointer">
                        <svg className="w-3 h-3" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" /></svg>
                      </button>
                    )}
                  </div>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
export const ExpenseTable = ExpensesTable;
export default ExpensesTable;
