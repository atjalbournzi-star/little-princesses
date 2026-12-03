import React from 'react';

export function FinancialBalanceSheetView({ subTab, balanceSheetData, trialBalanceData, reportCurrency, fmtMoney, targetCode, isTBLoading }) {
  if (subTab === 'trial_balance') {
    return (
      <div className="lp-crm-portal-card rounded-[24px] border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#111C38]/90 shadow-xs overflow-hidden select-none">
        <div className="lp-crm-portal-header px-4 py-3 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <span className="lp-mini-medallion w-6 h-6 rounded-full flex items-center justify-center shrink-0">
              <svg className="w-3 h-3" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z" /></svg>
            </span>
            <h3 className="font-extrabold text-xs text-slate-900 dark:text-slate-100">ميزان المراجعة بالمجاميع والأرصدة الختامية</h3>
          </div>
          <span className={`px-2.5 py-0.5 rounded-full text-[10px] font-bold border ${trialBalanceData.isBalanced ? 'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-500/10 dark:text-emerald-400 dark:border-emerald-800' : 'bg-rose-50 text-rose-700 border-rose-200 dark:bg-rose-500/10 dark:text-rose-400 dark:border-rose-800'}`}>
            {trialBalanceData.isBalanced ? 'متزن محاسبياً 100%' : 'غير متزن'}
          </span>
        </div>
        {isTBLoading && (
          <div className="p-2 bg-rose-50/70 dark:bg-pink-950/40 border-b border-rose-200 dark:border-pink-900/60 flex items-center justify-center gap-2 text-[11px] font-bold" style={{ color: 'var(--lp-ws-medallion-fg)' }}>
            <span className="w-3 h-3 border-2 border-current border-t-transparent rounded-full animate-spin" />
            <span>جاري تحديث بيانات ميزان المراجعة...</span>
          </div>
        )}
        <div className="overflow-x-auto custom-scrollbar">
          <table className="w-full text-[11px] text-right border-collapse min-w-[920px]">
            <thead>
              <tr className="h-9 bg-slate-50/80 dark:bg-[#0F172A] text-slate-700 dark:text-slate-300 font-bold border-b border-slate-200 dark:border-slate-800">
                <th className="px-3 py-2 text-right whitespace-nowrap">كود الحساب</th>
                <th className="px-3 py-2 text-right whitespace-nowrap">اسم الحساب</th>
                <th className="px-2 py-2 text-center whitespace-nowrap">النوع</th>
                <th className="px-2 py-2 text-center whitespace-nowrap">الطبيعة</th>
                <th className="px-3 py-2 text-left font-mono whitespace-nowrap">رصيد سابق</th>
                <th className="px-3 py-2 text-left font-mono whitespace-nowrap">مجموع المدين ({targetCode})</th>
                <th className="px-3 py-2 text-left font-mono whitespace-nowrap">مجموع الدائن ({targetCode})</th>
                <th className="px-3 py-2 text-left font-mono whitespace-nowrap">رصيد ختامي مدين</th>
                <th className="px-3 py-2 text-left font-mono whitespace-nowrap">رصيد ختامي دائن</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200/70 dark:divide-slate-800/80 bg-white dark:bg-[#111C38]">
              {trialBalanceData.rows.map((r) => (
                <tr key={r.code} className="h-8 hover:bg-fuchsia-50/40 dark:hover:bg-slate-800/40 transition-colors">
                  <td className="px-3 py-1.5 font-bold font-mono whitespace-nowrap" style={{ color: 'var(--lp-ws-medallion-fg)' }}>{r.code}</td>
                  <td className="px-3 py-1.5 font-semibold text-slate-900 dark:text-white whitespace-nowrap">{r.name}</td>
                  <td className="px-2 py-1.5 text-center whitespace-nowrap"><span className="lp-crm-kpi-chip px-2 py-0.2 rounded-full border border-slate-200 dark:border-slate-700 text-[10px]">{r.type}</span></td>
                  <td className="px-2 py-1.5 text-center whitespace-nowrap"><span className={`px-2 py-0.2 rounded-full text-[10px] font-bold border ${String(r.nature || '').toLowerCase() === 'debit' ? 'bg-sky-50 text-sky-700 border-sky-200 dark:bg-sky-500/10 dark:text-sky-300 dark:border-sky-800' : 'bg-rose-50 text-rose-700 border-rose-200 dark:bg-rose-500/10 dark:text-rose-300 dark:border-rose-800'}`}>{String(r.nature || '').toLowerCase() === 'debit' ? 'مدين' : 'دائن'}</span></td>
                  <td dir="ltr" className="px-3 py-1.5 text-left font-mono text-slate-500 dark:text-slate-400 whitespace-nowrap tabular-nums">{r.opening_target !== 0 ? `${fmtMoney(r.opening_target)} ${targetCode}` : `0 ${targetCode}`}</td>
                  <td dir="ltr" className="px-3 py-1.5 text-left font-mono font-bold text-sky-700 dark:text-sky-400 whitespace-nowrap tabular-nums">{fmtMoney(r.total_debit_target)} {targetCode}</td>
                  <td dir="ltr" className="px-3 py-1.5 text-left font-mono font-bold text-rose-700 dark:text-rose-400 whitespace-nowrap tabular-nums">{fmtMoney(r.total_credit_target)} {targetCode}</td>
                  <td dir="ltr" className="px-3 py-1.5 text-left font-mono font-bold text-slate-900 dark:text-white whitespace-nowrap tabular-nums">{fmtMoney(r.debit_balance_target)} {targetCode}</td>
                  <td dir="ltr" className="px-3 py-1.5 text-left font-mono font-bold text-slate-900 dark:text-white whitespace-nowrap tabular-nums">{fmtMoney(r.credit_balance_target)} {targetCode}</td>
                </tr>
              ))}
            </tbody>
            <tfoot>
              <tr className="h-9 bg-slate-50 dark:bg-[#0F172A] font-extrabold border-t border-slate-200 dark:border-slate-700 text-[11px] text-slate-900 dark:text-white">
                <td colSpan="4" className="px-3 py-1.5 text-right whitespace-nowrap">المجاميع الإجمالية وتأكيد التوازن:</td>
                <td dir="ltr" className="px-3 py-1.5 text-left font-mono text-slate-500 whitespace-nowrap tabular-nums">{fmtMoney(trialBalanceData.grandOpening)} {targetCode}</td>
                <td dir="ltr" className="px-3 py-1.5 text-left font-mono text-sky-700 dark:text-sky-400 whitespace-nowrap tabular-nums">{fmtMoney(trialBalanceData.grandDebit)} {targetCode}</td>
                <td dir="ltr" className="px-3 py-1.5 text-left font-mono text-rose-700 dark:text-rose-400 whitespace-nowrap tabular-nums">{fmtMoney(trialBalanceData.grandCredit)} {targetCode}</td>
                <td dir="ltr" className="px-3 py-1.5 text-left font-mono whitespace-nowrap tabular-nums">{fmtMoney(trialBalanceData.grandDebitBal)} {targetCode}</td>
                <td dir="ltr" className="px-3 py-1.5 text-left font-mono whitespace-nowrap tabular-nums">{fmtMoney(trialBalanceData.grandCreditBal)} {targetCode}</td>
              </tr>
            </tfoot>
          </table>
        </div>
      </div>
    );
  }

  const blockCard = (title, rows, totalVal, accentCls) => (
    <div className="border border-slate-200/80 dark:border-slate-800 rounded-2xl overflow-hidden bg-white dark:bg-[#111C38]">
      <div className="bg-slate-50/90 dark:bg-[#0F172A] px-3 py-1.5 font-bold text-[11px] text-slate-800 dark:text-slate-200 border-b border-slate-200 dark:border-slate-800 flex justify-between">
        <span>{title}</span>
        <span dir="ltr" className={`font-mono tabular-nums ${accentCls}`}>{fmtMoney(totalVal)}</span>
      </div>
      <table className="w-full text-[11px]">
        <tbody className="divide-y divide-slate-200/70 dark:divide-slate-800/80">
          {(rows || []).map((item) => (
            <tr key={item.code} className="h-7.5 hover:bg-fuchsia-50/40 dark:hover:bg-slate-800/40 transition-colors">
              <td className="px-3 py-1 font-mono font-bold w-20" style={{ color: 'var(--lp-ws-medallion-fg)' }}>{item.code}</td>
              <td className="px-3 py-1 text-slate-800 dark:text-slate-200 font-medium">{item.name}</td>
              <td dir="ltr" className="px-3 py-1 text-left font-mono font-bold text-slate-900 dark:text-white tabular-nums">{fmtMoney(item.amount)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );

  return (
    <div className="space-y-2.5 animate-fadeIn select-none">
      <div className={`lp-crm-portal-card px-4 py-3 rounded-[20px] border flex flex-col md:flex-row md:items-center justify-between gap-2 ${balanceSheetData.isBalanced ? 'bg-emerald-50/60 dark:bg-emerald-950/40 border-emerald-200 dark:border-emerald-800' : 'bg-rose-50/60 dark:bg-rose-950/40 border-rose-200 dark:border-rose-800'}`}>
        <div>
          <div className="font-extrabold text-xs text-slate-900 dark:text-white">{balanceSheetData.isBalanced ? 'الميزانية العمومية متزنة ومطابقة تماماً' : 'تنبيه: يوجد فارق غير متزن في الميزانية'}</div>
          <p className="text-[10.5px] font-medium text-slate-600 dark:text-slate-400 mt-0.5">
            الأصول ({fmtMoney(balanceSheetData.totalAssets)} {reportCurrency}) = الخصوم وحقوق الملكية ({fmtMoney(balanceSheetData.totalLiabilitiesAndEquity)} {reportCurrency})
            {!balanceSheetData.isBalanced && ` | الفارق: ${fmtMoney(balanceSheetData.diff)} ${reportCurrency}`}
          </p>
        </div>
        <div className="lp-crm-kpi-chip flex items-center gap-2 self-end md:self-center font-mono text-[11px] font-bold bg-white dark:bg-[#0F172A] px-3 py-1.5 rounded-full border border-slate-200 dark:border-slate-700">
          <span className="text-sky-700 dark:text-sky-400">الأصول: {fmtMoney(balanceSheetData.totalAssets)}</span>
          <span className="text-slate-400"></span>
          <span style={{ color: 'var(--lp-ws-medallion-fg)' }}>الخصوم والملكية: {fmtMoney(balanceSheetData.totalLiabilitiesAndEquity)}</span>
          <span className="text-slate-500 font-sans mr-1">{reportCurrency}</span>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-2.5">
        <div className="lp-crm-portal-card rounded-[24px] border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#111C38] shadow-xs overflow-hidden flex flex-col">
          <div className="lp-crm-portal-header px-4 py-2.5 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between font-extrabold text-xs text-sky-700 dark:text-sky-400">
            <span>1. جانب الأصول (Assets)</span>
            <span dir="ltr" className="font-mono tabular-nums">{fmtMoney(balanceSheetData.totalAssets)} {reportCurrency}</span>
          </div>
          <div className="p-3 space-y-2.5 flex-1">
            {blockCard('الأصول المتداولة (Current Assets)', balanceSheetData.currentAssets, balanceSheetData.totalCurrentAssets, 'text-sky-700 dark:text-sky-400')}
            {blockCard('الأصول الثابتة (Fixed Assets)', balanceSheetData.fixedAssets, balanceSheetData.totalFixedAssets, 'text-sky-700 dark:text-sky-400')}
          </div>
          <div className="lp-crm-portal-footer px-4 py-2.5 border-t border-slate-200 dark:border-slate-800 font-extrabold text-xs text-sky-700 dark:text-sky-400 flex justify-between">
            <span>إجمالي الأصول (Total Assets)</span>
            <span dir="ltr" className="font-mono tabular-nums">{fmtMoney(balanceSheetData.totalAssets)} {reportCurrency}</span>
          </div>
        </div>

        <div className="lp-crm-portal-card rounded-[24px] border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#111C38] shadow-xs overflow-hidden flex flex-col">
          <div className="lp-crm-portal-header px-4 py-2.5 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between font-extrabold text-xs" style={{ color: 'var(--lp-ws-medallion-fg)' }}>
            <span>2. الخصوم وحقوق الملكية (Liabilities & Equity)</span>
            <span dir="ltr" className="font-mono tabular-nums">{fmtMoney(balanceSheetData.totalLiabilitiesAndEquity)} {reportCurrency}</span>
          </div>
          <div className="p-3 space-y-2.5 flex-1">
            {blockCard('الخصوم والالتزامات المتداولة (Liabilities)', balanceSheetData.currentLiabilities, balanceSheetData.totalLiabilities, 'text-rose-600 dark:text-rose-400')}
            {blockCard('حقوق الملكية ورأس المال (Equity)', [...(balanceSheetData.equityAccounts || []), { code: 'P&L', name: 'صافي أرباح / (خسائر) الفترة المحققة', amount: balanceSheetData.periodProfit }], balanceSheetData.totalEquity, 'text-fuchsia-700 dark:text-pink-300')}
          </div>
          <div className="lp-crm-portal-footer px-4 py-2.5 border-t border-slate-200 dark:border-slate-800 font-extrabold text-xs flex justify-between" style={{ color: 'var(--lp-ws-medallion-fg)' }}>
            <span>إجمالي الخصوم وحقوق الملكية</span>
            <span dir="ltr" className="font-mono tabular-nums">{fmtMoney(balanceSheetData.totalLiabilitiesAndEquity)} {reportCurrency}</span>
          </div>
        </div>
      </div>
    </div>
  );
}
export default FinancialBalanceSheetView;
