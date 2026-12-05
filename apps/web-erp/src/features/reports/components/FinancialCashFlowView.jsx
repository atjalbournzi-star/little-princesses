import React from 'react';

export function FinancialCashFlowView({ cashFlowData = {}, reportCurrency = 'YER', fmtMoney = (n) => String(n), isCFLoading = false }) {
  const cf = cashFlowData || {};
  const kpiCard = 'lp-crm-kpi-card w-full text-right rounded-[20px] border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#111C38] px-3.5 py-2.5 min-h-[64px] flex items-center justify-between gap-2 min-w-0';

  const renderSection = (title, totalVal, rows = []) => (
    <div className="border border-slate-200/80 dark:border-slate-800 rounded-2xl overflow-hidden">
      <div className="bg-slate-50/90 dark:bg-slate-900/90 px-3.5 py-2 font-extrabold text-xs text-slate-800 dark:text-slate-200 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
        <span>{title}</span>
        <span dir="ltr" className={`font-mono tabular-nums ${Number(totalVal) >= 0 ? 'text-emerald-700 dark:text-emerald-400' : 'text-rose-600 dark:text-rose-400'}`}>
          {fmtMoney(totalVal)} {reportCurrency}
        </span>
      </div>
      {rows.length === 0 ? (
        <div className="px-4 py-4 text-center text-[11px] text-slate-400 bg-white dark:bg-[#111C38]/90">لا توجد حركات نقدية ضمن هذا التصنيف خلال الفترة المحددة</div>
      ) : (
        <table className="w-full text-[11.5px]">
          <tbody className="divide-y divide-slate-200/70 dark:divide-slate-800/60 bg-white dark:bg-[#111C38]/90">
            {rows.map((r, i) => (
              <tr key={`${r.entry_no}-${i}`} className="h-8 hover:bg-fuchsia-50/40 dark:hover:bg-slate-800/40 transition-colors">
                <td className="px-3 py-1.5 font-mono text-[11px] text-slate-500 w-24">{r.date}</td>
                <td className="px-3 py-1.5 font-mono font-bold text-[11px] w-28" style={{ color: 'var(--lp-ws-medallion-fg)' }}>{r.entry_no}</td>
                <td className="px-3 py-1.5 font-medium text-slate-800 dark:text-slate-200">{r.description}</td>
                <td dir="ltr" className={`px-3 py-1.5 text-left font-mono font-bold tabular-nums w-36 ${Number(r.amount) >= 0 ? 'text-emerald-700 dark:text-emerald-400' : 'text-rose-600 dark:text-rose-400'}`}>
                  {Number(r.amount) >= 0 ? '+' : ''}{fmtMoney(r.amount)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );

  return (
    <div className="space-y-2.5 animate-fadeIn select-none" dir="rtl">
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5">
        <div className={kpiCard}>
          <span className="text-xs font-bold text-slate-700 dark:text-slate-200">نقدية أول المدة</span>
          <span dir="ltr" className="font-mono font-extrabold text-sm text-slate-900 dark:text-white">{fmtMoney(cf.openingCash || 0)} <span className="text-[10px] text-slate-400 font-sans">{reportCurrency}</span></span>
        </div>
        <div className={kpiCard}>
          <span className="text-xs font-bold text-slate-700 dark:text-slate-200">التدفقات التشغيلية</span>
          <span dir="ltr" className={`font-mono font-extrabold text-sm ${(cf.netOperatingCash || 0) >= 0 ? 'text-emerald-700 dark:text-emerald-400' : 'text-rose-600'}`}>{fmtMoney(cf.netOperatingCash || 0)}</span>
        </div>
        <div className={kpiCard}>
          <span className="text-xs font-bold text-slate-700 dark:text-slate-200">الاستثمارية والتمويلية</span>
          <span dir="ltr" className="font-mono font-extrabold text-sm text-sky-700 dark:text-sky-400">{fmtMoney((cf.netInvestingCash || 0) + (cf.netFinancingCash || 0))}</span>
        </div>
        <div className={kpiCard}>
          <div className="flex items-center gap-1.5">
            <span className="text-xs font-bold text-slate-700 dark:text-slate-200">نقدية آخر المدة</span>
            <span className={`px-2 py-0.5 rounded-full text-[9.5px] font-bold border ${cf.isReconciled !== false ? 'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/50 dark:text-emerald-300 dark:border-emerald-800' : 'bg-rose-50 text-rose-700 border-rose-200'}`}>
              {cf.isReconciled !== false ? 'مطابق للميزانية' : `فارق ${fmtMoney(cf.diff || 0)}`}
            </span>
          </div>
          <span dir="ltr" className="font-mono font-extrabold text-sm text-slate-900 dark:text-white">{fmtMoney(cf.closingCash || 0)}</span>
        </div>
      </div>

      <div className="lp-crm-portal-card rounded-[24px] border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#111C38]/90 shadow-xs overflow-hidden">
        <div className="lp-crm-portal-header px-4 py-3 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between gap-2">
          <h3 className="font-extrabold text-xs text-slate-900 dark:text-slate-100">قائمة التدفقات النقدية بالطريقة المباشرة (IAS 7 Cash Flow Statement)</h3>
          <span className="text-[10.5px] font-mono text-slate-500">التحويلات الداخلية المستبعدة: {cf.internalTransfersCount || 0}</span>
        </div>

        {isCFLoading ? (
          <div className="p-8 text-center text-xs font-bold text-slate-500">جاري احتساب قائمة التدفقات النقدية من القيود المرحلة...</div>
        ) : (
          <div className="p-3.5 space-y-3">
            {renderSection('1. التدفقات النقدية من الأنشطة التشغيلية (Operating Activities)', cf.netOperatingCash || 0, cf.operatingActivities)}
            {renderSection('2. التدفقات النقدية من الأنشطة الاستثمارية (Investing Activities  الأصول الثابتة)', cf.netInvestingCash || 0, cf.investingActivities)}
            {renderSection('3. التدفقات النقدية من الأنشطة التمويلية (Financing Activities  رأس المال والملكية)', cf.netFinancingCash || 0, cf.financingActivities)}
          </div>
        )}

        <div className="lp-crm-portal-footer px-4 py-3 border-t border-slate-200 dark:border-slate-800 flex flex-wrap items-center justify-between gap-2 text-xs font-extrabold">
          <span>صافي التغير في النقدية: <span dir="ltr" className="font-mono mx-1">{fmtMoney(cf.netCashFlow || 0)} {reportCurrency}</span></span>
          <span>نقدية آخر المدة ({fmtMoney(cf.closingCash || 0)}) = نقدية الميزانية ({fmtMoney(cf.balanceSheetCash || 0)})</span>
        </div>
      </div>
    </div>
  );
}
export default FinancialCashFlowView;
