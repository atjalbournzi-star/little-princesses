import React from 'react';
import KpiCard from '../../../components/ui/KpiCard';
import DataTable from '../../../components/ui/DataTable';

// src/features/reports/components/OrdersReportView.jsx

export function OrdersReportView({ dailySalesData, modelProfitabilityData, reportCurrency, fmtMoney }) {
  return (
    <div className="space-y-2.5 animate-fadeIn select-none">
      {/* بطاقات المؤشرات المالية لحركة المبيعات والتحصيل */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5 shrink-0">
        <KpiCard variant="compact" label="إجمالي المبيعات" value={fmtMoney(dailySalesData.totalSales)} unit={reportCurrency} />
        <KpiCard
          variant="compact"
          label="التحصيل النقدي"
          badge={
            <span className="text-[9.5px] font-bold px-1.5 py-0.2 rounded bg-emerald-500/10 text-emerald-600 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800 font-mono">
              {dailySalesData.overallCollectionRate.toFixed(1)}%
            </span>
          }
          value={fmtMoney(dailySalesData.totalCash)}
          unit={reportCurrency}
        />
        <KpiCard
          variant="compact"
          label="الذمم والآجل"
          badge={
            <span className="text-[9.5px] font-bold px-1.5 py-0.2 rounded bg-amber-500/10 text-amber-600 dark:text-amber-300 border border-amber-200 dark:border-amber-800 font-mono">
              {dailySalesData.creditRate.toFixed(1)}%
            </span>
          }
          value={fmtMoney(dailySalesData.totalCredit)}
          unit={reportCurrency}
        />
        <KpiCard variant="compact" label="متوسط التحصيل اليومي" value={fmtMoney(dailySalesData.days.length > 0 ? (dailySalesData.totalSales / dailySalesData.days.length) : 0)} unit={reportCurrency} />
      </div>

      {/* جدول حركة المبيعات والتحصيل اليومي */}
      <div className="lp-crm-portal-card rounded-[24px] border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#111C38]/90 overflow-hidden shadow-xs">
        <div className="lp-crm-portal-header px-4 py-2.5 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
          <h3 className="text-[11px] font-bold text-slate-800 dark:text-slate-200 flex items-center gap-1.5">
            <svg className="w-3.5 h-3.5 text-pink-500 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M8 7V3m8 4V3m-9 8h10M5 21h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v12a2 2 0 002 2z" /></svg>
            <span>جدول حركة المبيعات والتحصيل اليومي (Daily Sales & Collections Ledger)</span>
          </h3>
          <span className="lp-crm-kpi-chip text-[10px] font-mono font-bold bg-rose-50 text-rose-700 border-rose-200 dark:text-pink-300 dark:bg-pink-500/10 px-2.5 py-0.5 rounded-full border dark:border-pink-700/60 shrink-0">
            {dailySalesData.days.length} يوم مسجل
          </span>
        </div>

        <div className="overflow-x-auto custom-scrollbar">
          <DataTable
            variant="compact"
            rows={dailySalesData.days}
            rowKey={(_, idx) => idx}
            emptyMessage="لا توجد حركة مبيعات مسجلة في هذه الفترة🌸"
            emptyClassName="p-5 text-center text-slate-500 dark:text-slate-400 font-medium"
            columns={[
              { key: 'date', header: 'التاريخ', mono: true, tabular: true, cellClassName: 'text-[11px] text-slate-500 dark:text-slate-400' },
              { key: 'orderCount', header: 'الطلبات', align: 'center', mono: true, tabular: true, cellClassName: 'text-[11px] text-slate-800 dark:text-white' },
              { key: 'totalSales', header: 'إجمالي المبيعات', align: 'left', mono: true, tabular: true, cellClassName: 'text-[11px] font-bold text-slate-900 dark:text-white', render: (d) => <>{fmtMoney(d.totalSales)} <span className="text-[10px] text-slate-400 font-sans">{reportCurrency}</span></> },
              { key: 'cashCollected', header: 'المحصل نقداً', align: 'left', mono: true, tabular: true, cellClassName: 'text-[11px] font-bold text-sky-600 dark:text-sky-400', render: (d) => <>{fmtMoney(d.cashCollected)} <span className="text-[10px] text-slate-400 font-sans">{reportCurrency}</span></> },
              { key: 'creditRemaining', header: 'الآجل المتبقي', align: 'left', mono: true, tabular: true, cellClassName: 'text-[11px] font-bold text-amber-600 dark:text-amber-400', render: (d) => <>{fmtMoney(d.creditRemaining)} <span className="text-[10px] text-slate-400 font-sans">{reportCurrency}</span></> },
              { key: 'collectionRate', header: 'نسبة التحصيل', align: 'center', render: (d) => (<div className="flex items-center justify-center gap-1.5"><div className="w-12 h-1.5 bg-slate-200 dark:bg-slate-800 rounded-full overflow-hidden"><div className={`h-full transition-all duration-500 ease-out ${d.collectionRate >= 80 ? 'bg-emerald-500' : (d.collectionRate >= 50 ? 'bg-amber-500' : 'bg-rose-500')}`} style={{ width: `${Math.min(100, d.collectionRate)}%` }} /></div><span className="font-mono font-bold text-[10px] text-slate-600 dark:text-slate-300 tabular-nums">{d.collectionRate.toFixed(0)}%</span></div>) },
              { key: 'liquidity', header: 'حالة السيولة', align: 'center', render: (d) => (d.collectionRate >= 100 ? <span className="px-1.5 py-0.2 rounded-md text-[10px] font-bold bg-emerald-500/10 text-emerald-600 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800">تحصيل تام</span> : d.collectionRate >= 50 ? <span className="px-1.5 py-0.2 rounded-md text-[10px] font-bold bg-amber-500/10 text-amber-600 dark:text-amber-300 border border-amber-200 dark:border-amber-800">تحصيل جزئي</span> : <span className="px-1.5 py-0.2 rounded-md text-[10px] font-bold bg-rose-500/10 text-rose-600 dark:text-rose-300 border border-rose-200 dark:border-rose-800">آجل مرتفع</span>) },
            ]}
          />
        </div>
      </div>

      {/* جدول التحليل المالي اللحظي لربحية الموديلات والفساتين */}
      <div className="lp-crm-portal-card rounded-[24px] border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#111C38]/90 overflow-hidden shadow-xs">
        <div className="lp-crm-portal-header px-4 py-2.5 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
          <h3 className="text-[11px] font-bold text-slate-800 dark:text-slate-200 flex items-center gap-1.5">
            <svg className="w-3.5 h-3.5 text-pink-500 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M7 21a4 4 0 01-4-4V5a2 2 0 012-2h4a2 2 0 012 2v12a4 4 0 01-4 4zm0 0h12a2 2 0 002-2v-4a2 2 0 00-2-2h-2.343M11 7.343l1.657-1.657a2 2 0 012.828 0l2.829 2.829a2 2 0 010 2.828l-8.486 8.485M7 17h.01" /></svg>
            <span>التحليل المالي اللحظي لربحية الموديلات (Per-Dress Model P&L)</span>
          </h3>
          <span className="lp-crm-kpi-chip text-[10px] font-mono font-bold bg-rose-50 text-rose-700 border-rose-200 dark:text-pink-300 dark:bg-pink-500/10 px-2.5 py-0.5 rounded-full border dark:border-pink-700/60 shrink-0">
            {modelProfitabilityData.length} موديل مفحوص
          </span>
        </div>

        <div className="overflow-x-auto custom-scrollbar">
          <DataTable
            variant="compact"
            rows={modelProfitabilityData}
            rowKey={(_, idx) => idx}
            columns={[
              { key: 'name', header: 'الموديل / الفستان', cellClassName: 'font-medium text-slate-800 dark:text-white' },
              { key: 'category', header: 'التصنيف', cellClassName: 'text-slate-600 dark:text-slate-300' },
              { key: 'sellingPrice', header: 'سعر البيع', align: 'left', mono: true, tabular: true, cellClassName: 'font-bold text-slate-900 dark:text-white', render: (m) => <>{fmtMoney(m.sellingPrice)} <span className="text-[10px] text-slate-400 font-sans">{reportCurrency}</span></> },
              { key: 'fabricCost', header: 'تكلفة الأقمشة', align: 'left', mono: true, tabular: true, cellClassName: 'text-slate-600 dark:text-slate-300', render: (m) => <>{fmtMoney(m.fabricCost)} <span className="text-[10px] text-slate-400 font-sans">{reportCurrency}</span></> },
              { key: 'laborCost', header: 'أجور المصنعية', align: 'left', mono: true, tabular: true, cellClassName: 'text-slate-600 dark:text-slate-300', render: (m) => <>{fmtMoney(m.laborCost)} <span className="text-[10px] text-slate-400 font-sans">{reportCurrency}</span></> },
              { key: 'totalCost', header: 'إجمالي التكلفة', align: 'left', mono: true, tabular: true, cellClassName: 'font-bold text-slate-900 dark:text-white', render: (m) => <>{fmtMoney(m.totalCost)} <span className="text-[10px] text-slate-400 font-sans">{reportCurrency}</span></> },
              { key: 'profit', header: 'مجمل الربح', align: 'left', mono: true, tabular: true, cellClassName: 'font-bold text-slate-900 dark:text-white bg-slate-50 dark:bg-slate-800/40', render: (m) => <>{fmtMoney(m.profit)} <span className="text-[10px] text-slate-400 font-sans">{reportCurrency}</span></> },
              { key: 'marginPct', header: 'الهامش %', align: 'center', mono: true, render: (m) => <span className="font-mono font-bold text-[10px] text-pink-600 dark:text-pink-300 bg-pink-500/10 border border-pink-200 dark:border-pink-700/60 px-1.5 py-0.2 rounded">{m.marginPct.toFixed(1)}%</span> },
              { key: 'rating', header: 'التقييم', align: 'center', render: (m) => (m.marginPct >= 40 ? <span className="px-1.5 py-0.2 rounded-md text-[10px] font-bold bg-emerald-500/10 text-emerald-600 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800">فائق الربحية</span> : (m.marginPct >= 25 ? <span className="px-1.5 py-0.2 rounded-md text-[10px] font-bold bg-blue-500/10 text-blue-600 dark:text-blue-300 border border-blue-200 dark:border-blue-800">ربحية جيدة</span> : <span className="px-1.5 py-0.2 rounded-md text-[10px] font-bold bg-amber-500/10 text-amber-600 dark:text-amber-300 border border-amber-200 dark:border-amber-800">هامش قياسي</span>)) },
            ]}
          />
        </div>
      </div>
    </div>
  );
}

export default OrdersReportView;
