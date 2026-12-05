import React from 'react';
import DataTable from '../../../components/ui/DataTable.jsx';
import { fmtNum, fmtDec } from '../utils/marketingFormatters.js';

// src/features/marketing/components/MarketingProductsAI.jsx
// ====================================================================
// Component: MarketingProductsAI — تحليلات المنتجات والإسناد متعدد الممسات
// ====================================================================

export function MarketingProductsAI({ productsAIData, campaignAttrData, currLabel }) {
  return (
    <div className="space-y-1.5 animate-fadeIn select-none">
      {/* جدول أداء المنتجات */}
      <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#111C38]/90 shadow-xs overflow-hidden">
        <div className="h-7.5 px-3 bg-slate-50 dark:bg-[#0F172A] border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
          <h3 className="font-bold text-[11px] text-slate-800 dark:text-white flex items-center gap-1.5">
            <svg className="w-3.5 h-3.5 text-pink-500 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z" /></svg>
            <span>تحليلات المنتجات والـ ROAS والأرباح الفعلية</span>
          </h3>
        </div>
        <DataTable
          variant="compact"
          wrapperClassName="overflow-x-auto custom-scrollbar"
          tableClassName="w-full text-[11px] text-right whitespace-nowrap"
          theadRowClassName="h-7.5 bg-slate-50 dark:bg-[#0F172A] text-slate-700 dark:text-slate-300 font-bold border-b border-slate-200 dark:border-slate-800"
          rowClassName="h-7.5 hover:bg-slate-50 dark:hover:bg-slate-800/40 transition"
          emptyMessage="لا توجد منتجات أو بيانات تسويقية مسجلة بعد"
          rows={productsAIData || []}
          rowKey={(p, idx) => p.id || idx}
          columns={[
            { key: 'model_name', header: 'المنتج / الموديل', cellClassName: 'font-bold text-slate-800 dark:text-white' },
            { key: 'reach', header: 'الوصول', align: 'center', mono: true, tabular: true, cellClassName: 'text-slate-600 dark:text-slate-300', render: (p) => fmtNum(p.reach) },
            { key: 'saves', header: 'حفظ / مشاركة', align: 'center', mono: true, tabular: true, cellClassName: 'text-slate-600 dark:text-slate-300', render: (p) => `${fmtNum(p.saves)} / ${fmtNum(p.shares)}` },
            { key: 'orders', header: 'الطلبات', align: 'center', mono: true, tabular: true, cellClassName: 'font-bold text-indigo-600 dark:text-indigo-400', render: (p) => fmtNum(p.orders) },
            { key: 'revenue', header: 'الإيرادات', mono: true, tabular: true, cellClassName: 'font-bold text-emerald-600 dark:text-emerald-400', render: (p) => `${fmtNum(p.revenue)} ${currLabel}` },
            { key: 'cogs', header: 'التكلفة COGS', mono: true, tabular: true, cellClassName: 'text-slate-600 dark:text-slate-400', render: (p) => `${fmtNum(p.cogs)} ${currLabel}` },
            { key: 'ad_spend', header: 'الإنفاق الإعلاني', mono: true, tabular: true, cellClassName: 'text-rose-600 dark:text-rose-400', render: (p) => `${fmtNum(p.ad_spend)} ${currLabel}` },
            { key: 'profit', header: 'الربح الصافي', mono: true, tabular: true, cellClassName: 'font-bold text-emerald-600 dark:text-emerald-400', render: (p) => `${fmtNum(p.profit)} ${currLabel}` },
            { key: 'roas', header: 'عائد الإعلان ROAS', align: 'center', mono: true, tabular: true, cellClassName: 'font-bold text-sky-600 dark:text-sky-400', render: (p) => `${fmtDec(p.roas)}x` },
            { key: 'cac', header: 'CAC', align: 'center', mono: true, tabular: true, cellClassName: 'text-slate-600 dark:text-slate-300', render: (p) => `${fmtNum(p.cac)} ${currLabel}` },
            { key: 'score', header: 'النتيجة', align: 'center', render: (p) => <span className="bg-pink-500/10 text-pink-600 dark:text-pink-300 px-1.5 py-0.2 rounded border border-pink-200 dark:border-pink-800 font-mono text-[10px] font-bold">{fmtNum(p.overall_score)}</span> },
          ]}
        />
      </div>

      {/* نماذج الإسناد متعدد الممسات */}
      <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#111C38]/90 p-2.5 shadow-xs space-y-2">
        <h3 className="font-bold text-[11px] text-slate-800 dark:text-white flex items-center gap-1.5 border-b border-slate-200 dark:border-slate-800 pb-1">
          <svg className="w-3.5 h-3.5 text-pink-500 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M11 3.055A9.001 9.001 0 1020.945 13H11V3.055z" /></svg>
          <span>نماذج الإسناد متعدد الممسات (Multi-Touch Attribution)</span>
        </h3>
        {(!campaignAttrData || campaignAttrData.length === 0) ? (
          <div className="text-center py-6 text-slate-500 dark:text-slate-400 text-[11px] font-medium bg-slate-50 dark:bg-[#0F172A] rounded-lg">
            لا توجد حملات إسناد مسجلة بعد • ستظهر النماذج متعددة الممسات عند إطلاق الحملات
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
            {(campaignAttrData || []).map(cmp => (
              <div key={cmp.campaign_id} className="bg-slate-50 dark:bg-[#0F172A] rounded-lg p-2.5 border border-slate-200 dark:border-slate-800 space-y-2">
                <div className="flex items-center justify-between border-b border-slate-200 dark:border-slate-800 pb-1">
                  <div>
                    <h4 className="font-bold text-slate-900 dark:text-white text-[11px]">{cmp.campaign_name}</h4>
                    <p className="text-[10px] text-slate-500 dark:text-slate-400">{cmp.platform} • ميزانية: {fmtNum(cmp.budget)} {currLabel}</p>
                  </div>
                  <span className="text-[10px] font-mono font-bold bg-indigo-500/10 text-indigo-600 dark:text-indigo-400 px-1.5 py-0.2 rounded border border-indigo-200 dark:border-indigo-800">{cmp.campaign_id}</span>
                </div>
                <div className="space-y-1 text-xs">
                  {Object.entries(cmp.attribution_models || {}).map(([mName, mVal]) => (
                    <div key={mName} className="flex items-center justify-between bg-white dark:bg-[#111C38] p-1.5 rounded-md border border-slate-200 dark:border-slate-800">
                      <span className="font-bold text-slate-800 dark:text-slate-200 text-[10.5px]">{mName}</span>
                      <div className="flex items-center gap-1.5 font-mono text-[10.5px]">
                        <span className="font-bold text-emerald-600 dark:text-emerald-400 tabular-nums">{fmtNum(mVal.attributed_revenue)} {currLabel}</span>
                        <span className="text-slate-400">({fmtNum(mVal.attributed_orders)})</span>
                        <span className={`text-[9px] px-1 py-0.2 rounded font-bold ${mVal.data_source === 'Actual' ? 'bg-emerald-500/10 text-emerald-600 dark:text-emerald-300' : 'bg-amber-500/10 text-amber-600 dark:text-amber-300'}`}>
                          {mVal.data_source}
                        </span>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

export default MarketingProductsAI;
