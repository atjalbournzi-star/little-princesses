import React from 'react';
import KpiCard from '../../../components/ui/KpiCard';
import DataTable from '../../../components/ui/DataTable.jsx';

// src/features/reports/components/InventoryReportView.jsx
// عرض تقارير حركة وتقييم المخزون وتنبيهات النواقص (Inventory Views)

export function InventoryReportView({ inventoryStats = {}, inventory = [], reportCurrency, fmtMoney }) {
  const inv = Array.isArray(inventory) ? inventory : [];
  const totalValuation = inv.reduce((s, item) => {
    const qty = parseFloat(item.quantity || item.qty || 0);
    const cost = parseFloat(item.unit_cost !== undefined && item.unit_cost !== null && item.unit_cost !== '' ? item.unit_cost : (item.cost !== undefined && item.cost !== null && item.cost !== '' ? item.cost : (item.cost_price || item.unit_price || item.price || 0)));
    const total = parseFloat(item.total_value !== undefined && item.total_value !== null ? item.total_value : (qty * cost));
    return s + (isNaN(total) ? 0 : total);
  }, 0) || inventoryStats?.totalValuation || 0;

  return (
    <div className="space-y-2.5 animate-fadeIn select-none">
      {/* بطاقات المؤشرات المالية والكمية للمخزون */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5 shrink-0">
        <KpiCard variant="compact" label="تقييم المخزون" value={fmtMoney(totalValuation)} unit={reportCurrency} />
        <KpiCard variant="compact" label="الأصناف والبنود" value={inventoryStats?.totalItems ?? 0} unit="صنف" />
        <KpiCard variant="compact" label="مخزون الأقمشة" value={(inventoryStats?.totalFabrics || 0).toFixed(1)} unit="متر" />
        <KpiCard
          variant="compact"
          label="تنبيهات النواقص"
          badge={(inventoryStats?.lowStockCount || 0) > 0 && (
            <span className="text-[9.5px] font-bold px-1 py-0.2 rounded bg-rose-500/10 text-rose-600 dark:text-rose-300 border border-rose-200 dark:border-rose-800 font-mono">
              تنبيه
            </span>
          )}
          tone={(inventoryStats?.lowStockCount || 0) > 0 ? 'rose' : 'default'}
          value={inventoryStats?.lowStockCount ?? 0}
          unit="صنف"
        />
      </div>

      {/* جدول حركة وتقييم المخزون وتنبيهات النواقص */}
      <div className="lp-crm-portal-card rounded-[24px] border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#111C38]/90 overflow-hidden shadow-xs">
        <div className="lp-crm-portal-header px-4 py-2.5 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
          <h3 className="text-[11px] font-bold text-slate-800 dark:text-slate-200 flex items-center gap-1.5">
            <svg className="w-3.5 h-3.5 text-pink-500 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M20 7l-8-4-8 4m16 0l-8 4m8-4v10l-8 4m0-10L4 7m8 4v10M4 7v10l8 4" /></svg>
            <span>جدول حركة وتقييم المخزون وتنبيهات النواقص (Stock Inventory & Valuation)</span>
          </h3>
          <span className="lp-crm-kpi-chip text-[10px] font-mono font-bold bg-rose-50 text-rose-700 border-rose-200 dark:text-pink-300 dark:bg-pink-500/10 px-2.5 py-0.5 rounded-full border dark:border-pink-700/60 shrink-0">
            {inv.length} صنف مسجل
          </span>
        </div>

        <DataTable
          variant="compact"
          wrapperClassName="overflow-x-auto custom-scrollbar"
          emptyMessage="لا توجد أصناف مخزنية مسجلة📦"
          emptyClassName="p-5 text-center text-slate-500 dark:text-slate-400 font-medium"
          rows={inv}
          rowKey={(_, idx) => idx}
          columns={[
            { key: 'name', header: 'اسم الصنف / الخامة', cellClassName: 'font-bold text-slate-800 dark:text-white', render: (item) => item.name || item.item_name || item.fabric_name },
            { key: 'category', header: 'التصنيف', cellClassName: 'text-slate-600 dark:text-slate-300', render: (item) => item.category || item.type || 'أقمشة وخامات' },
            { key: 'qty', header: 'الكمية المتوفرة', align: 'center', mono: true, tabular: true, cellClassName: 'text-[11px] font-bold text-slate-900 dark:text-white', render: (item) => `${Number((parseFloat(item.quantity || item.qty || 0)).toFixed(2))} ${item.unit || 'متر'}` },
            { key: 'cost', header: 'سعر التكلفة', align: 'left', mono: true, tabular: true, cellClassName: 'text-[11px] font-medium text-slate-800 dark:text-white', render: (item) => { const c = parseFloat(item.unit_cost !== undefined && item.unit_cost !== null && item.unit_cost !== '' ? item.unit_cost : (item.cost !== undefined && item.cost !== null && item.cost !== '' ? item.cost : (item.cost_price || item.unit_price || item.price || 0))); return <>{fmtMoney(c)} <span className="text-[10px] text-slate-400 font-sans">{reportCurrency}</span></>; } },
            { key: 'total', header: 'القيمة الإجمالية', align: 'left', mono: true, tabular: true, cellClassName: 'text-[11px] font-bold text-emerald-600 dark:text-emerald-400', render: (item) => { const q = parseFloat(item.quantity || item.qty || 0); const c = parseFloat(item.unit_cost !== undefined && item.unit_cost !== null && item.unit_cost !== '' ? item.unit_cost : (item.cost !== undefined && item.cost !== null && item.cost !== '' ? item.cost : (item.cost_price || item.unit_price || item.price || 0))); const tot = parseFloat(item.total_value !== undefined && item.total_value !== null ? item.total_value : (q * c)); return <>{fmtMoney(tot)} <span className="text-[10px] text-slate-400 font-sans">{reportCurrency}</span></>; } },
            { key: 'min_qty', header: 'حد الطلب', align: 'center', mono: true, tabular: true, cellClassName: 'text-[11px] text-slate-500 dark:text-slate-400', render: (item) => parseFloat(item.min_qty || item.alert_threshold || 5) },
            { key: 'status', header: 'حالة التوفر', align: 'center', render: (item) => ((parseFloat(item.quantity || item.qty || 0)) <= parseFloat(item.min_qty || item.alert_threshold || 5) ? <span className="px-1.5 py-0.2 rounded-md text-[10px] font-bold bg-rose-500/10 text-rose-600 dark:text-rose-300 border border-rose-200 dark:border-rose-800">نقص بالمخزون</span> : <span className="px-1.5 py-0.2 rounded-md text-[10px] font-bold bg-emerald-500/10 text-emerald-600 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800">متوفر كافي</span>) },
          ]}
        />
      </div>
    </div>
  );
}

export default InventoryReportView;
