import React from 'react';

export function FeedbackFilterBar({
  activeTab = 'qc_station', setActiveTab, search = '', setSearch, filterStatus = 'all', setFilterStatus
}) {
  const tabs = [
    { id: 'qc_station', label: 'محطة الفحص الفني', d: 'M9 12l2 2 4-4m5.618-4.016A11.955 11.955 0 0112 2.944a11.955 11.955 0 01-8.618 3.04A12.02 12.02 0 003 9c0 5.591 3.824 10.29 9 11.622 5.176-1.332 9-6.03 9-11.622 0-1.042-.133-2.052-.382-3.016z' },
    { id: 'inspections', label: 'سجل الفحص والعيوب', d: 'M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2m-3 7h3m-3 4h3m-6-4h.01M9 16h.01' },
    { id: 'team', label: 'أداء الكادر والورشة', d: 'M12 4.354a4 4 0 110 5.292M15 21H3v-1a6 6 0 0112 0v1zm0 0h6v-1a6 6 0 00-9-5.197M13 7a4 4 0 11-8 0 4 4 0 018 0z' },
    { id: 'complaints', label: 'الشكاوى', d: 'M12 9v2m0 4h.01M10.29 3.86L1.82 18a2 2 0 001.71 3h16.94a2 2 0 001.71-3L13.71 3.86a2 2 0 00-3.42 0z' },
    { id: 'returns', label: 'المرتجعات', d: 'M3 10h10a8 8 0 018 8v2M3 10l6 6m-6-6l6-6' },
    { id: 'capa', label: 'خطط CAPA', d: 'M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z' },
    { id: 'materials', label: 'الخامات والموردين', d: 'M20 7l-8-4-8 4m16 0l-8 4m8-4v10l-8 4m0-10L4 7m8 4v10M4 7v10l8 4' },
  ];

  return (
    <div className="space-y-2 select-none" dir="rtl">
      <div className="flex items-center justify-between flex-wrap gap-2">
        <div className="flex items-center gap-1 bg-slate-100 dark:bg-slate-800/90 p-1 rounded-full border border-slate-200 dark:border-slate-700 overflow-x-auto max-w-full">
          {tabs.map(t => (
            <button key={t.id} type="button" onClick={() => setActiveTab(t.id)} className={`h-7 px-3.5 rounded-full text-[11px] font-bold transition flex items-center gap-1.5 whitespace-nowrap cursor-pointer border shrink-0 ${activeTab === t.id ? 'lp-brand-active bg-rose-50 text-rose-800 border-rose-200 dark:bg-pink-950/60 dark:text-pink-200 dark:border-pink-800/70 shadow-2xs' : 'border-transparent text-slate-700 dark:text-slate-300 hover:bg-white dark:hover:bg-slate-700/70'}`}>
              <svg className="w-3.5 h-3.5 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d={t.d} /></svg>
              <span>{t.label}</span>
            </button>
          ))}
        </div>

        {setSearch && activeTab !== 'qc_station' && (
          <div className="flex items-center gap-2 flex-wrap">
            <div className="relative w-56 sm:w-64">
              <input type="text" value={search} onChange={e => setSearch(e.target.value)} placeholder="البحث في السجلات..." className="w-full h-8 pr-8 pl-3 rounded-full border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-900 dark:text-white text-[11px] outline-none" />
              <svg className="w-3.5 h-3.5 text-slate-400 absolute right-2.5 top-2.5" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" /></svg>
            </div>
            {setFilterStatus && (
              <select value={filterStatus} onChange={e => setFilterStatus(e.target.value)} className="h-8 px-3 rounded-full border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-[11px] font-bold text-slate-700 dark:text-slate-200 outline-none cursor-pointer">
                <option value="all">جميع الحالات</option>
                <option value="active">نشط / معتمد</option>
                <option value="pending">قيد المعالجة</option>
                <option value="closed">مغلق / مكتمل</option>
              </select>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

export default FeedbackFilterBar;
