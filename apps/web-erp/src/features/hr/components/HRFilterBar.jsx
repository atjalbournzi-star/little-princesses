import React from 'react';

export function HRFilterBar({
  searchQuery, setSearchQuery,
  roleFilter, setRoleFilter,
  statusFilter, setStatusFilter,
  onOpenAddModal, totalEmployees = 0, jobRoles = [], employees = []
}) {
  const selectCls = 'h-8 px-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-[#0F172A] text-[11px] font-semibold text-slate-800 dark:text-white outline-none transition cursor-pointer';

  const filterRoleOptions = React.useMemo(() => {
    const map = new Map();
    (jobRoles || []).forEach((r) => { if (r && r.role_name) map.set(r.role_name, r.display_name || r.role_name); });
    (employees || []).forEach((e) => { if (e && e.role && !map.has(e.role)) map.set(e.role, e.role); });
    return Array.from(map.entries()).map(([value, label]) => ({ value, label }));
  }, [jobRoles, employees]);

  return (
    <div className="lp-crm-portal-card py-2 px-3.5 bg-white dark:bg-slate-900/90 border border-slate-200 dark:border-slate-800 rounded-[20px] flex flex-wrap items-center justify-between gap-2 select-none">
      <div className="relative flex-1 min-w-[200px] max-w-sm">
        <input
          type="text" value={searchQuery} onChange={(e) => setSearchQuery(e.target.value)}
          placeholder="ابحث باسم الموظف أو رقم الهاتف..."
          className="w-full h-8 pr-8 pl-7 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-[#0F172A] text-xs font-medium text-slate-900 dark:text-white placeholder:text-slate-400 outline-none transition text-right"
          dir="rtl"
        />
        <svg className="w-3.5 h-3.5 absolute right-2.5 top-1/2 -translate-y-1/2 text-slate-400 pointer-events-none" fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
        </svg>
        {searchQuery && (
          <button type="button" onClick={() => setSearchQuery('')} className="absolute left-2 top-1/2 -translate-y-1/2 text-xs text-slate-400 hover:text-slate-700 dark:hover:text-white cursor-pointer">✕</button>
        )}
      </div>

      <div className="flex items-center gap-1.5 flex-wrap">
        <select value={roleFilter} onChange={(e) => setRoleFilter(e.target.value)} className={selectCls}>
          <option value="all">جميع الأقسام ({totalEmployees})</option>
          {filterRoleOptions.map((opt) => <option key={opt.value} value={opt.value}>{opt.label}</option>)}
        </select>
        <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} className={selectCls}>
          <option value="all">كل الحالات</option>
          <option value="نشط">نشط فقط</option>
          <option value="موقوف">موقوف مؤقتاً</option>
        </select>
        {onOpenAddModal && (
          <button type="button" onClick={onOpenAddModal} className="lp-brand-cta no-lift h-8 px-3.5 rounded-full text-[11px] font-bold transition flex items-center gap-1.5 cursor-pointer whitespace-nowrap shadow-xs">
            <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2.4" d="M12 4v16m8-8H4" /></svg>
            <span>إضافة موظف</span>
          </button>
        )}
      </div>
    </div>
  );
}
export default HRFilterBar;
