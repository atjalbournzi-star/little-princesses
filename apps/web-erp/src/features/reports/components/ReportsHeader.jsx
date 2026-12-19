import React from 'react';

export function ReportsHeader({ activeTab, setActiveTab, handleExportExcel, handlePrint, canAccessBi = false }) {
  const tabs = [
    { id: 'financial', label: 'المالية والمحاسبية' },
    { id: 'orders', label: 'المبيعات والطلبات' },
    { id: 'production', label: 'إنتاجية المعمل' },
    { id: 'inventory', label: 'حركة المخزون' },
    { id: 'profitability', label: 'ربحية التشغيل والتفصيل' },
    ...(canAccessBi ? [{ id: 'bi_executive', label: 'ذكاء الأعمال التنفيذي (BI)' }] : []),
  ];
  const secBtn = 'lp-crm-btn-secondary no-lift h-8 px-3 text-[11px] font-bold bg-white dark:bg-slate-900 text-slate-700 dark:text-slate-200 border border-slate-200 dark:border-slate-700 rounded-full flex items-center gap-1.5 cursor-pointer transition';

  return (
    <div className="print-hidden shrink-0 select-none" dir="rtl">
      <div className="lp-crm-portal-card min-h-[48px] py-2 px-4 bg-white dark:bg-[#111C38] border border-slate-200 dark:border-slate-800 rounded-[20px] flex flex-wrap lg:flex-nowrap items-center justify-between gap-2.5">
        <div className="flex items-center gap-2.5 min-w-0">
          <div className="text-[13px] font-extrabold text-slate-900 dark:text-slate-100 flex items-center gap-2.5 min-w-0">
            <span className="lp-mini-medallion w-8 h-8 rounded-full shrink-0 flex items-center justify-center">
              <svg className="w-4 h-4 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z" />
              </svg>
            </span>
            <span className="truncate">التقارير المالية والتشغيلية</span>
          </div>
        </div>

        <div className="flex items-center gap-1 bg-slate-100 dark:bg-slate-800/90 p-1 rounded-full border border-slate-200 dark:border-slate-700 overflow-x-auto no-scrollbar max-w-full">
          {tabs.map((tab) => {
            const isActive = activeTab === tab.id;
            return (
              <button
                key={tab.id} type="button" onClick={() => setActiveTab(tab.id)}
                className={`h-7 px-3 text-[11px] font-bold rounded-full flex items-center gap-1.5 transition cursor-pointer whitespace-nowrap border ${
                  isActive
                    ? 'lp-brand-active bg-rose-50 text-rose-800 border-rose-200 dark:bg-pink-950/60 dark:text-pink-200 dark:border-pink-800/70 shadow-2xs'
                    : 'border-transparent text-slate-700 dark:text-slate-300 hover:bg-white dark:hover:bg-slate-700/70'
                }`}
              >
                <span>{tab.label}</span>
              </button>
            );
          })}
        </div>

        <div className="flex items-center gap-1.5 shrink-0">
          <button type="button" onClick={handleExportExcel} title="تصدير التقرير إلى Excel" className={secBtn}>
            <svg className="w-3.5 h-3.5 text-emerald-600 dark:text-emerald-400" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M12 10v6m0 0l-3-3m3 3l3-3m2 8H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" /></svg>
            <span className="hidden sm:inline">Excel</span>
          </button>
          <button type="button" onClick={handlePrint} title="طباعة التقرير أو حفظه PDF" className={secBtn}>
            <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M17 17h2a2 2 0 002-2v-4a2 2 0 00-2-2H5a2 2 0 00-2 2v4a2 2 0 002 2h2m2 4h6a2 2 0 002-2v-4a2 2 0 00-2-2H9a2 2 0 00-2 2v4a2 2 0 002 2zm8-12V5a2 2 0 00-2-2H9a2 2 0 00-2 2v4h10z" /></svg>
            <span className="hidden sm:inline">طباعة</span>
          </button>
        </div>
      </div>
    </div>
  );
}
export default ReportsHeader;
