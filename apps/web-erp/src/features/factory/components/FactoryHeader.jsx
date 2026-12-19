import React from 'react';
import { resolveRoleFlags } from '../../../config/rbac.js';
import { getActiveStoredUser } from '../../../services/api/eco1Api.js';

export function FactoryHeader({
  currentUser, factory = [], stages = [], activeMainTab = 'pipeline', setActiveMainTab,
  alterationsList = [], fetchAlterations, onOpenScanModal,
  onToggleOrderForm, onOpenNewOrder, showOrderForm, stageFilter = 'الكل', setStageFilter
}) {
  const { isAdmin, isAccountant, isWorkshopMgr } = resolveRoleFlags(getActiveStoredUser(currentUser)?.role);
  const canVariance = isAdmin || isAccountant || isWorkshopMgr;
  const activeAlt = (alterationsList || []).filter(a => a.status !== 'completed').length;
  const activeFactory = (factory || []).filter(f => {
    if (!f) return false;
    const st = String(f.status || f.production_status || '').toLowerCase();
    const sg = String(f.stage || '');
    return !st.includes('deliver') && !st.includes('مسلم') && !sg.includes('تم التسليم') && !sg.includes('مسلّم');
  });

  const isDone = (f) => {
    const st = String(f.status || f.production_status || '').toLowerCase();
    const sg = String(f.stage || '');
    return !st.includes('deliver') && !st.includes('مسلم') && !sg.includes('تم التسليم') && !sg.includes('مسلّم') && (sg.includes('جاهز') || Number(f.progress) >= 100);
  };

  const stageCards = [
    { key: 'قص', label: 'قص وتحضير', count: activeFactory.filter(f => (f.stage || '').includes('قص')).length, color: 'text-amber-600 dark:text-amber-400', ring: 'border-amber-400 bg-amber-50/50 dark:bg-amber-950/30', icon: 'M14.121 14.121L19 19m-7-7l7-7m-7 7l-2.879 2.879a3 3 0 11-4.242-4.242 3 3 0 014.242 0L12 12zm0 0L9.121 9.121a3 3 0 10-4.242 4.242 3 3 0 004.242 0L12 12z' },
    { key: 'خياطة', label: 'خياطة وتجميع', count: activeFactory.filter(f => (f.stage || '').includes('خياطة')).length, color: 'text-teal-600 dark:text-teal-400', ring: 'border-teal-400 bg-teal-50/50 dark:bg-teal-950/30', icon: 'M16 4v16M8 4v16M4 8h16M4 16h16' },
    { key: 'تطريز', label: 'تطريز وشك', count: activeFactory.filter(f => (f.stage || '').includes('تطريز') || (f.stage || '').includes('شك')).length, color: 'text-indigo-600 dark:text-indigo-400', ring: 'border-indigo-400 bg-indigo-50/50 dark:bg-indigo-950/30', icon: 'M5 3v4M3 5h4M6 17v4m-2-2h4m5-16l2.286 6.857L21 12l-5.714 2.143L13 21l-2.286-6.857L5 12l5.714-2.143L13 3z' },
    { key: 'فحص', label: 'تشطيب وفحص', count: activeFactory.filter(f => (f.stage || '').includes('فحص') || (f.stage || '').includes('تشطيب')).length, color: 'text-sky-600 dark:text-sky-400', ring: 'border-sky-400 bg-sky-50/50 dark:bg-sky-950/30', icon: 'M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z' },
    { key: 'جاهز', label: 'جاهز للتسليم', count: activeFactory.filter(isDone).length, color: 'text-emerald-600 dark:text-emerald-400', ring: 'border-emerald-400 bg-emerald-50/50 dark:bg-emerald-950/30', icon: 'M5 13l4 4L19 7' }
  ];

  const handleStageClick = (kw) => {
    if (typeof setStageFilter !== 'function') return;
    const target = (stages || []).find(s => String(s).includes(kw)) || kw;
    setStageFilter(stageFilter === target ? 'الكل' : target);
  };

  const tabCls = (active) => `h-7 px-3.5 text-[11px] font-bold rounded-full flex items-center gap-1.5 transition cursor-pointer shrink-0 border ${
    active
      ? 'lp-brand-active bg-rose-50 text-rose-800 border-rose-200 dark:bg-pink-950/60 dark:text-pink-200 dark:border-pink-800/70 shadow-2xs'
      : 'border-transparent text-slate-700 dark:text-slate-300 hover:bg-white dark:hover:bg-slate-700/70'
  }`;

  return (
    <div className="shrink-0 space-y-2 select-none text-right" dir="rtl">
      <div className="lp-crm-portal-card min-h-[48px] py-2 px-4 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-[20px] flex flex-wrap sm:flex-nowrap items-center justify-between gap-2.5 shrink-0">
        <div className="flex items-center gap-2.5 min-w-0">
          <div className="text-[13px] font-extrabold text-slate-900 dark:text-slate-100 flex items-center gap-2.5 min-w-0">
            <span className="lp-mini-medallion w-8 h-8 rounded-full shrink-0 flex items-center justify-center">
              <svg className="w-4 h-4 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M19 11H5m14 0a2 2 0 012 2v6a2 2 0 01-2 2H5a2 2 0 01-2-2v-6a2 2 0 012-2m14 0V9a2 2 0 00-2-2M5 11V9a2 2 0 012-2m0 0V5a2 2 0 012-2h6a2 2 0 012 2v2M7 7h10" />
              </svg>
            </span>
            <span className="truncate">خطوط التصنيع والتشغيل</span>
          </div>
          <span className="lp-crm-kpi-chip text-[10.5px] bg-rose-50 text-rose-700 border-rose-200 dark:bg-pink-950/70 dark:text-pink-300 font-bold px-2.5 py-0.5 rounded-full border dark:border-pink-800/60 font-mono tabular-nums shrink-0">
            {activeFactory.length.toLocaleString('en-US')} بالورشة
          </span>
        </div>

        <div className="flex items-center gap-2 flex-wrap justify-end shrink-0">
          <div className="flex items-center gap-1 bg-slate-100 dark:bg-slate-800/90 p-1 rounded-full border border-slate-200 dark:border-slate-700 shrink-0">
            <button type="button" onClick={() => setActiveMainTab && setActiveMainTab('pipeline')} className={tabCls(activeMainTab === 'pipeline')}>
              <svg className="w-3.5 h-3.5 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M4 6h16M4 10h16M4 14h16M4 18h16" /></svg>
              <span>التشغيل</span>
            </button>
            <button type="button" onClick={() => setActiveMainTab && setActiveMainTab('analytics')} className={tabCls(activeMainTab === 'analytics')}>
              <svg className="w-3.5 h-3.5 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z" /></svg>
              <span>التحليلات</span>
            </button>
            <button type="button" onClick={() => { setActiveMainTab && setActiveMainTab('alterations'); fetchAlterations && fetchAlterations(); }} className={tabCls(activeMainTab === 'alterations')}>
              <svg className="w-3.5 h-3.5 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M14.121 14.121L19 19m-7-7l7-7m-7 7l-2.879 2.879a3 3 0 11-4.242-4.242L10.5 8.5" /></svg>
              <span>البروفات</span>
              {activeAlt > 0 && <span className="bg-rose-500 text-white px-1.5 rounded-full text-[9.5px] font-mono tabular-nums font-bold">{activeAlt}</span>}
            </button>
            {canVariance && (
              <button type="button" data-testid="factory-tab-variance" onClick={() => setActiveMainTab && setActiveMainTab('variance')} className={tabCls(activeMainTab === 'variance')}>
                <span>الهالك والانحراف</span>
              </button>
            )}
          </div>

          <button type="button" onClick={onOpenScanModal} title="مسح باركود بطاقة الفستان" className="h-8 px-3 text-[11px] font-bold bg-white hover:bg-slate-50 dark:bg-slate-800 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-200 border border-slate-200 dark:border-slate-700 rounded-full flex items-center gap-1.5 transition cursor-pointer shrink-0">
            <svg className="w-3.5 h-3.5 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M12 4v1m6 11h2m-6 0h-2v4m0-11v3m0 0h.01M12 12h4.01M16 20h4M4 12h4m12 0h.01M5 8h2a1 1 0 001-1V5a1 1 0 00-1-1H5a1 1 0 00-1 1v2a1 1 0 001 1zm12 0h2a1 1 0 001-1V5a1 1 0 00-1-1h-2a1 1 0 00-1 1v2a1 1 0 001 1zM5 20h2a1 1 0 001-1v-2a1 1 0 00-1-1H5a1 1 0 00-1 1v2a1 1 0 001 1z" /></svg>
            <span>باركود</span>
          </button>

          <button type="button" onClick={() => (onToggleOrderForm ? onToggleOrderForm() : onOpenNewOrder && onOpenNewOrder())} className="lp-brand-cta h-8 px-3.5 text-[11px] font-bold rounded-full shadow-xs flex items-center gap-1.5 transition cursor-pointer shrink-0">
            <svg className="w-3.5 h-3.5 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2.5" d="M12 4v16m8-8H4" /></svg>
            <span>أمر تشغيل</span>
          </button>
        </div>
      </div>

      {activeMainTab === 'pipeline' && !showOrderForm && (
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-2 shrink-0">
          {stageCards.map(sc => {
            const isSel = stageFilter !== 'الكل' && String(stageFilter || '').includes(sc.key);
            return (
              <button key={sc.key} type="button" onClick={() => handleStageClick(sc.key)} className={`py-2 px-3 rounded-2xl border flex items-center justify-between whitespace-nowrap transition cursor-pointer ${isSel ? sc.ring : 'bg-white dark:bg-slate-900 border-slate-200 dark:border-slate-800 hover:border-slate-300 dark:hover:border-slate-700'}`}>
                <div className="flex items-center gap-2 min-w-0">
                  <svg className={`w-4 h-4 shrink-0 ${sc.color}`} fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d={sc.icon} /></svg>
                  <span className="text-[11.5px] font-bold text-slate-700 dark:text-slate-200 truncate">{sc.label}</span>
                </div>
                <span className={`text-[12px] font-extrabold font-mono tabular-nums ${sc.color}`}>
                  {sc.count} <span className="text-[10px] font-medium text-slate-500 dark:text-slate-400">طلب</span>
                </span>
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
}

export default FactoryHeader;
