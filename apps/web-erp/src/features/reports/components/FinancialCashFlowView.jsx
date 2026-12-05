import React from 'react';
import KpiCard from '../../../components/ui/KpiCard';
import DataTable from '../../../components/ui/DataTable';

export function FinancialCashFlowView({ cashFlowData = {}, reportCurrency = 'YER', fmtMoney = (n) => String(n), isCFLoading = false }) {
  const cf = cashFlowData || {};

  const renderSection = (title, totalVal, rows = []) => (
    <div className="border border-slate-200/80 dark:border-slate-800 rounded-2xl overflow-hidden">
      <div className="bg-slate-50/90 dark:bg-slate-900/90 px-3.5 py-2 font-extrabold text-xs text-slate-800 dark:text-slate-200 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
        <span>{title}</span>
        <span dir="ltr" className={`font-mono tabular-nums ${Number(totalVal) >= 0 ? 'text-emerald-700 dark:text-emerald-400' : 'text-rose-600 dark:text-rose-400'}`}>
          {fmtMoney(totalVal)} {reportCurrency}
        </span>
      </div>
      <DataTable
        hideHeader
        rows={rows}
        rowKey={(r, i) => `${r.entry_no}-${i}`}
        emptyMode="block"
        emptyMessage="لا توجد حركات نقدية ضمن هذا التصنيف خلال الفترة المحددة"
        emptyClassName="px-4 py-4 text-center text-[11px] text-slate-400 bg-white dark:bg-[#111C38]/90"
        tbodyClassName="divide-y divide-slate-200/70 dark:divide-slate-800/60 bg-white dark:bg-[#111C38]/90"
        columns={[
          { key: 'date', mono: true, cellClassName: 'text-[11px] text-slate-500 w-24' },
          { key: 'entry_no', mono: true, cellClassName: 'font-bold text-[11px] w-28', cellStyle: { color: 'var(--lp-ws-medallion-fg)' } },
          { key: 'description', cellClassName: 'font-medium text-slate-800 dark:text-slate-200' },
          { key: 'amount', numeric: true, cellClassName: (r) => `font-bold w-36 ${Number(r.amount) >= 0 ? 'text-emerald-700 dark:text-emerald-400' : 'text-rose-600 dark:text-rose-400'}`, render: (r) => `${Number(r.amount) >= 0 ? '+' : ''}${fmtMoney(r.amount)}` },
        ]}
      />
    </div>
  );

  return (
    <div className="space-y-2.5 animate-fadeIn select-none" dir="rtl">
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5">
        <KpiCard label="نقدية أول المدة" ltr value={fmtMoney(cf.openingCash || 0)} unit={reportCurrency} />
        <KpiCard label="التدفقات التشغيلية" ltr tone={(cf.netOperatingCash || 0) >= 0 ? 'emerald' : 'rose'} value={fmtMoney(cf.netOperatingCash || 0)} />
        <KpiCard label="الاستثمارية والتمويلية" ltr tone="sky" value={fmtMoney((cf.netInvestingCash || 0) + (cf.netFinancingCash || 0))} />
        <KpiCard
          label="نقدية آخر المدة"
          ltr
          value={fmtMoney(cf.closingCash || 0)}
          badge={
            <span className={`px-2 py-0.5 rounded-full text-[9.5px] font-bold border shrink-0 ${cf.isReconciled !== false ? 'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/50 dark:text-emerald-300 dark:border-emerald-800' : 'bg-rose-50 text-rose-700 border-rose-200'}`}>
              {cf.isReconciled !== false ? 'مطابق للميزانية' : `فارق ${fmtMoney(cf.diff || 0)}`}
            </span>
          }
        />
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
