import React from 'react';

export function AccountsHeader({
  searchTerm, setSearchTerm,
  filterType, onFilterTypeChange,
  maxDepthFilter, onMaxDepthChange,
  viewMode, setViewMode,
  onExpandAll, onCollapseAll,
  onAddAccount, onAddMain, onAuditLog,
  accountsCount = 0, groupCount = 0, postingCount = 0
}) {
  const handleAdd = onAddAccount || onAddMain;
  const kpiCard = 'lp-crm-kpi-card w-full text-right rounded-[20px] border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 px-3.5 py-2.5 min-h-[66px] transition-all flex items-center justify-between gap-2.5 min-w-0';
  const kpiIcon = 'lp-crm-kpi-icon w-8 h-8 rounded-full flex items-center justify-center shrink-0';
  const chipCls = 'lp-crm-kpi-chip px-2 py-0.5 rounded-full text-[10px] font-bold border bg-slate-50 dark:bg-slate-800 text-slate-700 dark:text-slate-200 border-slate-200 dark:border-slate-700 shrink-0';
  const ctlCls = 'h-8 px-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950 text-[11px] font-semibold text-slate-800 dark:text-slate-200 outline-none cursor-pointer transition';

  return (
    <div className="shrink-0 space-y-2.5 select-none" dir="rtl">
      <div className="lp-crm-portal-card min-h-[48px] py-2 px-4 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-[20px] flex flex-wrap sm:flex-nowrap items-center justify-between gap-2.5 shrink-0">
        <div className="flex items-center gap-2.5 min-w-0">
          <div className="text-[13px] font-extrabold text-slate-900 dark:text-slate-100 flex items-center gap-2.5 min-w-0">
            <span className="lp-mini-medallion w-8 h-8 rounded-full shrink-0 flex items-center justify-center">
              <svg className="w-4 h-4 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M3 7v10a2 2 0 002 2h14a2 2 0 002-2V9a2 2 0 00-2-2h-6l-2-2H5a2 2 0 00-2 2z" />
              </svg>
            </span>
            <span className="truncate">شجرة الحسابات والدليل المالي</span>
          </div>
          <span className="lp-crm-kpi-chip text-[10.5px] bg-rose-50 text-rose-700 border-rose-200 dark:bg-pink-950/70 dark:text-pink-300 font-bold px-2.5 py-0.5 rounded-full border dark:border-pink-800/60 font-mono tabular-nums shrink-0">
            {accountsCount.toLocaleString('en-US')} حساب
          </span>
        </div>

        <div className="flex items-center gap-2 shrink-0 flex-wrap">
          <div className="flex items-center gap-1 bg-slate-100 dark:bg-slate-800/90 p-1 rounded-full border border-slate-200 dark:border-slate-700">
            <button type="button" onClick={() => setViewMode('tree')} className={`h-7 px-3 text-[11px] font-bold rounded-full flex items-center gap-1.5 transition cursor-pointer border ${viewMode === 'tree' ? 'lp-brand-active bg-rose-50 text-rose-800 border-rose-200 dark:bg-pink-950/60 dark:text-pink-200 dark:border-pink-800/70 shadow-2xs' : 'border-transparent text-slate-700 dark:text-slate-300 hover:bg-white dark:hover:bg-slate-700/70'}`}>
              <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M3 7v10a2 2 0 002 2h14a2 2 0 002-2V9a2 2 0 00-2-2h-6l-2-2H5a2 2 0 00-2 2z" /></svg>
              <span>شجري</span>
            </button>
            <button type="button" onClick={() => setViewMode('table')} className={`h-7 px-3 text-[11px] font-bold rounded-full flex items-center gap-1.5 transition cursor-pointer border ${viewMode === 'table' ? 'lp-brand-active bg-rose-50 text-rose-800 border-rose-200 dark:bg-pink-950/60 dark:text-pink-200 dark:border-pink-800/70 shadow-2xs' : 'border-transparent text-slate-700 dark:text-slate-300 hover:bg-white dark:hover:bg-slate-700/70'}`}>
              <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M4 6h16M4 10h16M4 14h16M4 18h16" /></svg>
              <span>جدول</span>
            </button>
          </div>
          <button type="button" onClick={onAuditLog} title="سجل التعديلات المحاسبية" className="lp-crm-btn-secondary no-lift h-8 px-3 text-[11px] font-bold bg-white dark:bg-slate-900 text-slate-700 dark:text-slate-200 border border-slate-200 dark:border-slate-700 rounded-full flex items-center gap-1.5 cursor-pointer">
            <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" /></svg>
            <span className="hidden sm:inline">السجل</span>
          </button>
          <button type="button" onClick={handleAdd} className="lp-brand-cta no-lift h-8 px-3.5 text-[11px] font-bold rounded-full shadow-xs flex items-center gap-1.5 cursor-pointer">
            <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2.4" d="M12 4v16m8-8H4" /></svg>
            <span>إضافة حساب</span>
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5 shrink-0">
        <div className={kpiCard}>
          <div className="flex items-center gap-2.5 min-w-0">
            <span className={kpiIcon}><svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M19 11H5m14 0a2 2 0 012 2v6a2 2 0 01-2 2H5a2 2 0 01-2-2v-6a2 2 0 012-2m14 0V9a2 2 0 00-2-2M5 11V9a2 2 0 012-2m0 0V5a2 2 0 012-2h6a2 2 0 012 2v2M7 7h10" /></svg></span>
            <span className="text-xs font-bold text-slate-700 dark:text-slate-200 truncate">إجمالي الحسابات</span>
          </div>
          <div className="flex items-center gap-1.5 shrink-0">
            <span className="lp-crm-kpi-value text-sm font-extrabold text-slate-900 dark:text-white font-mono tabular-nums">{accountsCount.toLocaleString('en-US')}</span>
            <span className={chipCls}>حساب</span>
          </div>
        </div>
        <div className={kpiCard}>
          <div className="flex items-center gap-2.5 min-w-0">
            <span className={kpiIcon}><svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M3 7v10a2 2 0 002 2h14a2 2 0 002-2V9a2 2 0 00-2-2h-6l-2-2H5a2 2 0 00-2 2z" /></svg></span>
            <span className="text-xs font-bold text-slate-700 dark:text-slate-200 truncate">حسابات تجميعية</span>
          </div>
          <div className="flex items-center gap-1.5 shrink-0">
            <span className="lp-crm-kpi-value text-sm font-extrabold text-slate-900 dark:text-white font-mono tabular-nums">{groupCount.toLocaleString('en-US')}</span>
            <span className={chipCls}>رئيسي</span>
          </div>
        </div>
        <div className={kpiCard}>
          <div className="flex items-center gap-2.5 min-w-0">
            <span className={kpiIcon}><svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" /></svg></span>
            <span className="text-xs font-bold text-slate-700 dark:text-slate-200 truncate">حسابات حركة</span>
          </div>
          <div className="flex items-center gap-1.5 shrink-0">
            <span className="lp-crm-kpi-value text-sm font-extrabold text-slate-900 dark:text-white font-mono tabular-nums">{postingCount.toLocaleString('en-US')}</span>
            <span className={chipCls}>فرعي</span>
          </div>
        </div>
        <div className={kpiCard}>
          <div className="flex items-center gap-2.5 min-w-0">
            <span className={kpiIcon}><svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M4 6h16M4 12h10M4 18h6" /></svg></span>
            <span className="text-xs font-bold text-slate-700 dark:text-slate-200 truncate">هيكل الدليل</span>
          </div>
          <div className="flex items-center gap-1.5 shrink-0">
            <span className="lp-crm-kpi-value text-sm font-extrabold text-slate-900 dark:text-white font-mono tabular-nums">5</span>
            <span className={chipCls}>مستويات</span>
          </div>
        </div>
      </div>

      <div className="lp-crm-portal-card py-2 px-3.5 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-[20px] flex flex-wrap items-center justify-between gap-2">
        <div className="relative flex-1 min-w-[180px] max-w-sm">
          <input type="text" value={searchTerm} onChange={(e) => setSearchTerm(e.target.value)} placeholder="ابحث بكود الحساب أو الاسم..." className="w-full h-8 pl-7 pr-8 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950 text-xs font-medium text-slate-900 dark:text-white outline-none transition" />
          <svg className="w-3.5 h-3.5 absolute right-2.5 top-1/2 -translate-y-1/2 text-slate-400 pointer-events-none" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" /></svg>
          {searchTerm && <button type="button" onClick={() => setSearchTerm('')} className="absolute left-2 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-700 text-[10px] cursor-pointer">✕</button>}
        </div>
        <div className="flex items-center gap-1.5 flex-wrap">
          <select value={maxDepthFilter} onChange={(e) => onMaxDepthChange(e.target.value)} className={ctlCls} title="تصفية مستوى التفرع الشجري">
            <option value="ALL">جميع المستويات</option>
            <option value="1">المستوى 1 (رئيسي)</option>
            <option value="2">حتى المستوى 2 (عام)</option>
            <option value="3">حتى المستوى 3 (مساعد)</option>
            <option value="4">حتى المستوى 4 (فرعي)</option>
          </select>
          <select value={filterType} onChange={(e) => onFilterTypeChange(e.target.value)} className={ctlCls} title="تصفية حسب نوع الحساب">
            <option value="ALL">جميع الأنواع</option>
            <option value="أصول">الأصول</option>
            <option value="خصوم">الخصوم</option>
            <option value="حقوق ملكية">حقوق الملكية</option>
            <option value="إيرادات">الإيرادات</option>
            <option value="مصروفات">المصروفات</option>
          </select>
          <button type="button" onClick={onExpandAll} className="lp-crm-btn-secondary no-lift h-8 px-3 rounded-full border border-slate-200 dark:border-slate-700 text-[11px] font-bold flex items-center gap-1 cursor-pointer">
            <span>فتح الكل</span>
          </button>
          <button type="button" onClick={onCollapseAll} className="lp-crm-btn-secondary no-lift h-8 px-3 rounded-full border border-slate-200 dark:border-slate-700 text-[11px] font-bold flex items-center gap-1 cursor-pointer">
            <span>إغلاق الكل</span>
          </button>
        </div>
      </div>
    </div>
  );
}
export const AccountsToolbar = AccountsHeader;
export default AccountsHeader;
