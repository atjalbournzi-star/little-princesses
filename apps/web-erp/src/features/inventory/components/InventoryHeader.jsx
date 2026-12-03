import React from 'react';
import { CurrencyService } from '../../../services/currencyService.js';

export function InventoryHeader({
  stats = {}, onOpenAdd, onOpenAddReadyProduct, onOpenManageWarehouses, onOpenOpsHub, onOpenTransfer,
  activeTab, setActiveTab, stockAlertFilter = 'all', setStockAlertFilter
}) {
  const activeDef = CurrencyService.getActiveCurrencyDef(stats.activeCurrDef || stats.currencyDisplay);
  const currCode = activeDef.code || (stats.currencyDisplay || '').trim();
  const isBase = stats.isBaseCurrency ?? (currCode === CurrencyService.BASE_CURRENCY);
  const opsClick = onOpenOpsHub || onOpenTransfer;

  const toggleLowAlert = () => {
    if (!setStockAlertFilter) return;
    if (setActiveTab && activeTab !== 'stock' && activeTab !== 'ready_dresses') setActiveTab('stock');
    setStockAlertFilter(stockAlertFilter === 'low' ? 'all' : 'low');
  };

  const secBtn = "h-8 px-3 text-[11px] font-bold bg-white hover:bg-slate-50 dark:bg-slate-800 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-200 border border-slate-200 dark:border-slate-700 rounded-full flex items-center gap-1.5 transition cursor-pointer shrink-0";

  const kpis = [
    { id: 'total-items', label: 'إجمالي الأصناف', val: (stats.totalItems || 0).toLocaleString('en-US'), unit: 'صنف', tone: 'var(--lp-ws-text)' },
    { id: 'fabrics-meters', label: 'أمتار الخامات', val: (stats.totalFabricsMeters || 0).toLocaleString('en-US', { minimumFractionDigits: 1, maximumFractionDigits: 1 }), unit: 'متر', tone: 'var(--lp-ws-medallion-fg)', active: activeTab === 'stock' && stockAlertFilter === 'all', onClick: () => { setActiveTab?.('stock'); setStockAlertFilter?.('all'); } },
    { id: 'ready-dresses', label: 'فساتين تامة', val: (stats.totalReadyDresses || 0).toLocaleString('en-US'), unit: 'قطعة', tone: 'var(--lp-ws-medallion-fg)', active: activeTab === 'ready_dresses' && stockAlertFilter === 'all', onClick: () => { setActiveTab?.('ready_dresses'); setStockAlertFilter?.('all'); } },
    { id: 'total-value', label: 'قيمة المخزون', val: `${(stats.totalInventoryValue || 0).toLocaleString('en-US', { minimumFractionDigits: isBase ? 0 : 2, maximumFractionDigits: 2 })} ${currCode}`.trim(), unit: '', tone: 'var(--lp-ws-success)', ltr: true },
    { id: 'low-stock', label: 'تنبيهات النقص', val: (stats.lowStockCount || 0).toLocaleString('en-US'), unit: 'صنف', tone: (stats.lowStockCount || 0) > 0 ? 'var(--lp-ws-danger)' : 'var(--lp-ws-success)', active: stockAlertFilter === 'low', onClick: toggleLowAlert, span: true },
  ];

  return (
    <div className="shrink-0 space-y-2 select-none text-right" dir="rtl">
      <div className="lp-crm-portal-card min-h-[48px] py-2 px-4 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-[20px] flex flex-wrap sm:flex-nowrap items-center justify-between gap-2.5 shrink-0">
        <div className="flex items-center gap-2.5 min-w-0">
          <span className="lp-mini-medallion w-8 h-8 rounded-full shrink-0 flex items-center justify-center">
            <svg className="w-4 h-4 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M20 7l-8-4-8 4m16 0l-8 4m8-4v10l-8 4m0-10L4 7m8 4v10M4 7v10l8 4" /></svg>
          </span>
          <span className="text-[13px] font-extrabold text-slate-900 dark:text-slate-100 truncate">إدارة المخزون والمستودعات</span>
          <span className="lp-crm-kpi-chip text-[10.5px] bg-rose-50 text-rose-700 border-rose-200 dark:bg-pink-950/70 dark:text-pink-300 font-bold px-2.5 py-0.5 rounded-full border dark:border-pink-800/60 font-mono tabular-nums shrink-0">
            {(stats.totalItems || 0).toLocaleString('en-US')} صنف
          </span>
        </div>

        <div className="flex items-center gap-1.5 flex-wrap justify-end shrink-0">
          {onOpenManageWarehouses && (
            <button type="button" onClick={onOpenManageWarehouses} data-testid="inv-pillar-manage-warehouses" title="إدارة المستودعات" className={secBtn}>
              <svg className="w-3.5 h-3.5 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M19 21V5a2 2 0 00-2-2H7a2 2 0 00-2 2v16m14 0h2m-2 0h-5m-9 0H3m2 0h5" /></svg>
              <span>المستودعات</span>
            </button>
          )}
          {opsClick && (
            <button type="button" onClick={opsClick} data-testid="inv-pillar-ops-hub" title="المناقلات والتسويات" className={secBtn}>
              <svg className="w-3.5 h-3.5 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M8 7h12m0 0l-4-4m4 4l-4 4m0 6H4m0 0l4 4m-4-4l4-4" /></svg>
              <span>مناقلات وتسويات</span>
            </button>
          )}
          {onOpenAdd && (
            <button type="button" onClick={onOpenAdd} data-testid="inv-pillar-add-raw" title="إضافة خامة / قماش" className={secBtn}>
              <svg className="w-3.5 h-3.5 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2.2" d="M12 4v16m8-8H4" /></svg>
              <span>خامة / قماش</span>
            </button>
          )}
          {onOpenAddReadyProduct && (
            <button type="button" onClick={onOpenAddReadyProduct} data-testid="inv-pillar-add-ready" title="إضافة فستان / منتج جاهز" className="lp-brand-cta h-8 px-3.5 text-[11px] font-bold rounded-full shadow-xs flex items-center gap-1.5 transition cursor-pointer shrink-0">
              <svg className="w-3.5 h-3.5 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2.5" d="M12 4v16m8-8H4" /></svg>
              <span>فستان جاهز</span>
            </button>
          )}
        </div>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-2 shrink-0">
        {kpis.map((k) => (
          <div key={k.id} onClick={k.onClick} className={`py-2 px-3 rounded-2xl border flex items-center justify-between gap-2 whitespace-nowrap transition ${k.span ? 'col-span-2 sm:col-span-1' : ''} ${k.onClick ? 'cursor-pointer' : ''} ${k.active ? 'border-rose-300 bg-rose-50/50 dark:border-pink-700 dark:bg-pink-950/30' : 'bg-white dark:bg-slate-900 border-slate-200 dark:border-slate-800 hover:border-slate-300 dark:hover:border-slate-700'}`}>
            <span className="text-[11px] font-medium truncate" style={{ color: 'var(--lp-ws-text-muted)' }}>{k.label}</span>
            <span dir={k.ltr ? 'ltr' : undefined} className="text-[12px] font-extrabold font-mono tracking-tight tabular-nums shrink-0" style={{ color: k.tone }}>
              {k.val}{k.unit ? <span className="text-[9.5px] font-semibold mr-1" style={{ color: 'var(--lp-ws-text-muted)' }}>{k.unit}</span> : null}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}

if (typeof module !== 'undefined' && module.exports) module.exports = InventoryHeader;
export default InventoryHeader;
