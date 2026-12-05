import React from 'react';
import KpiCard from '../../../components/ui/KpiCard';
import DataTable from '../../../components/ui/DataTable.jsx';

// src/features/reports/components/ProductionReportView.jsx
// عرض تقارير إنتاجية ومراحل المعمل وأجور الفنيين (Production Views)

export function ProductionReportView({ productionStats = {}, orders = [], reportCurrency, fmtMoney }) {
  const ords = Array.isArray(orders) ? orders : [];
  const stagesList = [
    { name: 'مرحلة القص', count: ords.filter(o => o.stage === 'مرحلة القص ✂️' || o.production_status === 'مرحلة القص ✂️').length },
    { name: 'قيد الخياطة', count: ords.filter(o => o.stage === 'قيد الخياطة 🪡' || o.production_status === 'قيد الخياطة 🪡').length },
    { name: 'التطريز والشك', count: ords.filter(o => (o.stage || '').includes('شك') || (o.production_status || '').includes('شك')).length },
    { name: 'جاهز وفحص الجودة', count: ords.filter(o => (o.stage || '').includes('جاهز') || (o.stage || '').includes('تسليم')).length }
  ];

  return (
    <div className="space-y-2.5 animate-fadeIn select-none">
      {/* بطاقات المؤشرات المالية والتشغيلية لمعمل الخياطة */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5 shrink-0">
        <KpiCard
          variant="compact"
          label="أوامر التشغيل"
          badge={
            <span className="text-[9.5px] font-bold px-1 py-0.2 rounded bg-emerald-500/10 text-emerald-600 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800 font-mono">
              {productionStats?.completedCount ?? 0} مكتمل
            </span>
          }
          value={productionStats?.totalOrders ?? 0}
          unit="أمر"
        />
        <KpiCard variant="compact" label="الفساتين المكتملة" value={productionStats?.completedCount ?? 0} unit="فستان" />
        <KpiCard variant="compact" label="استهلاك الأقمشة" value={(productionStats?.totalFabricUsed || 0).toFixed(1)} unit="متر" />
        <KpiCard variant="compact" label="أجور الخياطين" value={fmtMoney(productionStats?.totalWages || 0)} unit={reportCurrency} />
      </div>

      {/* توزيع أوامر العمل على مراحل الإنتاج - شريط أفقي مدمج */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
        {stagesList.map(st => (
          <div key={st.name} className="lp-crm-section-box px-3 py-1.5 rounded-2xl bg-white dark:bg-[#111C38] border border-slate-200 dark:border-slate-800 flex items-center justify-between gap-2 transition-all">
            <span className="text-[11px] font-medium text-slate-700 dark:text-slate-300 truncate">{st.name}</span>
            <span className="text-[11px] font-mono font-bold text-slate-900 dark:text-white bg-slate-100 dark:bg-slate-800/90 px-1.5 py-0.2 rounded border border-slate-200 dark:border-slate-700/80 shrink-0 tabular-nums">
              {st.count}
            </span>
          </div>
        ))}
      </div>

      {/* جدول أوامر الإنتاج ومعدل إنجاز المراحل وأجور الخياطين */}
      <div className="lp-crm-portal-card rounded-[24px] border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#111C38]/90 overflow-hidden shadow-xs">
        <div className="lp-crm-portal-header px-4 py-2.5 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
          <h3 className="text-[11px] font-bold text-slate-800 dark:text-slate-200 flex items-center gap-1.5">
            <svg className="w-3.5 h-3.5 text-pink-500 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 11H5m14 0a2 2 0 012 2v6a2 2 0 01-2 2H5a2 2 0 01-2-2v-6a2 2 0 012-2m14 0V9a2 2 0 00-2-2M5 11V9a2 2 0 012-2m0 0V5a2 2 0 012-2h6a2 2 0 012 2v2M7 7h10" /></svg>
            <span>جدول متابعة إنتاجية المعمل وأجور الفنيين (Production & Tailor Wages Ledger)</span>
          </h3>
          <span className="lp-crm-kpi-chip text-[10px] font-mono font-bold bg-rose-50 text-rose-700 border-rose-200 dark:text-pink-300 dark:bg-pink-500/10 px-2.5 py-0.5 rounded-full border dark:border-pink-700/60 shrink-0">
            {ords.length} أمر مسجل
          </span>
        </div>

        <DataTable
          variant="compact"
          wrapperClassName="overflow-x-auto custom-scrollbar"
          emptyMessage="لا توجد أوامر إنتاج مسجلة في هذه الفترة✂️"
          emptyClassName="p-5 text-center text-slate-500 dark:text-slate-400 font-medium"
          rows={ords.slice(0, 50)}
          rowKey={(_, idx) => idx}
          columns={[
            { key: 'order_no', header: 'رقم الطلب', mono: true, tabular: true, cellClassName: 'text-[11px] font-bold text-pink-600 dark:text-pink-400', render: (o) => o.order_no || `ORD-${o.id}` },
            { key: 'customer', header: 'العميل', cellClassName: 'font-medium text-slate-800 dark:text-white', render: (o) => o.customer_name || '—' },
            { key: 'product', header: 'الموديل / الفستان', cellClassName: 'font-semibold text-slate-800 dark:text-white', render: (o) => o.product_name || o.model_name || 'فستان كوتور' },
            { key: 'stage', header: 'المرحلة الحالية', render: (o) => <span className="px-1.5 py-0.2 rounded-md text-[10px] font-medium bg-slate-100 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-300">{o.stage || o.production_status || 'قيد الخياطة'}</span> },
            { key: 'fabric', header: 'الخام المستخدم', align: 'center', mono: true, tabular: true, cellClassName: 'text-[11px] text-slate-800 dark:text-white', render: (o) => `${parseFloat(o.fabric_meters || o.meters || 2.5)} متر` },
            { key: 'wage', header: 'أجر الخياط', align: 'left', mono: true, tabular: true, cellClassName: 'text-[11px] font-bold text-slate-900 dark:text-white', render: (o) => <>{fmtMoney(parseFloat(o.tailor_wage || o.tailor_fee || o.labor_cost || 0))} <span className="text-[10px] text-slate-400 font-sans">{reportCurrency}</span></> },
            { key: 'done', header: 'حالة الإنجاز', align: 'center', render: (o) => { const st = o.stage || o.production_status || 'قيد الخياطة'; return (st.includes('جاهز') || st.includes('تسليم')) ? <span className="px-1.5 py-0.2 rounded-md text-[10px] font-bold bg-emerald-500/10 text-emerald-600 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800">مكتمل 100%</span> : <span className="px-1.5 py-0.2 rounded-md text-[10px] font-bold bg-amber-500/10 text-amber-600 dark:text-amber-300 border border-amber-200 dark:border-amber-800">قيد التشغيل</span>; } },
          ]}
        />
      </div>
    </div>
  );
}

export default ProductionReportView;
