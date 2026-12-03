// CustomerEmptyState.jsx — Dynamic Empty State Card (Zero Backend Records vs Filter Mismatch)
import React from 'react';
import { EnterpriseIcons } from '../../../components/icons/EnterpriseDuotoneIcons.jsx';

export function CustomerEmptyState({ totalCount = 0, onOpenAddCustomer, onClearFilters }) {
  const UserPlusIcon = EnterpriseIcons.UserPlus;

  if (totalCount === 0) {
    return (
      <div
        data-testid="customers-empty-zero"
        className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#111C38] p-10 text-center flex flex-col items-center justify-center gap-3 select-none"
      >
        <div className="w-12 h-12 rounded-2xl bg-rose-50 dark:bg-slate-800/80 text-fuchsia-700 dark:text-pink-400 border border-rose-100 dark:border-slate-700 flex items-center justify-center">
          <UserPlusIcon className="w-6 h-6" />
        </div>
        <div className="space-y-1 max-w-sm">
          <h3 className="text-sm font-bold text-slate-900 dark:text-white">لا يوجد عملاء مسجلون بعد</h3>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            ابدأ بإضافة أول عميل لتسجيل المقاسات وإدارة الطلبات وسندات العربون مباشرة.
          </p>
        </div>
        {onOpenAddCustomer && (
          <button
            type="button"
            data-testid="customers-empty-add-btn"
            onClick={onOpenAddCustomer}
            className="lp-brand-cta h-9 px-4 text-xs font-bold dark:bg-rose-600 dark:hover:bg-rose-700 text-white rounded-lg shadow-sm flex items-center gap-1.5 transition cursor-pointer"
          >
            <UserPlusIcon className="w-4 h-4 shrink-0" />
            <span>+ إضافة عميل جديد</span>
          </button>
        )}
      </div>
    );
  }

  return (
    <div
      data-testid="customers-empty-filtered"
      className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#111C38] p-8 text-center flex flex-col items-center justify-center gap-2.5 select-none"
    >
      <div className="w-10 h-10 rounded-xl bg-slate-50 dark:bg-slate-800/80 text-slate-500 dark:text-slate-400 flex items-center justify-center text-lg">
        <EnterpriseIcons.SearchEmpty className="w-5 h-5" />
      </div>
      <div className="space-y-1">
        <h3 className="text-xs font-bold text-slate-900 dark:text-white">لا يوجد عملاء يطابقون معايير البحث الحالية</h3>
        <p className="text-[11px] text-slate-500 dark:text-slate-400">جرّب تعديل كلمة البحث أو مسح الفلاتر لعرض جميع العملاء ({totalCount})</p>
      </div>
      {onClearFilters && (
        <button
          type="button"
          data-testid="customers-clear-filters-btn"
          onClick={onClearFilters}
          className="h-8 px-3.5 text-xs font-bold rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-700 dark:text-slate-200 hover:bg-slate-50 dark:hover:bg-slate-700 transition cursor-pointer"
        >
          مسح الفلاتر
        </button>
      )}
    </div>
  );
}

if (typeof window !== 'undefined') {
  window.CustomerEmptyState = CustomerEmptyState;
}

export default CustomerEmptyState;
