import React from 'react';
import KpiCard from '../../../components/ui/KpiCard';
import DataTable from '../../../components/ui/DataTable';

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
          <DataTable
            rows={generalLedgerRows}
            rowKey="id"
            isLoading={isGLLoading}
            emptyMode="block"
            emptyMessage="لا توجد حركات مسجلة لهذا الحساب خلال الفترة المحددة"
            columns={[
              { key: 'date', header: 'التاريخ', align: 'center', mono: true, tabular: true, cellClassName: 'text-slate-500 dark:text-slate-400' },
              { key: 'entry_no', header: 'رقم القيد / المرجع', align: 'right', mono: true, cellClassName: 'font-bold', cellStyle: { color: 'var(--lp-ws-medallion-fg)' } },
              { key: 'notes', header: 'البيان والتفاصيل', align: 'right', cellClassName: 'text-slate-800 dark:text-slate-200 font-medium' },
              { key: 'debit', header: `مدين (${targetCode})`, numeric: true, cellClassName: 'font-bold text-sky-700 dark:text-sky-400', render: (row) => (row.debit_target > 0 ? `${fmtMoney(row.debit_target)} ${targetCode}` : `0 ${targetCode}`) },
              { key: 'credit', header: `دائن (${targetCode})`, numeric: true, cellClassName: 'font-bold text-rose-700 dark:text-rose-400', render: (row) => (row.credit_target > 0 ? `${fmtMoney(row.credit_target)} ${targetCode}` : `0 ${targetCode}`) },
              { key: 'running', header: 'الرصيد التراكمي', numeric: true, cellClassName: 'font-extrabold text-slate-900 dark:text-white', render: (row) => `${fmtMoney(row.running_target)} ${reportCurrency}` },
            ]}
          />
        </div>
      </div>
    );
  }


  return (
    <div className="space-y-2.5 animate-fadeIn select-none">
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5 shrink-0">
        <KpiCard label="سيولة الخزائن والبنوك" ltr tone="sky" valueClassName="text-xs" value={`${fmtMoney(cashBankReconciliation.reduce((s, c) => s + (c.closingLedgerTarget || 0), 0))} ${reportCurrency}`} icon={<svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M3 10h18M7 15h1m4 0h1m-7 4h12a3 3 0 003-3V8a3 3 0 00-3-3H6a3 3 0 00-3 3v8a3 3 0 003 3z" /></svg>} />
        <KpiCard label="مستحقات الموردين" ltr tone="medallion" valueClassName="text-xs" value={`${fmtMoney(statementData.reduce((s, i) => s + (statementType === 'supplier' ? (i.balanceDue || 0) : 0), 0))} ${reportCurrency}`} icon={<svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M16 11V7a4 4 0 00-8 0v4M5 9h14l1 12H4L5 9z" /></svg>} />
        <KpiCard label="مستحقات العملاء" ltr tone="medallion" valueClassName="text-xs" value={`${fmtMoney(statementData.reduce((s, i) => s + (statementType === 'customer' ? (i.balanceDue || 0) : 0), 0))} ${reportCurrency}`} icon={<svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M17 20h5v-2a3 3 0 00-5.356-1.857M17 20H7m10 0v-2c0-.656-.126-1.283-.356-1.857M7 20H2v-2a3 3 0 015.356-1.857" /></svg>} />
        <KpiCard label="حالة التسوية" icon={<svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" /></svg>}>
          <span className="lp-crm-kpi-chip text-[10px] font-bold bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-teal-500/10 dark:text-teal-400 px-2.5 py-0.5 rounded-full border dark:border-teal-800 shrink-0">{Object.keys(actualBalances).length > 0 ? `${Object.keys(actualBalances).length} خزائن مسواة` : 'جاهز للمطابقة'}</span>
        </KpiCard>
      </div>

      <div className="lp-crm-portal-card rounded-[24px] border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#111C38]/90 shadow-xs overflow-x-auto custom-scrollbar">
        {statementType === 'treasury' && (
          <DataTable
            rows={cashBankReconciliation}
            rowKey="id"
            columns={[
              { key: 'code', header: 'الكود', align: 'center', mono: true, cellClassName: 'font-bold', cellStyle: { color: 'var(--lp-ws-medallion-fg)' } },
              { key: 'name', header: 'الخزينة / البنك', align: 'right', cellClassName: 'font-bold text-slate-900 dark:text-white' },
              { key: 'nativeCurr', header: 'العملة', align: 'center', mono: true, cellClassName: 'text-[11px]', render: (acc) => `${acc.nativeCurr}${acc.nativeCurr !== 'YER' ? ` (×${acc.rate})` : ''}` },
              { key: 'opening', header: 'السابق', numeric: true, nowrap: true, cellClassName: 'text-slate-500', render: (acc) => `${fmtMoney(acc.openingTarget)} ${targetCode}` },
              { key: 'debit', header: 'مقبوضات', numeric: true, nowrap: true, cellClassName: 'font-bold text-sky-700 dark:text-sky-400', render: (acc) => `${fmtMoney(acc.debitTarget)} ${targetCode}` },
              { key: 'credit', header: 'مدفوعات', numeric: true, nowrap: true, cellClassName: 'font-bold text-rose-700 dark:text-rose-400', render: (acc) => `${fmtMoney(acc.creditTarget)} ${targetCode}` },
              { key: 'closing', header: 'الرصيد الدفتري', numeric: true, nowrap: true, cellClassName: 'font-extrabold text-slate-900 dark:text-white', render: (acc) => `${fmtMoney(acc.closingLedgerTarget)} ${targetCode}` },
              { key: 'actual', header: 'الرصيد الفعلي', align: 'center', mono: true, cellClassName: 'px-2', render: (acc) => <input type="number" dir="ltr" value={actualBalances[acc.id] ?? ''} onChange={(e) => setActualBalances({ ...actualBalances, [acc.id]: e.target.value })} className="w-24 h-7 px-2 text-center font-mono font-bold text-[11px] bg-white dark:bg-[#0F172A] border border-slate-200 dark:border-slate-700 rounded-xl outline-none" /> },
              { key: 'match', header: 'المطابقة', align: 'center', nowrap: true, cellClassName: 'px-2.5', render: (acc) => { const act = actualBalances[acc.id], hasAct = act !== undefined && act !== '', diff = hasAct ? ((parseFloat(act) || 0) - (parseFloat(acc.closingLedgerTarget) || 0)) : 0; return !hasAct ? <span className="text-slate-400 text-[10.5px]">قيد المطابقة</span> : Math.abs(diff) < 0.01 ? <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-50 text-emerald-700 border border-emerald-200 dark:bg-emerald-500/10 dark:text-emerald-300 dark:border-emerald-800">مطابق</span> : diff < 0 ? <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-rose-50 text-rose-700 border border-rose-200 dark:bg-rose-500/10 dark:text-rose-300 dark:border-rose-800">عجز: {fmtMoney(Math.abs(diff))}</span> : <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-amber-50 text-amber-700 border border-amber-200 dark:bg-amber-500/10 dark:text-amber-300 dark:border-amber-800">زيادة: {fmtMoney(diff)}</span>; } },
            ]}
          />
        )}

        {statementType === 'supplier' && (
          <DataTable
            rows={statementData}
            rowKey="id"
            emptyMessage="لا توجد حركات مسجلة للموردين"
            columns={[
              { key: 'name', header: 'المورد', align: 'right', cellClassName: 'font-bold text-slate-900 dark:text-white' },
              { key: 'phone', header: 'الهاتف', align: 'center', mono: true, tabular: true, cellClassName: 'text-slate-500', render: (i) => i.phone || '' },
              { key: 'purchasesCount', header: 'الفواتير', align: 'center', mono: true },
              { key: 'totalPurchases', header: 'إجمالي المشتريات', numeric: true, nowrap: true, cellClassName: 'font-bold', render: (i) => `${fmtMoney(i.totalPurchases)} ${reportCurrency}` },
              { key: 'cashPurchases', header: 'مسدد نقداً', numeric: true, nowrap: true, cellClassName: 'text-sky-700 dark:text-sky-400', render: (i) => `${fmtMoney(i.cashPurchases)} ${reportCurrency}` },
              { key: 'creditPurchases', header: 'آجل', numeric: true, nowrap: true, cellClassName: 'text-amber-700 dark:text-amber-400', render: (i) => `${fmtMoney(i.creditPurchases)} ${reportCurrency}` },
              { key: 'vouchersPaid', header: 'سندات صرف', numeric: true, nowrap: true, cellStyle: { color: 'var(--lp-ws-medallion-fg)' }, render: (i) => `${fmtMoney(i.vouchersPaid)} ${reportCurrency}` },
              { key: 'totalPaid', header: 'إجمالي المسدد', numeric: true, nowrap: true, cellClassName: 'font-bold text-emerald-700 dark:text-emerald-400', render: (i) => `${fmtMoney(i.totalPaid)} ${reportCurrency}` },
              { key: 'balanceDue', header: 'المستحق', numeric: true, nowrap: true, cellClassName: (i) => `font-bold ${i.balanceDue > 0 ? 'text-rose-600 dark:text-rose-400' : 'text-emerald-700 dark:text-emerald-400'}`, render: (i) => `${fmtMoney(i.balanceDue)} ${reportCurrency}` },
              { key: 'status', header: 'الحالة', align: 'center', render: (i) => <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold border ${i.balanceDue <= 0.01 ? 'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-500/10 dark:text-emerald-300 dark:border-emerald-800' : 'bg-rose-50 text-rose-700 border-rose-200 dark:bg-rose-500/10 dark:text-rose-300 dark:border-rose-800'}`}>{i.balanceDue <= 0.01 ? 'خالص' : 'مستحق'}</span> },
            ]}
          />
        )}

        {statementType === 'customer' && (
          <DataTable
            rows={statementData}
            rowKey="id"
            emptyMessage="لا توجد طلبات مسجلة للعملاء"
            columns={[
              { key: 'name', header: 'العميل', align: 'right', cellClassName: 'font-bold text-slate-900 dark:text-white' },
              { key: 'phone', header: 'الهاتف', align: 'center', mono: true, cellClassName: 'text-slate-500', render: (i) => i.phone || '' },
              { key: 'ordersCount', header: 'الطلبات', align: 'center', mono: true },
              { key: 'totalSales', header: 'إجمالي المبيعات', numeric: true, nowrap: true, cellClassName: 'font-bold', render: (i) => `${fmtMoney(i.totalSales)} ${reportCurrency}` },
              { key: 'totalPaid', header: 'إجمالي المسدد', numeric: true, nowrap: true, cellClassName: 'font-bold text-emerald-700 dark:text-emerald-400', render: (i) => `${fmtMoney(i.totalPaid)} ${reportCurrency}` },
              { key: 'balanceDue', header: 'المستحق', numeric: true, nowrap: true, cellClassName: (i) => `font-bold ${i.balanceDue > 0 ? 'text-rose-600 dark:text-rose-400' : 'text-emerald-700 dark:text-emerald-400'}`, render: (i) => `${fmtMoney(i.balanceDue)} ${reportCurrency}` },
              { key: 'status', header: 'الحالة', align: 'center', render: (i) => <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold border ${i.balanceDue <= 0.01 ? 'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-500/10 dark:text-emerald-300 dark:border-emerald-800' : 'bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-500/10 dark:text-amber-300 dark:border-amber-800'}`}>{i.balanceDue <= 0.01 ? 'خالصة' : 'مستحق'}</span> },
            ]}
          />
        )}
      </div>
    </div>
  );
}
export default FinancialStatementsView;
