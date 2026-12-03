// TopbarQuickActions.jsx — Persistent RBAC-Gated Quick Action Buttons in Top Header Bar
import React from 'react';
import { UiIcons } from '../icons/UiIcons.jsx';
import { canCreateCustomer, canCreateOrder } from '../../config/rbac.js';

export function TopbarQuickActions({ currentUser, setActiveTab, onOpenQuickAddCustomer }) {
  const showAddCustomer = canCreateCustomer(currentUser);
  const showAddOrder = canCreateOrder(currentUser);

  if (!showAddCustomer && !showAddOrder) return null;

  const UserPlusIcon = UiIcons.UserPlus;

  return (
    <div className="flex items-center gap-1 shrink-0">
      {showAddCustomer && (
        <button
          type="button"
          data-testid="topbar-quick-add-customer"
          onClick={() => onOpenQuickAddCustomer && onOpenQuickAddCustomer()}
          className="lp-topbar-quick-btn lp-topbar-btn h-[26px] px-2 text-[10.5px] sm:text-[11px] font-bold bg-white/20 hover:bg-white/30 text-white border border-white/35 dark:bg-slate-900 dark:hover:bg-slate-800 dark:text-slate-100 dark:border-slate-700 rounded-md flex items-center gap-1 transition-all cursor-pointer whitespace-nowrap shrink-0"
          title="إضافة عميل جديد"
          aria-label="إضافة عميل جديد"
        >
          <UserPlusIcon className="w-3 h-3 shrink-0" />
          <span className="hidden sm:inline">+ عميل جديد</span>
          <span className="sm:hidden">+ عميل</span>
        </button>
      )}
      {showAddOrder && (
        <button
          type="button"
          data-testid="topbar-quick-add-order"
          onClick={() => setActiveTab && setActiveTab('orders')}
          className="lp-topbar-order-btn h-[26px] px-2.5 text-[10.5px] sm:text-[11px] font-bold bg-white hover:bg-rose-50 text-rose-700 border border-white/90 shadow-xs dark:bg-rose-600 dark:hover:bg-rose-700 dark:text-white dark:border-transparent dark:font-semibold rounded-md flex items-center gap-1 transition-all cursor-pointer whitespace-nowrap shrink-0"
          title="إنشاء طلب مبيعات جديد"
          aria-label="إنشاء طلب مبيعات جديد"
        >
          <span>+</span>
          <span className="hidden sm:inline">طلب بيع</span>
        </button>
      )}
    </div>
  );
}

if (typeof window !== 'undefined') {
  window.LayoutTopbarQuickActions = TopbarQuickActions;
}

export default TopbarQuickActions;
