import React from 'react';

export const MARKETING_HUBS = [
  { id: 'campaigns_hub', label: 'الحملات والمحتوى', tabs: [{ id: 'ads', label: 'الحملات الإعلانية' }, { id: 'content', label: 'المحتوى والمنشورات' }] },
  { id: 'command_hub', label: 'القيادة والتقارير', tabs: [{ id: 'command_center', label: 'مركز القيادة KPIs' }, { id: 'daily_brief', label: 'الموجز اليومي' }] },
  { id: 'customers_hub', label: 'العملاء والتفاعل', tabs: [{ id: 'nlp_intent', label: 'التعليقات والمحادثات' }, { id: 'customer_intel', label: 'ذكاء العملاء' }] },
  { id: 'ai_hub', label: 'الذكاء والتحليلات AI', tabs: [{ id: 'products_ai', label: 'تحليلات المنتجات' }, { id: 'recs_weights', label: 'التوصيات والأوزان' }, { id: 'ai_chat', label: 'مساعد AI' }] },
  { id: 'integrations_hub', label: 'المنصات والربط', tabs: [{ id: 'platforms', label: 'المنصات' }, { id: 'matrix', label: 'مصفوفة القدرات' }, { id: 'webhooks', label: 'Webhooks' }] },
];

const TIMEFRAMES = [{ id: 'today', label: 'اليوم' }, { id: '7d', label: '7 أيام' }, { id: '30d', label: '30 يوم' }, { id: '90d', label: '90 يوم' }];

export function MarketingHeader({ activeTab, setActiveTab, timeframe, setTimeframe, platformsData = [], userPermissions, loading, onSync, onOpenExport }) {
  const activeHub = MARKETING_HUBS.find((h) => h.tabs.some((t) => t.id === activeTab)) || MARKETING_HUBS[0];
  const connectedCount = (platformsData || []).filter((p) => p.status === 'connected').length;
  const totalPlatforms = (platformsData || []).length;

  return (
    <div className="shrink-0 space-y-2 select-none" dir="rtl">
      <div className="lp-crm-portal-card min-h-[48px] py-2 px-4 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-[20px] flex flex-wrap items-center justify-between gap-2.5">
        <div className="flex items-center gap-2.5 min-w-0 flex-wrap">
          <span className="lp-mini-medallion w-8 h-8 rounded-full shrink-0 flex items-center justify-center">
            <svg className="w-4 h-4 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M11 3.055A9.001 9.001 0 1020.945 13H11V3.055z" /><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M20.488 9H15V3.512A9.025 9.025 0 0120.488 9z" /></svg>
          </span>
          <span className="text-[13px] font-extrabold text-slate-900 dark:text-slate-100 truncate">التسويق ونمو الأعمال</span>
          {totalPlatforms > 0 && (
            <button type="button" onClick={() => setActiveTab('platforms')} className="lp-crm-kpi-chip text-[10.5px] bg-rose-50 text-rose-700 border-rose-200 dark:bg-pink-950/70 dark:text-pink-300 font-bold px-2.5 py-0.5 rounded-full border dark:border-pink-800/60 font-mono tabular-nums cursor-pointer shrink-0">
              {connectedCount}/{totalPlatforms} منصة متصلة
            </button>
          )}
          {userPermissions?.role && (
            <span className="hidden md:inline-flex text-[10px] font-mono font-bold text-slate-600 dark:text-slate-300 bg-slate-100 dark:bg-slate-800 px-2.5 py-0.5 rounded-full border border-slate-200 dark:border-slate-700">
              الصلاحية: {userPermissions.role}
            </span>
          )}
        </div>

        <div className="flex items-center gap-2 flex-wrap justify-end">
          <div className="flex items-center gap-0.5 bg-slate-100 dark:bg-slate-800/90 p-0.5 rounded-full border border-slate-200 dark:border-slate-700">
            {TIMEFRAMES.map((tf) => (
              <button key={tf.id} type="button" onClick={() => setTimeframe(tf.id)} className={`h-7 px-2.5 rounded-full text-[10.5px] font-bold transition cursor-pointer whitespace-nowrap border ${timeframe === tf.id ? 'lp-brand-active bg-rose-50 text-rose-800 border-rose-200 dark:bg-pink-950/60 dark:text-pink-200 dark:border-pink-800/70 shadow-2xs' : 'border-transparent text-slate-600 dark:text-slate-300 hover:bg-white dark:hover:bg-slate-700/70'}`}>{tf.label}</button>
            ))}
          </div>
          <button type="button" onClick={onSync} disabled={loading} className="h-8 px-3 rounded-full bg-white hover:bg-slate-50 dark:bg-slate-800 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-200 border border-slate-200 dark:border-slate-700 text-[11px] font-bold flex items-center gap-1.5 transition cursor-pointer disabled:opacity-50 shrink-0">
            <svg className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" /></svg>
            <span>مزامنة</span>
          </button>
          <button type="button" onClick={onOpenExport} className="h-8 px-3 rounded-full bg-white hover:bg-slate-50 dark:bg-slate-800 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-200 border border-slate-200 dark:border-slate-700 text-[11px] font-bold flex items-center gap-1.5 transition cursor-pointer shrink-0">
            <span>تصدير</span>
          </button>
        </div>
      </div>

      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-2 flex flex-col sm:flex-row sm:items-center justify-between gap-2 shadow-xs">
        <div className="flex items-center gap-1 bg-slate-100 dark:bg-slate-800/90 p-1 rounded-full border border-slate-200 dark:border-slate-700 overflow-x-auto custom-scrollbar max-w-full">
          {MARKETING_HUBS.map((hub) => (
            <button key={hub.id} type="button" onClick={() => setActiveTab(hub.tabs[0].id)} className={`h-7 px-3.5 rounded-full text-[11px] font-bold transition whitespace-nowrap cursor-pointer shrink-0 border ${hub.id === activeHub.id ? 'lp-brand-cta border-transparent shadow-xs' : 'border-transparent text-slate-700 dark:text-slate-300 hover:bg-white dark:hover:bg-slate-700/70'}`}>{hub.label}</button>
          ))}
        </div>
        <div className="flex items-center gap-1 overflow-x-auto custom-scrollbar">
          {activeHub.tabs.map((t) => (
            <button key={t.id} type="button" onClick={() => setActiveTab(t.id)} className={`h-7 px-3 rounded-full text-[11px] font-bold transition whitespace-nowrap cursor-pointer shrink-0 border ${activeTab === t.id ? 'lp-brand-active bg-rose-50 text-rose-800 border-rose-200 dark:bg-pink-950/60 dark:text-pink-200 dark:border-pink-800/70 shadow-2xs' : 'border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800/60 text-slate-600 dark:text-slate-300 hover:bg-slate-50 dark:hover:bg-slate-700'}`}>{t.label}</button>
          ))}
        </div>
      </div>
    </div>
  );
}

export default MarketingHeader;
