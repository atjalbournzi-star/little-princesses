import React from 'react';
import DataTable from '../../../components/ui/DataTable.jsx';
import { CurrencyService } from '../../../services/currencyService.js';

export function AccountsTable({
  accountsWithRollupBalances = [],
  isBaseCurrency, activeTargetCurr, currDef = { display: 'YER ', decimals: 0 },
  onOpenEditModal, onToggleStatus, onDeleteAccount, onViewDetail
}) {
  const postingAccounts = accountsWithRollupBalances.filter((a) => !a.hasChildren);
  const fmt = (val) => {
    const v = isBaseCurrency ? val : (CurrencyService ? CurrencyService.fromBase(val, activeTargetCurr) : val);
    return Number(v || 0).toLocaleString('en-US', { minimumFractionDigits: isBaseCurrency ? 0 : (currDef.decimals || 2), maximumFractionDigits: currDef.decimals !== undefined ? currDef.decimals : 2 });
  };
  const typeBadge = (t) => ({
    'أصول': 'bg-rose-50 dark:bg-teal-950/60 text-rose-700 dark:text-teal-300 border-rose-200 dark:border-teal-800/60',
    'خصوم': 'bg-amber-50 dark:bg-amber-950/60 text-amber-700 dark:text-amber-300 border-amber-200 dark:border-amber-800/60',
    'حقوق ملكية': 'bg-purple-50 dark:bg-indigo-950/60 text-purple-700 dark:text-indigo-300 border-purple-200 dark:border-indigo-800/60',
    'إيرادات': 'bg-emerald-50 dark:bg-emerald-950/60 text-emerald-700 dark:text-emerald-300 border-emerald-200 dark:border-emerald-800/60',
  }[t] || 'bg-slate-50 dark:bg-rose-950/60 text-slate-700 dark:text-rose-300 border-slate-200 dark:border-rose-800/60');
  const icoBtn = 'w-6 h-6 rounded-full bg-white dark:bg-slate-800 hover:bg-slate-100 dark:hover:bg-slate-700 border border-slate-200 dark:border-slate-700 flex items-center justify-center transition cursor-pointer shrink-0';

  if (postingAccounts.length === 0) {
    return (
      <div className="lp-crm-portal-card bg-white dark:bg-[#111C38] rounded-[24px] p-10 border border-slate-200 dark:border-slate-800 text-center text-slate-400 select-none">
        <p className="text-xs font-bold text-slate-600 dark:text-slate-400">لا توجد حسابات حركة لعرضها في الجدول</p>
      </div>
    );
  }

  return (
    <div className="lp-crm-portal-card overflow-hidden rounded-[24px] border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#111C38]/90 select-none">
      <div className="lp-crm-portal-header px-4 py-2.5 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <span className="lp-mini-medallion w-6 h-6 rounded-full flex items-center justify-center shrink-0">
            <svg className="w-3 h-3" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M3 10h18M3 14h18m-9-4v8m-7 4h14a2 2 0 002-2V6a2 2 0 00-2-2H5a2 2 0 00-2 2v12a2 2 0 002 2z" /></svg>
          </span>
          <h3 className="text-xs font-extrabold text-slate-800 dark:text-slate-100">قائمة الحسابات الجدولية (حسابات الحركة)</h3>
        </div>
        <span className="lp-crm-kpi-chip text-[10px] font-bold px-2.5 py-0.5 rounded-full border border-slate-200 dark:border-slate-700 font-mono">{postingAccounts.length} حساب</span>
      </div>
      <DataTable
        variant="financial"
        wrapperClassName="overflow-x-auto custom-scrollbar"
        theadClassName="sticky top-0 z-10 bg-slate-50/80 dark:bg-[#0F172A] border-b border-slate-200 dark:border-slate-800"
        theadRowClassName="h-9"
        thClassName="py-2 px-3 text-[11px] font-bold text-slate-700 dark:text-slate-200 whitespace-nowrap"
        tbodyClassName="divide-y divide-slate-200/70 dark:divide-slate-800/60 bg-white dark:bg-transparent"
        rowClassName={(acc) => `h-9 hover:bg-fuchsia-50/40 dark:hover:bg-slate-800/40 text-[11.5px] font-medium transition-colors ${acc.is_active === 0 ? 'opacity-50' : ''}`}
        rows={postingAccounts}
        rowKey={(acc, idx) => acc.id || acc.code || idx}
        columns={[
          { key: 'code', header: 'كود الحساب', align: 'right', dir: 'ltr', nowrap: true, render: (acc) => <span className="font-mono text-slate-600 dark:text-slate-400 font-bold text-[11px]">{acc.code}</span> },
          { key: 'name', header: 'اسم الحساب', align: 'right', nowrap: true, render: (acc) => (<><span className="font-bold text-slate-900 dark:text-slate-100">{acc.name}</span>{acc.name_en && <span className="block text-[9.5px] text-slate-400 font-mono">{acc.name_en}</span>}</>) },
          { key: 'type', header: 'النوع', align: 'center', nowrap: true, headerClassName: 'px-2', cellClassName: 'px-2', render: (acc) => <span className={`inline-flex px-2 py-0.5 rounded-full text-[10px] font-bold border ${typeBadge(acc.account_type)}`}>{acc.account_type}</span> },
          { key: 'nature', header: 'الطبيعة', align: 'center', nowrap: true, headerClassName: 'px-2', cellClassName: 'px-2', render: (acc) => { const isCredit = acc.nature === 'credit'; return <span className={`inline-flex px-2 py-0.5 rounded-full text-[10px] font-semibold border ${isCredit ? 'bg-purple-50 dark:bg-purple-950/60 text-purple-700 dark:text-purple-300 border-purple-200 dark:border-purple-800/60' : 'bg-indigo-50 dark:bg-indigo-950/60 text-indigo-700 dark:text-indigo-300 border-indigo-200 dark:border-indigo-800/60'}`}>{isCredit ? 'دائن' : 'مدين'}</span>; } },
          { key: 'debit', header: 'إجمالي المدين', align: 'left', mono: true, tabular: true, nowrap: true, cellClassName: 'text-slate-700 dark:text-slate-200 font-bold text-xs', render: (acc) => <>{fmt(parseFloat(acc.total_debit) || 0)} <span className="text-[9.5px] text-slate-400 font-normal">YER</span></> },
          { key: 'credit', header: 'إجمالي الدائن', align: 'left', mono: true, tabular: true, nowrap: true, cellClassName: 'text-slate-700 dark:text-slate-200 font-bold text-xs', render: (acc) => <>{fmt(parseFloat(acc.total_credit) || 0)} <span className="text-[9.5px] text-slate-400 font-normal">YER</span></> },
          { key: 'balance', header: `الرصيد الحالي (${activeTargetCurr})`, align: 'left', mono: true, tabular: true, nowrap: true, render: (acc) => { const balance = parseFloat(acc.balance) || 0; return <><span dir="ltr" className={`inline-block font-extrabold text-xs ${balance < 0 ? 'text-rose-600 dark:text-rose-400' : 'text-slate-900 dark:text-white'}`}>{fmt(balance)}</span><span className="text-[9.5px] text-slate-400 font-normal mr-1">{currDef.display}</span></>; } },
          { key: 'status', header: 'الحالة', align: 'center', nowrap: true, headerClassName: 'px-2', cellClassName: 'px-2', render: (acc) => <span className={`inline-flex px-2 py-0.5 rounded-full text-[10px] font-bold border ${acc.is_active === 1 ? 'bg-emerald-50 dark:bg-emerald-950/60 text-emerald-700 dark:text-emerald-300 border-emerald-200 dark:border-emerald-800/60' : 'bg-slate-100 dark:bg-slate-800 text-slate-500 border-slate-300 dark:border-slate-700'}`}>{acc.is_active === 1 ? 'نشط' : 'معطل'}</span> },
          { key: 'actions', header: 'إجراءات', align: 'center', nowrap: true, headerClassName: 'px-2', cellClassName: 'px-2', render: (acc) => {
            const cannotDelete = Math.abs(parseFloat(acc.balance) || 0) > 0.001 || acc.hasChildren;
            return (
              <div className="flex items-center justify-center gap-1">
                <button onClick={() => onViewDetail(acc)} title="عرض التفاصيل" className={icoBtn} style={{ color: 'var(--lp-ws-medallion-fg)' }}><svg className="w-3 h-3" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" /><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M2.458 12C3.732 7.943 7.523 5 12 5c4.478 0 8.268 2.943 9.542 7-1.274 4.057-5.064 7-9.542 7-4.477 0-8.268-2.943-9.542-7z" /></svg></button>
                <button onClick={() => onOpenEditModal(acc)} title="تعديل" className={`${icoBtn} text-slate-600 dark:text-slate-300`}><svg className="w-3 h-3" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15.232 5.232l3.536 3.536m-2.036-5.036a2.5 2.5 0 113.536 3.536L6.5 21.036H3v-3.572L16.732 3.732z" /></svg></button>
                <button onClick={() => onToggleStatus(acc)} title={acc.is_active === 1 ? 'تعطيل' : 'تفعيل'} className={icoBtn}>{acc.is_active === 1 ? <svg className="w-3 h-3 text-amber-600" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M18.364 18.364A9 9 0 005.636 5.636m12.728 12.728L5.636 5.636" /></svg> : <svg className="w-3 h-3 text-emerald-600" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" /></svg>}</button>
                <button onClick={() => !cannotDelete && onDeleteAccount(acc)} disabled={cannotDelete} title={cannotDelete ? 'لا يمكن حذف حساب به رصيد أو فروع' : 'حذف'} className={`w-6 h-6 rounded-full border flex items-center justify-center transition shrink-0 ${cannotDelete ? 'bg-slate-100 dark:bg-slate-800/40 text-slate-400 border-slate-200 dark:border-slate-800 cursor-not-allowed opacity-40' : 'bg-rose-50 hover:bg-rose-100 dark:bg-rose-950/40 text-rose-600 dark:text-rose-400 border-rose-200 dark:border-rose-800/60 cursor-pointer'}`}><svg className="w-3 h-3" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" /></svg></button>
              </div>
            );
          } },
        ]}
      />
    </div>
  );
}
export default AccountsTable;
