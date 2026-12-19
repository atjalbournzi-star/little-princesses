import React from 'react';
import { CurrencyService } from '../../../services/currencyService.js';
import { resolveRoleFlags } from '../../../config/rbac.js';
import { getActiveStoredUser } from '../../../services/api/eco1Api.js';

export function ProductsHeader({ currentUser, stats = {}, onOpenAdd, viewMode = 'table', onViewModeChange }) {
  const { isAdmin, isAccountant, isWorkshopMgr } = resolveRoleFlags(getActiveStoredUser(currentUser)?.role);
  const modeTabs = [
    { id: 'table', label: 'جدول', d: 'M4 6h16M4 10h16M4 14h16M4 18h16' },
    { id: 'grid', label: 'بطاقات', d: 'M4 6a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2H6a2 2 0 01-2-2V6zM14 6a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2h-2a2 2 0 01-2-2V6zM4 16a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2H6a2 2 0 01-2-2v-2zM14 16a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2h-2a2 2 0 01-2-2v-2z' },
    ...((isAdmin || isAccountant || isWorkshopMgr) ? [{ id: 'bom_standards', label: 'معايير BOM', d: 'M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2' }] : []),
    ...((isAdmin || isAccountant) ? [{ id: 'ksa_pricing', label: 'تسعير السعودية', d: 'M12 8c-1.657 0-3 .895-3 2s1.343 2 3 2 3 .895 3 2-1.343 2-3 2m0-8c1.11 0 2.08.402 2.599 1M12 8V7m0 1v8m0 0v1' }] : []),
  ];
  const currCode = CurrencyService.getActiveCurrencyDef(stats.currencyDisplay).code || '';
  const kpis = [
    { label: 'إجمالي الموديلات', val: `${(stats.totalModels || 0).toLocaleString('en-US')}`, unit: 'موديل', cls: 'text-slate-900 dark:text-white' },
    { label: 'متوسط تكلفة التصنيع', val: `${(stats.avgCost || 0).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })} ${currCode}`.trim(), cls: 'text-slate-900 dark:text-white', ltr: true },
    { label: 'متوسط سعر البيع', val: `${(stats.avgSellPrice || 0).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })} ${currCode}`.trim(), cls: 'text-rose-700 dark:text-pink-300', ltr: true },
    { label: 'متوسط هامش الربح', val: `+${(stats.avgProfit || 0).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })} ${currCode}`.trim(), cls: 'text-emerald-600 dark:text-emerald-400', ltr: true },
  ];

  return (
    <div className="shrink-0 space-y-2 select-none" dir="rtl">
      <div className="lp-crm-portal-card min-h-[48px] py-2 px-4 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-[20px] flex flex-wrap sm:flex-nowrap items-center justify-between gap-2.5">
        <div className="flex items-center gap-2.5 min-w-0">
          <span className="lp-mini-medallion w-8 h-8 rounded-full shrink-0 flex items-center justify-center">
            <svg className="w-4 h-4 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M19 11H5m14 0a2 2 0 012 2v6a2 2 0 01-2 2H5a2 2 0 01-2-2v-6a2 2 0 012-2m14 0V9a2 2 0 00-2-2M5 11V9a2 2 0 012-2m0 0V5a2 2 0 012-2h6a2 2 0 012 2v2M7 7h10" /></svg>
          </span>
          <span className="text-[13px] font-extrabold text-slate-900 dark:text-slate-100 truncate">المنتجات ومواصفات التشغيل</span>
          <span className="lp-crm-kpi-chip text-[10.5px] bg-rose-50 text-rose-700 border-rose-200 dark:bg-pink-950/70 dark:text-pink-300 font-bold px-2.5 py-0.5 rounded-full border dark:border-pink-800/60 font-mono tabular-nums shrink-0">
            {(stats.totalModels || 0).toLocaleString('en-US')} موديل
          </span>
        </div>

        <div className="flex items-center gap-2 shrink-0">
          <div className="flex items-center gap-0.5 bg-slate-100 dark:bg-slate-800/90 p-1 rounded-full border border-slate-200 dark:border-slate-700">
            {modeTabs.map((v) => (
              <button key={v.id} type="button" onClick={() => onViewModeChange(v.id)} className={`h-7 px-3 rounded-full text-[11px] font-bold transition flex items-center gap-1.5 cursor-pointer border ${viewMode === v.id ? 'lp-brand-active bg-rose-50 text-rose-800 border-rose-200 dark:bg-pink-950/60 dark:text-pink-200 dark:border-pink-800/70 shadow-2xs' : 'border-transparent text-slate-600 dark:text-slate-300 hover:bg-white dark:hover:bg-slate-700/70'}`}>
                <svg className="w-3.5 h-3.5 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d={v.d} /></svg>
                <span>{v.label}</span>
              </button>
            ))}
          </div>
          <button type="button" onClick={onOpenAdd} className="lp-brand-cta h-8 px-4 text-[11px] font-bold rounded-full shadow-xs flex items-center gap-1.5 transition cursor-pointer shrink-0">
            <svg className="w-3.5 h-3.5 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2.5" d="M12 4v16m8-8H4" /></svg>
            <span>موديل جديد</span>
          </button>
        </div>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-2 shrink-0">
        {kpis.map((k) => (
          <div key={k.label} className="py-2 px-3 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 flex items-center justify-between gap-2 whitespace-nowrap shadow-2xs">
            <span className="text-[11px] font-medium text-slate-600 dark:text-slate-300 truncate">{k.label}</span>
            <span dir={k.ltr ? 'ltr' : undefined} className={`text-[12px] font-extrabold font-mono tabular-nums tracking-tight shrink-0 ${k.cls}`}>
              {k.val}{k.unit ? <span className="text-[9.5px] font-semibold text-slate-400 mr-1">{k.unit}</span> : null}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}
export const BOMHeader = ProductsHeader;
export default ProductsHeader;
