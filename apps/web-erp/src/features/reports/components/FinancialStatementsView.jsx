import React from 'react';

export function FinancialStatementsView({
  subTab, generalLedgerRows, cashBankReconciliation, statementData,
  statementType, targetCode, reportCurrency, fmtMoney, isGLLoading,
  selectedLedgerAcc, accounts = []
}) {
  const [actualBalances, setActualBalances] = React.useState({});

  if (subTab === 'general_ledger') {
    const curAcc = (accounts || []).find((a) => a.id === selectedLedgerAcc || a.code === selectedLedgerAcc);
    const accBadge = curAcc ? `${curAcc.code || curAcc.account_code || curAcc.id} - ${curAcc.account_name || curAcc.name || curAcc.id}` : (selectedLedgerAcc || '');
    return (
      <div className="lp-crm-portal-card rounded-[24px] border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#111C38]/90 shadow-xs overflow-hidden animate-fadeIn select-none">
        <div className="lp-crm-portal-header px-4 py-3 border-b border-slate-200 dark:border-slate-800 flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <span className="lp-mini-medallion w-6 h-6 rounded-full flex items-center justify-center shrink-0">
              <svg className="w-3 h-3" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 6.253v13m0-13C10.832 5.477 9.246 5 7.5 5S4.168 5.477 3 6.253v13C4.168 18.477 5.754 18 7.5 18s3.332.477 4.5 1.253m0-13C13.168 5.477 14.754 5 16.5 5c1.747 0 3.332.477 4.5 1.253v13C19.832 18.477 18.247 18 16.5 18c-1.746 0-3.332.477-4.5 1.253" /></svg>
            </span>
            <h3 className="font-extrabold text-xs text-slate-900 dark:text-slate-100">كشف حركة دفتر الأستاذ العام (General Ledger)</h3>
          </div>
          <span className="lp-crm-kpi-chip px-2.5 py-0.5 rounded-full bg-rose-50 text-rose-700 border-rose-200 dark:bg-pink-950/60 dark:text-pink-300 border dark:border-pink-800 text-[10.5px] font-bold font-mono">{accBadge}</span>
        </div>
        {isGLLoading && (
          <div className="p-2 bg-rose-50/70 dark:bg-pink-950/40 border-b border-rose-200 dark:border-pink-900/60 flex items-center justify-center gap-2 text-[11px] font-bold" style={{ color: 'var(--lp-ws-medallion-fg)' }}>
            <span className="w-3 h-3 border-2 border-current border-t-transparent rounded-full animate-spin" />
            <span>جاري جلب كشف دفتر الأستاذ العام...</span>
          </div>
        )}
        <div className="overflow-x-auto custom-scrollbar">
          {!isGLLoading && generalLedgerRows.length === 0 ? (
            <div className="text-center py-10 text-slate-500 dark:text-slate-400 text-xs font-bold">لا توجد حركات مسجلة لهذا الحساب خلال الفترة المحددة</div>
          ) : (
            <table className="w-full text-[11.5px] text-right border-collapse">
              <thead>
                <tr className="h-9 bg-slate-50/80 dark:bg-[#0F172A] text-slate-700 dark:text-slate-300 font-bold border-b border-slate-200 dark:border-slate-800">
                  <th className="px-3 py-2 text-center">التاريخ</th>
                  <th className="px-3 py-2 text-right">رقم القيد / المرجع</th>
                  <th className="px-3 py-2 text-right">البيان والتفاصيل</th>
                  <th className="px-3 py-2 text-left font-mono">مدين ({targetCode})</th>
                  <th className="px-3 py-2 text-left font-mono">دائن ({targetCode})</th>
                  <th className="px-3 py-2 text-left font-mono">الرصيد التراكمي</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200/70 dark:divide-slate-800/80 bg-white dark:bg-[#111C38]">
                {generalLedgerRows.map((row) => (
                  <tr key={row.id} className="h-8 hover:bg-fuchsia-50/40 dark:hover:bg-slate-800/40 transition-colors">
                    <td className="px-3 py-1.5 text-center font-mono text-slate-500 dark:text-slate-400 tabular-nums">{row.date}</td>
                    <td className="px-3 py-1.5 font-mono font-bold" style={{ color: 'var(--lp-ws-medallion-fg)' }}>{row.entry_no}</td>
                    <td className="px-3 py-1.5 text-slate-800 dark:text-slate-200 font-medium">{row.notes}</td>
                    <td dir="ltr" className="px-3 py-1.5 text-left font-mono font-bold text-sky-700 dark:text-sky-400 tabular-nums">{row.debit_target > 0 ? `${fmtMoney(row.debit_target)} ${targetCode}` : `0 ${targetCode}`}</td>
                    <td dir="ltr" className="px-3 py-1.5 text-left font-mono font-bold text-rose-700 dark:text-rose-400 tabular-nums">{row.credit_target > 0 ? `${fmtMoney(row.credit_target)} ${targetCode}` : `0 ${targetCode}`}</td>
                    <td dir="ltr" className="px-3 py-1.5 text-left font-mono font-extrabold text-slate-900 dark:text-white tabular-nums">{fmtMoney(row.running_target)} {reportCurrency}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>
    );
  }

  const kpiCard = 'lp-crm-kpi-card w-full text-right rounded-[20px] border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#111C38] px-3.5 py-2.5 min-h-[64px] transition-all flex items-center justify-between gap-2 min-w-0';
  const kpiIcon = 'lp-crm-kpi-icon w-8 h-8 rounded-full flex items-center justify-center shrink-0';

  return (
    <div className="space-y-2.5 animate-fadeIn select-none">
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5 shrink-0">
        <div className={kpiCard}>
          <div className="flex items-center gap-2 min-w-0"><span className={kpiIcon}><svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M3 10h18M7 15h1m4 0h1m-7 4h12a3 3 0 003-3V8a3 3 0 00-3-3H6a3 3 0 00-3 3v8a3 3 0 003 3z" /></svg></span><span className="text-xs font-bold text-slate-700 dark:text-slate-200 truncate">سيولة الخزائن والبنوك</span></div>
          <span dir="ltr" className="font-mono font-extrabold text-xs text-sky-700 dark:text-sky-400 tabular-nums shrink-0">{fmtMoney(cashBankReconciliation.reduce((s, c) => s + (c.closingLedgerTarget || 0), 0))} {reportCurrency}</span>
        </div>
        <div className={kpiCard}>
          <div className="flex items-center gap-2 min-w-0"><span className={kpiIcon}><svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M16 11V7a4 4 0 00-8 0v4M5 9h14l1 12H4L5 9z" /></svg></span><span className="text-xs font-bold text-slate-700 dark:text-slate-200 truncate">مستحقات الموردين</span></div>
          <span dir="ltr" className="font-mono font-extrabold text-xs tabular-nums shrink-0" style={{ color: 'var(--lp-ws-medallion-fg)' }}>{fmtMoney(statementData.reduce((s, i) => s + (statementType === 'supplier' ? (i.balanceDue || 0) : 0), 0))} {reportCurrency}</span>
        </div>
        <div className={kpiCard}>
          <div className="flex items-center gap-2 min-w-0"><span className={kpiIcon}><svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M17 20h5v-2a3 3 0 00-5.356-1.857M17 20H7m10 0v-2c0-.656-.126-1.283-.356-1.857M7 20H2v-2a3 3 0 015.356-1.857" /></svg></span><span className="text-xs font-bold text-slate-700 dark:text-slate-200 truncate">مستحقات العملاء</span></div>
          <span dir="ltr" className="font-mono font-extrabold text-xs tabular-nums shrink-0" style={{ color: 'var(--lp-ws-medallion-fg)' }}>{fmtMoney(statementData.reduce((s, i) => s + (statementType === 'customer' ? (i.balanceDue || 0) : 0), 0))} {reportCurrency}</span>
        </div>
        <div className={kpiCard}>
          <div className="flex items-center gap-2 min-w-0"><span className={kpiIcon}><svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" /></svg></span><span className="text-xs font-bold text-slate-700 dark:text-slate-200 truncate">حالة التسوية</span></div>
          <span className="lp-crm-kpi-chip text-[10px] font-bold bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-teal-500/10 dark:text-teal-400 px-2.5 py-0.5 rounded-full border dark:border-teal-800 shrink-0">{Object.keys(actualBalances).length > 0 ? `${Object.keys(actualBalances).length} خزائن مسواة` : 'جاهز للمطابقة'}</span>
        </div>
      </div>

      <div className="lp-crm-portal-card rounded-[24px] border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#111C38]/90 shadow-xs overflow-x-auto custom-scrollbar">
        {statementType === 'treasury' && (
          <table className="w-full text-[11.5px] text-right border-collapse">
            <thead>
              <tr className="h-9 bg-slate-50/80 dark:bg-[#0F172A] text-slate-700 dark:text-slate-300 font-bold border-b border-slate-200 dark:border-slate-800">
                <th className="px-3 py-2 text-center">الكود</th><th className="px-3 py-2 text-right">الخزينة / البنك</th><th className="px-3 py-2 text-center">العملة</th>
                <th className="px-3 py-2 text-left font-mono">السابق</th><th className="px-3 py-2 text-left font-mono">مقبوضات</th><th className="px-3 py-2 text-left font-mono">مدفوعات</th>
                <th className="px-3 py-2 text-left font-mono">الرصيد الدفتري</th><th className="px-3 py-2 text-center font-mono">الرصيد الفعلي</th><th className="px-3 py-2 text-center">المطابقة</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200/70 dark:divide-slate-800/80 bg-white dark:bg-[#111C38]">
              {cashBankReconciliation.map((acc) => {
                const act = actualBalances[acc.id], hasAct = act !== undefined && act !== '';
                const diff = hasAct ? ((parseFloat(act) || 0) - (parseFloat(acc.closingLedgerTarget) || 0)) : 0;
                return (
                  <tr key={acc.id} className="h-8 hover:bg-fuchsia-50/40 dark:hover:bg-slate-800/40 transition-colors">
                    <td className="px-3 py-1.5 text-center font-mono font-bold" style={{ color: 'var(--lp-ws-medallion-fg)' }}>{acc.code}</td>
                    <td className="px-3 py-1.5 font-bold text-slate-900 dark:text-white">{acc.name}</td>
                    <td className="px-3 py-1.5 text-center font-mono text-[11px]">{acc.nativeCurr} {acc.nativeCurr !== 'YER' && `(×${acc.rate})`}</td>
                    <td dir="ltr" className="px-3 py-1.5 text-left font-mono text-slate-500 whitespace-nowrap tabular-nums">{fmtMoney(acc.openingTarget)} {targetCode}</td>
                    <td dir="ltr" className="px-3 py-1.5 text-left font-mono font-bold text-sky-700 dark:text-sky-400 whitespace-nowrap tabular-nums">{fmtMoney(acc.debitTarget)} {targetCode}</td>
                    <td dir="ltr" className="px-3 py-1.5 text-left font-mono font-bold text-rose-700 dark:text-rose-400 whitespace-nowrap tabular-nums">{fmtMoney(acc.creditTarget)} {targetCode}</td>
                    <td dir="ltr" className="px-3 py-1.5 text-left font-mono font-extrabold text-slate-900 dark:text-white whitespace-nowrap tabular-nums">{fmtMoney(acc.closingLedgerTarget)} {targetCode}</td>
                    <td className="px-2 py-1.5 text-center"><input type="number" dir="ltr" value={actualBalances[acc.id] ?? ''} onChange={(e) => setActualBalances({ ...actualBalances, [acc.id]: e.target.value })} className="w-24 h-7 px-2 text-center font-mono font-bold text-[11px] bg-white dark:bg-[#0F172A] border border-slate-200 dark:border-slate-700 rounded-xl outline-none" /></td>
                    <td className="px-2.5 py-1.5 text-center whitespace-nowrap">
                      {!hasAct ? <span className="text-slate-400 text-[10.5px]">قيد المطابقة</span> : Math.abs(diff) < 0.01 ? <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-50 text-emerald-700 border border-emerald-200 dark:bg-emerald-500/10 dark:text-emerald-300 dark:border-emerald-800">مطابق</span> : diff < 0 ? <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-rose-50 text-rose-700 border border-rose-200 dark:bg-rose-500/10 dark:text-rose-300 dark:border-rose-800">عجز: {fmtMoney(Math.abs(diff))}</span> : <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-amber-50 text-amber-700 border border-amber-200 dark:bg-amber-500/10 dark:text-amber-300 dark:border-amber-800">زيادة: {fmtMoney(diff)}</span>}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}

        {statementType === 'supplier' && (
          <table className="w-full text-[11.5px] text-right border-collapse">
            <thead>
              <tr className="h-9 bg-slate-50/80 dark:bg-[#0F172A] text-slate-700 dark:text-slate-300 font-bold border-b border-slate-200 dark:border-slate-800">
                {['المورد', 'الهاتف', 'الفواتير', 'إجمالي المشتريات', 'مسدد نقداً', 'آجل', 'سندات صرف', 'إجمالي المسدد', 'المستحق', 'الحالة'].map((h, i) => <th key={h} className={`px-3 py-2 ${i === 0 ? 'text-right' : [1, 2, 9].includes(i) ? 'text-center' : 'text-left font-mono'}`}>{h}</th>)}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200/70 dark:divide-slate-800/80 bg-white dark:bg-[#111C38]">
              {statementData.length === 0 ? <tr><td colSpan="10" className="text-center py-8 text-slate-500">لا توجد حركات مسجلة للموردين</td></tr> : statementData.map((item) => (
                <tr key={item.id} className="h-8 hover:bg-fuchsia-50/40 dark:hover:bg-slate-800/40 transition-colors">
                  <td className="px-3 py-1.5 font-bold text-slate-900 dark:text-white">{item.name}</td>
                  <td className="px-3 py-1.5 text-center font-mono text-slate-500 tabular-nums">{item.phone || ''}</td>
                  <td className="px-3 py-1.5 text-center font-mono">{item.purchasesCount}</td>
                  <td dir="ltr" className="px-3 py-1.5 text-left font-mono font-bold whitespace-nowrap">{fmtMoney(item.totalPurchases)} {reportCurrency}</td>
                  <td dir="ltr" className="px-3 py-1.5 text-left font-mono text-sky-700 dark:text-sky-400 whitespace-nowrap">{fmtMoney(item.cashPurchases)} {reportCurrency}</td>
                  <td dir="ltr" className="px-3 py-1.5 text-left font-mono text-amber-700 dark:text-amber-400 whitespace-nowrap">{fmtMoney(item.creditPurchases)} {reportCurrency}</td>
                  <td dir="ltr" className="px-3 py-1.5 text-left font-mono whitespace-nowrap" style={{ color: 'var(--lp-ws-medallion-fg)' }}>{fmtMoney(item.vouchersPaid)} {reportCurrency}</td>
                  <td dir="ltr" className="px-3 py-1.5 text-left font-mono font-bold text-emerald-700 dark:text-emerald-400 whitespace-nowrap">{fmtMoney(item.totalPaid)} {reportCurrency}</td>
                  <td dir="ltr" className={`px-3 py-1.5 text-left font-mono font-bold whitespace-nowrap ${item.balanceDue > 0 ? 'text-rose-600 dark:text-rose-400' : 'text-emerald-700 dark:text-emerald-400'}`}>{fmtMoney(item.balanceDue)} {reportCurrency}</td>
                  <td className="px-3 py-1.5 text-center"><span className={`px-2 py-0.5 rounded-full text-[10px] font-bold border ${item.balanceDue <= 0.01 ? 'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-500/10 dark:text-emerald-300 dark:border-emerald-800' : 'bg-rose-50 text-rose-700 border-rose-200 dark:bg-rose-500/10 dark:text-rose-300 dark:border-rose-800'}`}>{item.balanceDue <= 0.01 ? 'خالص' : 'مستحق'}</span></td>
                </tr>
              ))}
            </tbody>
          </table>
        )}

        {statementType === 'customer' && (
          <table className="w-full text-[11.5px] text-right border-collapse">
            <thead>
              <tr className="h-9 bg-slate-50/80 dark:bg-[#0F172A] text-slate-700 dark:text-slate-300 font-bold border-b border-slate-200 dark:border-slate-800">
                {['العميل', 'الهاتف', 'الطلبات', 'إجمالي المبيعات', 'إجمالي المسدد', 'المستحق', 'الحالة'].map((h, i) => <th key={h} className={`px-3 py-2 ${i === 0 ? 'text-right' : [1, 2, 6].includes(i) ? 'text-center' : 'text-left font-mono'}`}>{h}</th>)}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200/70 dark:divide-slate-800/80 bg-white dark:bg-[#111C38]">
              {statementData.length === 0 ? <tr><td colSpan="7" className="text-center py-8 text-slate-500">لا توجد طلبات مسجلة للعملاء</td></tr> : statementData.map((item) => (
                <tr key={item.id} className="h-8 hover:bg-fuchsia-50/40 dark:hover:bg-slate-800/40 transition-colors">
                  <td className="px-3 py-1.5 font-bold text-slate-900 dark:text-white">{item.name}</td>
                  <td className="px-3 py-1.5 text-center font-mono text-slate-500">{item.phone || ''}</td>
                  <td className="px-3 py-1.5 text-center font-mono">{item.ordersCount}</td>
                  <td dir="ltr" className="px-3 py-1.5 text-left font-mono font-bold whitespace-nowrap">{fmtMoney(item.totalSales)} {reportCurrency}</td>
                  <td dir="ltr" className="px-3 py-1.5 text-left font-mono font-bold text-emerald-700 dark:text-emerald-400 whitespace-nowrap">{fmtMoney(item.totalPaid)} {reportCurrency}</td>
                  <td dir="ltr" className={`px-3 py-1.5 text-left font-mono font-bold whitespace-nowrap ${item.balanceDue > 0 ? 'text-rose-600 dark:text-rose-400' : 'text-emerald-700 dark:text-emerald-400'}`}>{fmtMoney(item.balanceDue)} {reportCurrency}</td>
                  <td className="px-3 py-1.5 text-center"><span className={`px-2 py-0.5 rounded-full text-[10px] font-bold border ${item.balanceDue <= 0.01 ? 'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-500/10 dark:text-emerald-300 dark:border-emerald-800' : 'bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-500/10 dark:text-amber-300 dark:border-amber-800'}`}>{item.balanceDue <= 0.01 ? 'خالصة' : 'مستحق'}</span></td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
export default FinancialStatementsView;
