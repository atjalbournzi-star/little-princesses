import React from 'react';
import DataTable from '../../components/ui/DataTable.jsx';
import { formatBiNum } from '../../services/api/biApi.js';

const SEV_STYLE = {
  CRITICAL: 'bg-rose-100 text-rose-800 border-rose-300 dark:bg-rose-950/60 dark:text-rose-200',
  HIGH: 'bg-amber-100 text-amber-800 border-amber-300 dark:bg-amber-950/60 dark:text-amber-200',
  MEDIUM: 'bg-sky-100 text-sky-800 border-sky-300 dark:bg-sky-950/60 dark:text-sky-200',
  LOW: 'bg-slate-100 text-slate-700 border-slate-300 dark:bg-slate-800 dark:text-slate-200',
};

export function BiInventoryAnomaliesPanel({ mode, inventoryForecast, anomalies, scanning, onTriggerScan }) {
  if (mode === 'inventory') {
    const invCols = [
      { key: 'item_code', header: 'الكود', mono: true },
      { key: 'name', header: 'الصنف / القماش' },
      { key: 'abc_xyz', header: 'تصنيف ABC/XYZ', align: 'center', mono: true },
      { key: 'available_qty', header: 'المتاح', numeric: true, render: (r) => formatBiNum(r.available_qty) },
      { key: 'weighted_daily_usage', header: 'الاستهلاك اليومي', numeric: true, render: (r) => formatBiNum(r.weighted_daily_usage) },
      { key: 'days_of_cover', header: 'أيام التغطية', numeric: true, render: (r) => formatBiNum(r.days_of_cover) },
      { key: 'reorder_point', header: 'نقطة إعادة الطلب', numeric: true, render: (r) => formatBiNum(r.reorder_point) },
      { key: 'suggested_order_qty', header: 'الكمية المقترحة', numeric: true, render: (r) => formatBiNum(r.suggested_order_qty) },
      {
        key: 'status_flag',
        header: 'الحالة',
        render: (r) => {
          if (r.needs_reorder) return <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-rose-100 text-rose-800 dark:bg-rose-950/60 dark:text-rose-200">إعادة طلب فوري</span>;
          if (r.is_dead_stock) return <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-amber-100 text-amber-800 dark:bg-amber-950/60 dark:text-amber-200">راكد / مجمّد</span>;
          return <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-100 text-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-200">مستقر</span>;
        },
      },
    ];
    return (
      <div className="space-y-2.5" dir="rtl">
        <div className="flex flex-wrap items-center justify-between gap-2 bg-white dark:bg-[#111C38] border border-slate-200 dark:border-slate-800 rounded-[18px] p-3 text-xs font-bold text-slate-600 dark:text-slate-300">
          <span>معامل الموسم القادم: <span dir="ltr" className="font-mono tabular-nums text-rose-700 dark:text-pink-300">x{formatBiNum(inventoryForecast?.seasonal_multiplier || 1)}</span></span>
          <span>رأس المال المجمّد في المخزون الراكد: <span dir="ltr" className="font-mono tabular-nums text-amber-700 dark:text-amber-300">{formatBiNum(inventoryForecast?.summary?.frozen_capital)}</span></span>
        </div>
        <div className="bg-white dark:bg-[#111C38] border border-slate-200 dark:border-slate-800 rounded-[18px] overflow-x-auto">
          <DataTable columns={invCols} rows={inventoryForecast?.items || []} rowKey="inventory_id" emptyMessage="لا توجد أصناف مخزنية نشطة" />
        </div>
      </div>
    );
  }

  const anomCols = [
    {
      key: 'severity',
      header: 'الخطورة',
      align: 'center',
      render: (r) => <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold border ${SEV_STYLE[r.severity] || SEV_STYLE.MEDIUM}`}>{r.severity}</span>,
    },
    { key: 'anomaly_type', header: 'نوع الشذوذ', mono: true },
    { key: 'title_ar', header: 'الوصف التنفيذي' },
    { key: 'metric_value', header: 'القيمة المرصودة', numeric: true, render: (r) => formatBiNum(r.metric_value) },
    { key: 'baseline_value', header: 'المتوسط المرجعي', numeric: true, render: (r) => formatBiNum(r.baseline_value) },
    { key: 'deviation_pct', header: 'الانحراف %', numeric: true, render: (r) => `${formatBiNum(r.deviation_pct)}%` },
    { key: 'status', header: 'الحالة', mono: true },
  ];

  return (
    <div className="space-y-2.5" dir="rtl">
      <div className="flex items-center justify-between bg-white dark:bg-[#111C38] border border-slate-200 dark:border-slate-800 rounded-[18px] p-3">
        <span className="text-xs font-extrabold text-slate-800 dark:text-slate-100">رادار الشذوذ المالي والتشغيلي (قواعد إحصائية حتمية)</span>
        <button type="button" disabled={scanning} onClick={onTriggerScan} className="h-8 px-3 rounded-full text-[11px] font-bold bg-rose-600 hover:bg-rose-700 text-white cursor-pointer disabled:opacity-50">
          {scanning ? 'جاري الفحص...' : 'تشغيل فحص الشذوذ الآن'}
        </button>
      </div>
      <div className="bg-white dark:bg-[#111C38] border border-slate-200 dark:border-slate-800 rounded-[18px] overflow-x-auto">
        <DataTable columns={anomCols} rows={anomalies || []} rowKey="id" emptyMessage="لا توجد تنبيهات شذوذ مالي مفتوحة حالياً" />
      </div>
    </div>
  );
}

export default BiInventoryAnomaliesPanel;
