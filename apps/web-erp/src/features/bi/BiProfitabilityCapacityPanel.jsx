import React, { useState } from 'react';
import DataTable from '../../components/ui/DataTable.jsx';
import { calculateBiPromiseDate, formatBiNum } from '../../services/api/biApi.js';

const GROUP_OPTIONS = [
  { id: 'model', label: 'حسب الموديل' },
  { id: 'age_size', label: 'حسب الفئة العمرية' },
  { id: 'channel', label: 'حسب قناة البيع' },
  { id: 'market', label: 'اليمن مقابل السعودية' },
];

const STAGE_LABELS = {
  cutting: 'القص',
  sewing: 'الخياطة والتفصيل',
  embroidery: 'التطريز',
  finishing: 'الكوي والفحص (QC)',
  packaging: 'التغليف والتجهيز',
};

export function BiProfitabilityCapacityPanel({ mode, profitability, capacity, groupBy, onGroupByChange, onNotify }) {
  const [qty, setQty] = useState(1);
  const [category, setCategory] = useState('DEFAULT');
  const [isBespoke, setIsBespoke] = useState(true);
  const [requestedDate, setRequestedDate] = useState('');
  const [promiseRes, setPromiseRes] = useState(null);
  const [calcBusy, setCalcBusy] = useState(false);

  const handlePromiseCalc = async (e) => {
    e.preventDefault();
    setCalcBusy(true);
    try {
      const res = await calculateBiPromiseDate({
        quantity: Number(qty) || 1,
        category,
        is_bespoke: isBespoke,
        requested_date: requestedDate || undefined,
      });
      setPromiseRes(res);
    } catch (err) {
      if (onNotify) onNotify(err.message || 'تعذر حساب موعد التسليم', 'error');
    } finally {
      setCalcBusy(false);
    }
  };

  if (mode === 'profitability') {
    const rec = profitability?.gl_reconciliation || {};
    const cols = [
      { key: 'segment', header: 'القطاع / الشريحة' },
      { key: 'orders_count', header: 'الطلبات', numeric: true },
      { key: 'net_revenue', header: 'صافي الإيراد', numeric: true, render: (r) => formatBiNum(r.net_revenue) },
      { key: 'material_cost', header: 'القماش (BOM)', numeric: true, render: (r) => formatBiNum(r.material_cost) },
      { key: 'variance_scrap_cost', header: 'الهالك والانحراف', numeric: true, render: (r) => formatBiNum(r.variance_scrap_cost) },
      { key: 'labor_commission_cost', header: 'الأجور والعمولات', numeric: true, render: (r) => formatBiNum(r.labor_commission_cost) },
      { key: 'alteration_cost', header: 'البروفة/التعديل', numeric: true, render: (r) => formatBiNum(r.alteration_cost) },
      { key: 'packaging_shipping_cost', header: 'التغليف والشحن', numeric: true, render: (r) => formatBiNum(r.packaging_shipping_cost) },
      { key: 'cac_cost', header: 'تكلفة الاستحواذ', numeric: true, render: (r) => formatBiNum(r.cac_cost) },
      { key: 'net_profit', header: 'صافي الربح', numeric: true, render: (r) => formatBiNum(r.net_profit) },
      { key: 'net_margin_pct', header: 'الهامش %', numeric: true, render: (r) => `${formatBiNum(r.net_margin_pct)}%` },
    ];
    return (
      <div className="space-y-3" dir="rtl">
        <div className="flex flex-wrap items-center justify-between gap-2 bg-white dark:bg-[#111C38] border border-slate-200 dark:border-slate-800 rounded-[18px] p-3">
          <div className="flex flex-wrap items-center gap-1.5">
            {GROUP_OPTIONS.map((opt) => (
              <button
                key={opt.id}
                type="button"
                onClick={() => onGroupByChange(opt.id)}
                className={`h-7 px-3 rounded-full text-[11px] font-bold border transition cursor-pointer ${
                  groupBy === opt.id
                    ? 'bg-rose-50 text-rose-800 border-rose-200 dark:bg-pink-950/60 dark:text-pink-200 dark:border-pink-800'
                    : 'bg-slate-50 dark:bg-slate-900 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700'
                }`}
              >
                {opt.label}
              </button>
            ))}
          </div>
          <div className="text-[11px] font-bold text-slate-600 dark:text-slate-300 flex items-center gap-3">
            <span>مطابقة قائمة الدخل (P&amp;L):</span>
            <span dir="ltr" className="font-mono tabular-nums text-emerald-700 dark:text-emerald-400">
              GL={formatBiNum(rec.gl_operating_profit)} | BI={formatBiNum(rec.bi_unit_contribution)} | Diff={formatBiNum(rec.unexplained_diff)}
            </span>
          </div>
        </div>
        <div className="bg-white dark:bg-[#111C38] border border-slate-200 dark:border-slate-800 rounded-[18px] overflow-x-auto">
          <DataTable columns={cols} rows={profitability?.rows || []} rowKey="segment" emptyMessage="لا توجد طلبات ضمن الفترة المحددة" />
        </div>
      </div>
    );
  }

  const capCols = [
    { key: 'stage', header: 'المرحلة', render: (r) => STAGE_LABELS[r.stage] || r.stage },
    { key: 'staff_count', header: 'الكادر النشط', numeric: true },
    { key: 'daily_capacity_minutes', header: 'الطاقة اليومية (دقيقة)', numeric: true, render: (r) => formatBiNum(r.daily_capacity_minutes) },
    { key: 'open_load_minutes', header: 'الحمل المفتوح (دقيقة)', numeric: true, render: (r) => formatBiNum(r.open_load_minutes) },
    { key: 'backlog_days', header: 'أيام التراكم', numeric: true, render: (r) => formatBiNum(r.backlog_days) },
    { key: 'utilization_pct', header: 'نسبة الإشغال %', numeric: true, render: (r) => `${formatBiNum(r.utilization_pct)}%` },
  ];

  return (
    <div className="space-y-3" dir="rtl">
      <div className="bg-white dark:bg-[#111C38] border border-slate-200 dark:border-slate-800 rounded-[18px] p-3">
        <div className="text-xs font-extrabold text-slate-800 dark:text-slate-100 mb-2">حاسبة موعد التسليم الواقعي (منع الوعود المستحيلة)</div>
        <form onSubmit={handlePromiseCalc} className="grid grid-cols-1 sm:grid-cols-5 gap-2 items-end">
          <label className="text-[11px] font-bold text-slate-600 dark:text-slate-300">
            عدد القطع
            <input type="number" min="1" max="50" value={qty} onChange={(e) => setQty(e.target.value)} className="mt-1 w-full h-8 px-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 font-mono text-xs" />
          </label>
          <label className="text-[11px] font-bold text-slate-600 dark:text-slate-300">
            الفئة
            <input type="text" value={category} onChange={(e) => setCategory(e.target.value)} className="mt-1 w-full h-8 px-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs" />
          </label>
          <label className="text-[11px] font-bold text-slate-600 dark:text-slate-300">
            الموعد المطلوب من العميلة
            <input type="date" value={requestedDate} onChange={(e) => setRequestedDate(e.target.value)} className="mt-1 w-full h-8 px-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 font-mono text-xs" />
          </label>
          <label className="flex items-center gap-2 text-[11px] font-bold text-slate-600 dark:text-slate-300 h-8">
            <input type="checkbox" checked={isBespoke} onChange={(e) => setIsBespoke(e.target.checked)} />
            <span>تفصيل + بروفة</span>
          </label>
          <button type="submit" disabled={calcBusy} className="h-8 px-3 rounded-lg text-xs font-bold bg-rose-600 hover:bg-rose-700 text-white cursor-pointer disabled:opacity-50">
            {calcBusy ? 'جاري الحساب...' : 'احسب أقرب موعد آمن'}
          </button>
        </form>
        {promiseRes && (
          <div className={`mt-2.5 p-2.5 rounded-xl text-xs font-bold border ${promiseRes.is_requested_feasible ? 'bg-emerald-50 dark:bg-emerald-950/30 border-emerald-200 dark:border-emerald-800 text-emerald-800 dark:text-emerald-200' : 'bg-rose-50 dark:bg-rose-950/30 border-rose-200 dark:border-rose-800 text-rose-800 dark:text-rose-200'}`}>
            <span>أقرب موعد تسليم واقعي: </span>
            <span dir="ltr" className="font-mono tabular-nums mx-1">{promiseRes.promised_date}</span>
            <span>| عنق الزجاجة: {STAGE_LABELS[promiseRes.bottleneck_stage] || promiseRes.bottleneck_stage}</span>
            {promiseRes.warning_ar && <div className="mt-1">{promiseRes.warning_ar}</div>}
          </div>
        )}
      </div>
      <div className="bg-white dark:bg-[#111C38] border border-slate-200 dark:border-slate-800 rounded-[18px] overflow-x-auto">
        <DataTable columns={capCols} rows={capacity?.stages || []} rowKey="stage" emptyMessage="لا توجد بيانات طاقة تشغيلية" />
      </div>
    </div>
  );
}

export default BiProfitabilityCapacityPanel;
