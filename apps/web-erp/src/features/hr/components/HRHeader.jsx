import React from 'react';
import KpiCard from '../../../components/ui/KpiCard';

export function HRHeader({
  activeTab, setActiveTab,
  employees = [], payroll = [], currentPayroll = null,
  advances = [], commissions = [], tailorSummaries = [],
  currencyDisplay = 'YER',
}) {
  const activeStaffCount = employees.filter((e) => e.status === 'نشط' || e.status === 'active').length;

  const unliquidatedPiecesSum = tailorSummaries.length > 0
    ? tailorSummaries.reduce((sum, t) => sum + (parseFloat(t.unpaid_total_amount) || 0), 0)
    : commissions.filter((c) => (c.status === 'Approved' || c.status === 'معتمد') && !c.paid_at && c.status !== 'Paid')
                 .reduce((sum, c) => sum + (parseFloat(c.wage_amount) || 0), 0);
  const unliquidatedPiecesCount = tailorSummaries.length > 0
    ? tailorSummaries.reduce((sum, t) => sum + (parseInt(t.unpaid_pieces_count) || 0), 0)
    : commissions.filter((c) => (c.status === 'Approved' || c.status === 'معتمد') && !c.paid_at && c.status !== 'Paid')
                 .reduce((sum, c) => sum + (parseInt(c.pieces_count) || 1), 0);

  const openAdvances = advances.filter((a) => !a.is_settled && a.status !== 'Settled' && !a.reversal_entry_id);
  const openAdvancesSum = openAdvances.reduce((sum, a) => sum + (parseFloat(a.remaining_amount ?? a.amount) || 0), 0);

  const payrollRecords = currentPayroll?.records || payroll;
  const pendingPayrollRecords = payrollRecords.filter((p) => !p.status?.includes('تم الصرف') && p.status !== 'Paid');
  const netPayablePayrollSum = pendingPayrollRecords.reduce((sum, p) => sum + (parseFloat(p.netSalary ?? p.net_amount ?? p.totalDue) || 0), 0);

  const tabs = [
    { key: 'employees', label: 'سجل الموظفين', count: employees.length },
    { key: 'commissions', label: 'أجور وإنتاج القطع', count: unliquidatedPiecesCount },
    { key: 'advances', label: 'السلف والعهد النقدية', count: openAdvances.length },
    { key: 'payroll', label: 'مسير الرواتب المدمج', count: pendingPayrollRecords.length },
    { key: 'accruals', label: 'المخصصات والتصفية (IAS 19)', count: 0 },
  ];


  return (
    <div className="shrink-0 space-y-2.5 select-none" dir="rtl">
      <div className="lp-crm-portal-card min-h-[48px] py-2 px-4 bg-white dark:bg-[#111C38] border border-slate-200 dark:border-slate-800 rounded-[20px] flex flex-wrap lg:flex-nowrap items-center justify-between gap-2.5">
        <div className="flex items-center gap-2.5 min-w-0">
          <div className="text-[13px] font-extrabold text-slate-900 dark:text-slate-100 flex items-center gap-2.5 min-w-0">
            <span className="lp-mini-medallion w-8 h-8 rounded-full shrink-0 flex items-center justify-center">
              <svg className="w-4 h-4 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M17 20h5v-2a3 3 0 00-5.356-1.857M17 20H7m10 0v-2c0-.656-.126-1.283-.356-1.857M7 20H2v-2a3 3 0 015.356-1.857M7 20v-2c0-.656.126-1.283.356-1.857m0 0a5.002 5.002 0 019.288 0M15 7a3 3 0 11-6 0 3 3 0 016 0z" />
              </svg>
            </span>
            <span className="truncate">الموارد البشرية والرواتب</span>
          </div>
          <span className="lp-crm-kpi-chip text-[10.5px] bg-rose-50 text-rose-700 border-rose-200 dark:bg-pink-950/70 dark:text-pink-300 font-bold px-2.5 py-0.5 rounded-full border dark:border-pink-800/60 font-mono tabular-nums shrink-0">
            {employees.length.toLocaleString('en-US')} موظف
          </span>
        </div>

        <div className="flex items-center gap-1 bg-slate-100 dark:bg-slate-800/90 p-1 rounded-full border border-slate-200 dark:border-slate-700 overflow-x-auto custom-scrollbar max-w-full">
          {tabs.map((tab) => {
            const isActive = activeTab === tab.key;
            return (
              <button
                key={tab.key} type="button" onClick={() => setActiveTab(tab.key)}
                className={`h-7 px-3 text-[11px] font-bold rounded-full flex items-center gap-1.5 transition cursor-pointer shrink-0 border ${
                  isActive
                    ? 'lp-brand-active bg-rose-50 text-rose-800 border-rose-200 dark:bg-pink-600 dark:text-white dark:border-pink-500 shadow-2xs'
                    : 'border-transparent text-slate-700 dark:text-slate-300 hover:bg-white dark:hover:bg-slate-700/70'
                }`}
              >
                <span>{tab.label}</span>
                {tab.count > 0 && (
                  <span className={`text-[9.5px] px-1.5 py-0.2 rounded-full font-mono tabular-nums ${isActive ? 'bg-white text-fuchsia-800 dark:bg-white/20 dark:text-white' : 'bg-slate-200 dark:bg-slate-700 text-slate-700 dark:text-slate-200'}`}>
                    {tab.count}
                  </span>
                )}
              </button>
            );
          })}
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5 shrink-0">
        <KpiCard
          onClick={() => setActiveTab('employees')}
          active={activeTab === 'employees'}
          label="الكادر النشط"
          value={activeStaffCount}
          chip={`${employees.length} مسجل`}
          chipClassName="font-mono"
          icon={<svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M12 4.354a4 4 0 110 5.292M15 21H3v-1a6 6 0 0112 0v1zm0 0h6v-1a6 6 0 00-9-5.197" /></svg>}
        />
        <KpiCard
          onClick={() => setActiveTab('commissions')}
          active={activeTab === 'commissions'}
          label="أجور القطع"
          ltr
          tone="custom"
          valueClassName="lp-crm-kpi-value text-slate-900 dark:text-pink-400"
          value={unliquidatedPiecesSum.toLocaleString('en-US')}
          chip={`${unliquidatedPiecesCount} قطعة`}
          chipClassName="font-mono"
          icon={<svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M14.121 14.121L19 19m-7-7l7-7m-7 7l-2.879 2.879M12 12L9.121 9.121m0 5.758a3 3 0 10-4.243 4.243 3 3 0 004.243-4.243zm0-5.758a3 3 0 10-4.243-4.243 3 3 0 004.243 4.243z" /></svg>}
        />
        <KpiCard
          onClick={() => setActiveTab('advances')}
          active={activeTab === 'advances'}
          label="السلف القائمة"
          ltr
          tone="custom"
          valueClassName="lp-crm-kpi-value text-slate-900 dark:text-amber-400"
          value={openAdvancesSum.toLocaleString('en-US')}
          chip={`${openAdvances.length} سلفة`}
          chipClassName="font-mono"
          icon={<svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M17 9V7a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2m2 4h10a2 2 0 002-2v-6a2 2 0 00-2-2H9a2 2 0 00-2 2v6a2 2 0 002 2z" /></svg>}
        />
        <KpiCard
          onClick={() => setActiveTab('payroll')}
          active={activeTab === 'payroll'}
          label="صافي المسير"
          ltr
          tone="custom"
          valueClassName="lp-crm-kpi-value text-slate-900 dark:text-emerald-400"
          value={netPayablePayrollSum.toLocaleString('en-US')}
          chip={currencyDisplay}
          chipClassName="font-mono"
          icon={<svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" /></svg>}
        />
      </div>
    </div>
  );
}
export const HRStatsHeader = HRHeader;
export default HRHeader;
