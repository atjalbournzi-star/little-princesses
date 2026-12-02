import React, { useState, useEffect, useRef } from 'react';
import { CurrencyService } from '../../../services/currencyService.js';

// src/features/orders/components/POSHeader.jsx
// شريط ترويسة ومؤشرات نقاط البيع والكاشير السريع بأيقونات أحادية متناغمة وتحكم مجزأ

export function POSHeader({
  activeMode = 'pos',
  setActiveMode,
  cartCount = 0,
  ordersCount = 0,
  onOpenScanDeliver,
  onOpenSizeExchange,
  stats = {},
  currencyDisplay,
}) {
  const user = window.currentUser || { full_name: 'الصالة' };
  const cashierName = user.full_name || user.username || 'الصالة';
  const currCode = CurrencyService.getActiveCurrencyDef(currencyDisplay).code || '';

  const [isZenMode, setIsZenMode] = useState(() => {
    try { return localStorage.getItem('erp_sidebar_collapsed') === 'true'; } catch (e) { return false; }
  });
  const [opsOpen, setOpsOpen] = useState(false);
  const opsRef = useRef(null);

  useEffect(() => {
    const onOutside = (e) => {
      if (opsRef.current && !opsRef.current.contains(e.target)) setOpsOpen(false);
    };
    document.addEventListener('mousedown', onOutside);
    return () => document.removeEventListener('mousedown', onOutside);
  }, []);

  const toggleZenMode = () => {
    const next = !isZenMode;
    setIsZenMode(next);
    window.dispatchEvent(new CustomEvent('erp:sidebarToggle', { detail: { isCollapsed: next } }));
  };

  const totalOrders = Number(stats.totalOrders ?? ordersCount ?? 0).toLocaleString('en-US');
  const totalSales = Number(stats.totalSales || 0).toLocaleString('en-US');
  const totalPaid = Number(stats.totalPaid || 0).toLocaleString('en-US');

  const modes = [
    { id: 'pos', label: 'كاشير', badge: cartCount > 0 ? cartCount : null },
    { id: 'ready', label: 'جاهز للتسليم', badge: Number(stats.readyCount || 0) > 0 ? stats.readyCount : null },
    { id: 'archive', label: `الأرشيف (${ordersCount})`, badge: null },
  ];

  return (
    <div className="min-h-[38px] py-1.5 px-2.5 mb-1.5 flex flex-wrap items-center justify-between gap-2 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl shrink-0 select-none shadow-xs transition-colors" dir="rtl">
      {/* Right side: Title + Cashier + Focus Mode + Segmented Control + Post-Sale Operations */}
      <div className="flex flex-wrap items-center gap-1.5 min-w-0 max-w-full">
        <span className="text-[11.5px] font-bold text-slate-800 dark:text-slate-100 flex items-center gap-1.5 shrink-0 whitespace-nowrap">
          <span className="w-6 h-6 lp-mini-medallion flex items-center justify-center shrink-0">
            <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M16 11V7a4 4 0 00-8 0v4M5 9h14l1 12H4L5 9z" />
            </svg>
          </span>
          <span>نقطة البيع السريع</span>
        </span>
        <span className="text-slate-300 dark:text-slate-700 hidden sm:inline shrink-0">|</span>
        <span className="text-[10.5px] font-mono font-bold truncate max-w-[130px] shrink-0" style={{ color: 'var(--lp-ws-success)' }}>
          الكاشير: {cashierName}
        </span>

        {/* وضع التركيز */}
        <button
          type="button"
          onClick={toggleZenMode}
          className="flex items-center gap-1 h-6.5 px-2 text-[10.5px] font-semibold rounded-lg border transition cursor-pointer whitespace-nowrap shrink-0"
          style={
            isZenMode
              ? { backgroundColor: 'var(--lp-ws-medallion-bg)', color: 'var(--lp-ws-medallion-fg)', borderColor: 'var(--lp-ws-medallion-border)' }
              : { backgroundColor: 'var(--lp-ws-surface-muted)', color: 'var(--lp-ws-text-muted)', borderColor: 'var(--lp-ws-border)' }
          }
          title={isZenMode ? 'إظهار القائمة الجانبية' : 'وضع التركيز (طي القائمة لتوسيع مساحة الشاشة)'}
        >
          <svg className="w-3 h-3 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M4 8V4m0 0h4M4 4l5 5m11-1V4m0 0h-4m4 0l-5 5M4 16v4m0 0h4m-4 0l5-5m11 5l-5-5m5 5v-4m0 4h-4" />
          </svg>
          <span>{isZenMode ? 'وضع عادي' : 'وضع التركيز'}</span>
        </button>

        {/* Segmented Control (كاشير | جاهز للتسليم | الأرشيف) */}
        {setActiveMode && (
          <div className="flex items-center p-0.5 rounded-lg border shrink-0" style={{ backgroundColor: 'var(--lp-ws-surface-muted)', borderColor: 'var(--lp-ws-border)' }}>
            {modes.map((m) => {
              const active = activeMode === m.id;
              return (
                <button
                  key={m.id}
                  type="button"
                  onClick={() => setActiveMode(m.id)}
                  className={`no-lift h-5.5 px-2.5 rounded-md text-[10.5px] font-bold transition cursor-pointer flex items-center gap-1 whitespace-nowrap ${
                    active ? 'lp-brand-cta shadow-xs' : 'text-slate-600 dark:text-slate-300 hover:text-slate-900 dark:hover:text-white'
                  }`}
                >
                  <span>{m.label}</span>
                  {m.badge !== null && (
                    <span
                      className="px-1 rounded-full text-[8.5px] font-mono tabular-nums"
                      style={
                        active
                          ? { backgroundColor: 'var(--lp-ws-surface)', color: 'var(--lp-ws-medallion-fg)' }
                          : { backgroundColor: 'var(--lp-ws-medallion-bg)', color: 'var(--lp-ws-medallion-fg)' }
                      }
                    >
                      {m.badge}
                    </span>
                  )}
                </button>
              );
            })}
          </div>
        )}

        {/* قائمة عمليات التسليم والاستبدال الموحّدة */}
        {(onOpenScanDeliver || onOpenSizeExchange) && (
          <div className="relative shrink-0" ref={opsRef}>
            <button
              type="button"
              onClick={() => setOpsOpen((p) => !p)}
              className="flex items-center gap-1.5 h-6.5 px-2.5 text-[10.5px] font-bold rounded-lg border transition cursor-pointer whitespace-nowrap"
              style={{
                backgroundColor: 'var(--lp-ws-medallion-bg)',
                color: 'var(--lp-ws-medallion-fg)',
                borderColor: 'var(--lp-ws-medallion-border)',
              }}
              title="عمليات ما بعد البيع: مسح تسليم واستبدال مقاس"
            >
              <svg className="w-3 h-3 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M8 7h12m0 0l-4-4m4 4l-4 4m0 6H4m0 0l4 4m-4-4l4-4" />
              </svg>
              <span>عمليات التسليم والاستبدال</span>
              <svg className="w-2.5 h-2.5 opacity-80" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2.5" d="M19 9l-7 7-7-7" />
              </svg>
            </button>

            {opsOpen && (
              <div
                className="absolute right-0 mt-1.5 w-48 rounded-xl p-1 z-50 border shadow-xl"
                style={{ backgroundColor: 'var(--lp-ws-surface)', borderColor: 'var(--lp-ws-border)' }}
              >
                {onOpenScanDeliver && (
                  <button
                    type="button"
                    onClick={() => { setOpsOpen(false); onOpenScanDeliver(); }}
                    className="no-lift w-full text-right px-2.5 py-2 rounded-lg text-[11px] font-bold flex items-center gap-2 cursor-pointer transition hover:opacity-85"
                    style={{ color: 'var(--lp-ws-text)' }}
                  >
                    <svg className="w-3.5 h-3.5 shrink-0" style={{ color: 'var(--lp-ws-medallion-fg)' }} fill="none" viewBox="0 0 24 24" stroke="currentColor">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M12 4v1m6 11h2m-6 0h-2v4m0-11v3m0 0h.01M12 12h4.01M16 20h4M4 12h4m12 0h.01M5 8h2a1 1 0 001-1V5a1 1 0 00-1-1H5a1 1 0 00-1 1v2a1 1 0 001 1zm12 0h2a1 1 0 001-1V5a1 1 0 00-1-1h-2a1 1 0 00-1 1v2a1 1 0 001 1zM5 20h2a1 1 0 001-1v-2a1 1 0 00-1-1H5a1 1 0 00-1 1v2a1 1 0 001 1z" />
                    </svg>
                    <span>مسح تسليم</span>
                  </button>
                )}
                {onOpenSizeExchange && (
                  <button
                    type="button"
                    onClick={() => { setOpsOpen(false); onOpenSizeExchange(); }}
                    className="no-lift w-full text-right px-2.5 py-2 rounded-lg text-[11px] font-bold flex items-center gap-2 cursor-pointer transition hover:opacity-85"
                    style={{ color: 'var(--lp-ws-text)' }}
                  >
                    <svg className="w-3.5 h-3.5 shrink-0" style={{ color: 'var(--lp-ws-medallion-fg)' }} fill="none" viewBox="0 0 24 24" stroke="currentColor">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
                    </svg>
                    <span>استبدال مقاس</span>
                  </button>
                )}
              </div>
            )}
          </div>
        )}
      </div>

      {/* Left side: KPI Pills (أرقام قياسية 0-9 مع العملة الديناميكية) */}
      <div className="flex flex-wrap items-center gap-1.5 text-[10.5px] shrink-0 max-w-full">
        <span className="h-6 px-2.5 rounded-lg border flex items-center gap-1.5 text-[11px] font-medium whitespace-nowrap shrink-0" style={{ backgroundColor: 'var(--lp-ws-surface-muted)', borderColor: 'var(--lp-ws-border)', color: 'var(--lp-ws-text-muted)' }}>
          <span>الطلبات:</span>
          <b dir="ltr" className="font-mono font-bold tabular-nums" style={{ color: 'var(--lp-ws-text)' }}>{totalOrders}</b>
        </span>
        <span className="h-6 px-2.5 rounded-lg border flex items-center gap-1.5 text-[11px] font-medium whitespace-nowrap shrink-0" style={{ backgroundColor: 'var(--lp-ws-medallion-bg)', borderColor: 'var(--lp-ws-medallion-border)', color: 'var(--lp-ws-medallion-fg)' }}>
          <span>المبيعات:</span>
          <b dir="ltr" className="font-mono font-bold tabular-nums">{totalSales} {currCode}</b>
        </span>
        <span className="h-6 px-2.5 rounded-lg border flex items-center gap-1.5 text-[11px] font-medium whitespace-nowrap shrink-0" style={{ backgroundColor: 'var(--lp-ws-success-bg)', borderColor: 'var(--lp-ws-success-border)', color: 'var(--lp-ws-success)' }}>
          <span>المحصل:</span>
          <b dir="ltr" className="font-mono font-bold tabular-nums">{totalPaid} {currCode}</b>
        </span>
      </div>
    </div>
  );
}

export default POSHeader;
