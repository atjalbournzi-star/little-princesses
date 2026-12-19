import React, { useState } from 'react';
import { OrdersOpsDropdown } from './OrdersOpsDropdown.jsx';
import { resolveRoleFlags } from '../../../config/rbac.js';
import { getActiveStoredUser } from '../../../services/api/eco1Api.js';

// src/features/orders/components/POSHeader.jsx
// الشريط الموحّد لأوامر المبيعات ونقاط البيع بنفس مقاسات وتصميم شاشة العملاء

export function POSHeader({
  activeMode = 'pos',
  setActiveMode,
  cartCount = 0,
  ordersCount = 0,
  onOpenScanDeliver,
  onOpenSizeExchange,
  onOpenNewOrder,
  isEditing = false,
  onCancelEdit,
  stats = {},
  heldCount = 0,
  onHoldOrResumeCart,
}) {
  const [isZenMode, setIsZenMode] = useState(() => {
    try { return localStorage.getItem('erp_sidebar_collapsed') === 'true'; } catch { return false; }
  });

  const toggleZenMode = () => {
    const next = !isZenMode;
    setIsZenMode(next);
    window.dispatchEvent(new CustomEvent('erp:sidebarToggle', { detail: { isCollapsed: next } }));
  };

  const totalOrders = Number(stats.totalOrders ?? ordersCount ?? 0);
  const normalizedMode = activeMode === 'pos' ? 'pos' : (activeMode === 'shipping' ? 'shipping' : 'archive');
  const { isAdmin, isAccountant } = resolveRoleFlags(getActiveStoredUser()?.role);
  const canShipping = isAdmin || isAccountant;

  return (
    <div
      className="lp-crm-portal-card min-h-[48px] py-2 px-4 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-[20px] flex flex-wrap sm:flex-nowrap items-center justify-between gap-2.5 shrink-0 select-none relative z-30 overflow-visible"
      dir="rtl"
    >
      <div className="flex items-center gap-2.5 min-w-0">
        <div className="text-[13px] font-extrabold text-slate-900 dark:text-slate-100 flex items-center gap-2.5 min-w-0">
          <span className="lp-mini-medallion w-8 h-8 rounded-full shrink-0 flex items-center justify-center">
            <svg className="w-4 h-4 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M16 11V7a4 4 0 00-8 0v4M5 9h14l1 12H4L5 9z" />
            </svg>
          </span>
          <span className="truncate">أوامر المبيعات ونقاط البيع</span>
        </div>
        <span className="lp-crm-kpi-chip text-[10.5px] bg-rose-50 text-rose-700 border-rose-200 dark:bg-pink-950/70 dark:text-pink-300 font-bold px-2.5 py-0.5 rounded-full border dark:border-pink-800/60 font-mono tabular-nums shrink-0">
          {totalOrders.toLocaleString('en-US')} طلب
        </span>
        {normalizedMode === 'pos' && onHoldOrResumeCart && (
          <button
            type="button"
            data-testid="pos-hold-resume-btn"
            onClick={onHoldOrResumeCart}
            title="اختصارات الكاشير: F2 بحث/باركود  F4 دفع  F8 تعليق/استرجاع  Esc إلغاء"
            className="hidden lg:inline-flex items-center gap-1.5 h-6 px-2.5 rounded-full border border-amber-200 dark:border-amber-800 bg-amber-50/80 dark:bg-amber-950/40 text-amber-800 dark:text-amber-200 text-[10px] font-bold cursor-pointer"
          >
            <span>F8 تعليق/استرجاع</span>
            {heldCount > 0 && <span className="px-1.5 rounded-full bg-amber-600 text-white font-mono">{heldCount}</span>}
          </button>
        )}
      </div>

      <div className="flex items-center gap-1.5 flex-wrap shrink-0">
        {setActiveMode && (
          <div className="flex items-center gap-1 bg-slate-100 dark:bg-slate-800/90 p-1 rounded-full border border-slate-200 dark:border-slate-700 shrink-0">
            <button
              type="button"
              data-testid="orders-tab-pos"
              onClick={() => setActiveMode('pos')}
              className={`no-lift h-7 px-3.5 text-[11px] font-bold rounded-full flex items-center gap-1.5 transition cursor-pointer shrink-0 border ${
                normalizedMode === 'pos'
                  ? 'lp-brand-active bg-rose-50 text-rose-800 border-rose-200 dark:bg-pink-950/60 dark:text-pink-200 dark:border-pink-800/70 shadow-2xs'
                  : 'border-transparent text-slate-700 dark:text-slate-300 hover:bg-white dark:hover:bg-slate-700/70'
              }`}
            >
              <span>نقطة البيع</span>
              {cartCount > 0 && (
                <span className={`text-[9.5px] px-1.5 py-0.2 rounded-full font-mono tabular-nums ${normalizedMode === 'pos' ? 'bg-white text-fuchsia-800 dark:bg-pink-900/70 dark:text-pink-100' : 'bg-slate-200 dark:bg-slate-700 text-slate-700 dark:text-slate-200'}`}>
                  {cartCount}
                </span>
              )}
            </button>

            <button
              type="button"
              data-testid="orders-tab-registry"
              onClick={() => setActiveMode('archive')}
              className={`no-lift h-7 px-3.5 text-[11px] font-bold rounded-full flex items-center gap-1.5 transition cursor-pointer shrink-0 border ${
                normalizedMode === 'archive'
                  ? 'lp-brand-active bg-rose-50 text-rose-800 border-rose-200 dark:bg-pink-950/60 dark:text-pink-200 dark:border-pink-800/70 shadow-2xs'
                  : 'border-transparent text-slate-700 dark:text-slate-300 hover:bg-white dark:hover:bg-slate-700/70'
              }`}
            >
              <span>سجل الطلبات</span>
              <span className={`text-[9.5px] px-1.5 py-0.2 rounded-full font-mono tabular-nums ${normalizedMode === 'archive' ? 'bg-white text-fuchsia-800 dark:bg-pink-900/70 dark:text-pink-100' : 'bg-slate-200 dark:bg-slate-700 text-slate-700 dark:text-slate-200'}`}>
                {totalOrders.toLocaleString('en-US')}
              </span>
            </button>
            {canShipping && (
              <button
                type="button"
                data-testid="orders-tab-shipping"
                onClick={() => setActiveMode('shipping')}
                className={`no-lift h-7 px-3.5 text-[11px] font-bold rounded-full flex items-center gap-1.5 transition cursor-pointer shrink-0 border ${
                  normalizedMode === 'shipping'
                    ? 'lp-brand-active bg-rose-50 text-rose-800 border-rose-200 dark:bg-pink-950/60 dark:text-pink-200 dark:border-pink-800/70 shadow-2xs'
                    : 'border-transparent text-slate-700 dark:text-slate-300 hover:bg-white dark:hover:bg-slate-700/70'
                }`}
              >
                <span>الشحن وCOD</span>
              </button>
            )}
          </div>
        )}

        <OrdersOpsDropdown
          onOpenScanDeliver={onOpenScanDeliver}
          onOpenSizeExchange={onOpenSizeExchange}
        />

        {normalizedMode === 'archive' && onOpenNewOrder && !isEditing && (
          <button
            type="button"
            onClick={onOpenNewOrder}
            className="lp-brand-cta no-lift h-7 px-3.5 text-[11px] font-bold rounded-full flex items-center gap-1 transition cursor-pointer whitespace-nowrap shrink-0"
          >
            <span>+ طلب جديد</span>
          </button>
        )}

        {isEditing && onCancelEdit && (
          <button
            type="button"
            onClick={onCancelEdit}
            className="no-lift h-7 px-3 text-[11px] font-bold rounded-full border transition cursor-pointer whitespace-nowrap shrink-0"
            style={{ backgroundColor: 'var(--lp-ws-danger-bg)', color: 'var(--lp-ws-danger)', borderColor: 'var(--lp-ws-danger-border)' }}
          >
            إلغاء التعديل 
          </button>
        )}

        {normalizedMode === 'pos' && (
          <button
            type="button"
            onClick={toggleZenMode}
            className="lp-crm-btn-secondary no-lift w-7 h-7 rounded-full border flex items-center justify-center transition cursor-pointer shrink-0"
            title={isZenMode ? 'إظهار القائمة الجانبية' : 'وضع التركيز لتوسيع مساحة الشاشة'}
            aria-label="وضع التركيز"
          >
            <svg className="w-3.5 h-3.5 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M4 8V4m0 0h4M4 4l5 5m11-1V4m0 0h-4m4 0l-5 5M4 16v4m0 0h4m-4 0l5-5m11 5l-5-5m5 5v-4m0 4h-4" />
            </svg>
          </button>
        )}
      </div>
    </div>
  );
}

export default POSHeader;
