import React from 'react';
import { ORDER_STATUSES } from '../../../config/constants.js';

// src/features/orders/components/OrdersFilterBar.jsx

export function OrdersFilterBar({
  search,
  setSearch,
  statusFilter,
  setStatusFilter,
  deliveryDateFilter,
  setDeliveryDateFilter,
  count = 0,
  stats = {},
}) {
  const statuses = Array.isArray(ORDER_STATUSES) ? ORDER_STATUSES : [];
  const quickFilters = [
    { id: 'الكل', label: 'الكل', badge: Number(stats.totalOrders ?? count ?? 0) },
    { id: '__in_progress__', label: 'قيد التفصيل', badge: Number(stats.inProgressCount ?? 0) },
    { id: '__ready__', label: 'جاهز للتسليم', badge: Number(stats.readyCount ?? 0) },
    { id: '__delivered__', label: 'تم التسليم', badge: Number(stats.deliveredCount ?? 0) },
  ];
  const selectValue = String(statusFilter || 'الكل').startsWith('__') ? 'الكل' : (statusFilter || 'الكل');

  return (
    <div className="space-y-3 pb-3 border-b" style={{ borderColor: 'var(--lp-ws-border)' }}>
      <div className="flex flex-wrap items-center justify-between gap-2.5">
        <div className="flex items-center gap-1.5 flex-wrap">
          {quickFilters.map((qf) => {
            const active = statusFilter === qf.id;
            return (
              <button
                key={qf.id}
                type="button"
                onClick={() => setStatusFilter && setStatusFilter(qf.id)}
                className={`no-lift h-7 px-3 rounded-full text-[11px] font-bold flex items-center gap-1.5 transition cursor-pointer border ${
                  active ? 'lp-brand-active shadow-2xs' : 'lp-crm-btn-secondary'
                }`}
              >
                <span>{qf.label}</span>
                <span className={`text-[9.5px] px-1.5 py-0.2 rounded-full font-mono tabular-nums ${active ? 'bg-white text-fuchsia-800 dark:bg-pink-900/70 dark:text-pink-100' : 'bg-slate-200/80 dark:bg-white/10'}`}>
                  {qf.badge.toLocaleString('en-US')}
                </span>
              </button>
            );
          })}
        </div>

        <div className="flex items-center gap-2 flex-wrap w-full md:w-auto">
          <select
            value={selectValue}
            onChange={(e) => setStatusFilter && setStatusFilter(e.target.value)}
            className="h-9 px-3 rounded-xl border text-xs font-semibold outline-none"
          >
            <option value="الكل">جميع الحالات التفصيلية</option>
            {statuses.map((st) => (
              <option key={st} value={st}>{st}</option>
            ))}
          </select>

          {setDeliveryDateFilter && (
            <div className="relative">
              <input
                type="date"
                lang="en-GB"
                dir="ltr"
                value={deliveryDateFilter || ''}
                onChange={(e) => setDeliveryDateFilter(e.target.value)}
                className="h-9 px-2.5 rounded-xl border text-xs font-medium outline-none"
                title="فلترة بموعد التسليم"
              />
              {deliveryDateFilter && (
                <button
                  type="button"
                  onClick={() => setDeliveryDateFilter('')}
                  className="no-lift absolute left-1 top-1/2 -translate-y-1/2 text-[10px] opacity-70 hover:opacity-100 p-1 cursor-pointer"
                  title="إلغاء فلتر التاريخ"
                >
                  
                </button>
              )}
            </div>
          )}

          <div className="relative flex-1 md:w-60">
            <input
              value={search}
              onChange={(e) => setSearch && setSearch(e.target.value)}
              placeholder="ابحث برقم الطلب أو العميل..."
              className="pl-7 pr-8 h-9 rounded-xl border text-xs font-medium w-full outline-none"
            />
            <span className="absolute right-2.5 top-1/2 -translate-y-1/2 text-xs opacity-60 pointer-events-none"></span>
            {search && (
              <button
                type="button"
                onClick={() => setSearch && setSearch('')}
                className="no-lift absolute left-2.5 top-1/2 -translate-y-1/2 text-xs opacity-70 hover:opacity-100 cursor-pointer"
              >
                
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

export default OrdersFilterBar;
