import React from 'react';
import { Icons } from '../../../components/Icons.jsx';
import { POSHeader } from './POSHeader.jsx';
import { CurrencyService } from '../../../services/currencyService.js';

// src/features/orders/components/OrdersHeader.jsx

export function OrdersHeader({
  activeMode,
  setActiveMode,
  cartCount = 0,
  ordersCount = 0,
  onOpenScanDeliver,
  isEditing,
  onCancelEdit,
  onOpenNewOrder,
  stats = {}
}) {
  const currCode = CurrencyService.getActiveCurrencyDef(stats.currencyDisplay).code || '';
  const POSHeaderComp = POSHeader;

  if (activeMode === 'pos' && POSHeaderComp) {
    return (
      <POSHeaderComp
        activeMode={activeMode}
        setActiveMode={setActiveMode}
        cartCount={cartCount}
        ordersCount={ordersCount}
        onOpenScanDeliver={onOpenScanDeliver}
        stats={stats}
        currencyDisplay={stats.currencyDisplay}
      />
    );
  }

  const modes = [
    { id: 'pos', label: 'كاشير', badge: cartCount > 0 ? cartCount : null },
    { id: 'ready', label: 'جاهز للتسليم', badge: Number(stats.readyCount || 0) > 0 ? stats.readyCount : null },
    { id: 'archive', label: `الأرشيف (${ordersCount})`, badge: null },
  ];

  const kpis = [
    { id: 'orders', label: 'إجمالي الطلبيات', val: `${(stats.totalOrders || 0).toLocaleString('en-US')} طلب`, tone: 'var(--lp-ws-text)' },
    { id: 'sales', label: 'إجمالي المبيعات', val: `${(stats.totalSales || 0).toLocaleString('en-US')} ${currCode}`, tone: 'var(--lp-ws-medallion-fg)', ltr: true },
    { id: 'paid', label: 'إجمالي المحصل', val: `${(stats.totalPaid || 0).toLocaleString('en-US')} ${currCode}`, tone: 'var(--lp-ws-success)', ltr: true },
    { id: 'pending', label: 'المستحقات المتبقية', val: `${(stats.pendingReceivables || 0).toLocaleString('en-US')} ${currCode}`, tone: 'var(--lp-ws-danger)', ltr: true },
  ];

  return (
    <div className="lp-ws-modal-card rounded-2xl overflow-hidden">
      <div className="p-5 border-b flex flex-col lg:flex-row lg:items-center justify-between gap-4" style={{ borderColor: 'var(--lp-ws-border)', backgroundColor: 'var(--lp-ws-surface-muted)' }}>
        <div className="flex items-center gap-3.5">
          <div className="w-11 h-11 lp-mini-medallion flex items-center justify-center shrink-0">
            {Icons?.ShoppingBag ? <Icons.ShoppingBag className="w-5 h-5" /> : null}
          </div>
          <div>
            <h1 className="text-base md:text-lg font-bold" style={{ color: 'var(--lp-ws-text)' }}>
              استوديو المبيعات ونقاط البيع والكاشير السريع
            </h1>
            <p className="text-xs mt-0.5" style={{ color: 'var(--lp-ws-text-muted)' }}>
              كاشير لمسي سريع، قارئ باركود، طباعة حرارية 80mm فورية، وأرشيف متكامل لأوامر المبيعات
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2 flex-wrap">
          {/* Segmented Control */}
          <div className="flex items-center p-0.5 rounded-xl border" style={{ backgroundColor: 'var(--lp-ws-surface)', borderColor: 'var(--lp-ws-border)' }}>
            {modes.map((m) => {
              const active = activeMode === m.id;
              return (
                <button
                  key={m.id}
                  type="button"
                  onClick={() => setActiveMode(m.id)}
                  className={`no-lift px-3 py-1.5 rounded-lg text-xs font-extrabold transition-all flex items-center gap-1.5 cursor-pointer ${
                    active ? 'lp-brand-cta shadow-xs' : 'text-slate-600 dark:text-slate-300'
                  }`}
                >
                  <span>{m.label}</span>
                  {m.badge !== null && (
                    <span className="px-1.5 py-0.5 rounded-full text-[10px] font-mono tabular-nums" style={{ backgroundColor: 'var(--lp-ws-medallion-bg)', color: 'var(--lp-ws-medallion-fg)' }}>
                      {m.badge}
                    </span>
                  )}
                </button>
              );
            })}
          </div>

          <button
            type="button"
            onClick={onOpenScanDeliver}
            className="px-3.5 py-2 rounded-xl text-xs font-bold border flex items-center gap-1.5 transition cursor-pointer"
            style={{ backgroundColor: 'var(--lp-ws-medallion-bg)', color: 'var(--lp-ws-medallion-fg)', borderColor: 'var(--lp-ws-medallion-border)' }}
            title="تسليم فوري بالمسح وقراءة الباركود"
          >
            <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M12 4v1m6 11h2m-6 0h-2v4m0-11v3m0 0h.01M12 12h4.01M16 20h4M4 12h4m12 0h.01M5 8h2a1 1 0 001-1V5a1 1 0 00-1-1H5a1 1 0 00-1 1v2a1 1 0 001 1zm12 0h2a1 1 0 001-1V5a1 1 0 00-1-1h-2a1 1 0 00-1 1v2a1 1 0 001 1zM5 20h2a1 1 0 001-1v-2a1 1 0 00-1-1H5a1 1 0 00-1 1v2a1 1 0 001 1z" />
            </svg>
            <span>مسح تسليم</span>
          </button>

          {onOpenNewOrder && activeMode === 'archive' && !isEditing && (
            <button
              type="button"
              onClick={onOpenNewOrder}
              className="lp-brand-cta px-3.5 py-2 rounded-xl text-xs font-bold shadow-xs flex items-center gap-1.5 transition cursor-pointer"
            >
              <span>+ طلب جديد</span>
            </button>
          )}

          {isEditing && (
            <button
              type="button"
              onClick={onCancelEdit}
              className="text-xs px-4 py-2 rounded-xl font-bold border transition cursor-pointer"
              style={{ backgroundColor: 'var(--lp-ws-danger-bg)', color: 'var(--lp-ws-danger)', borderColor: 'var(--lp-ws-danger-border)' }}
            >
              إلغاء التعديل ✕
            </button>
          )}
        </div>
      </div>

      {/* KPI Strip */}
      <div className="grid grid-cols-2 sm:grid-cols-4 divide-x divide-x-reverse" style={{ backgroundColor: 'var(--lp-ws-surface)', borderColor: 'var(--lp-ws-border)' }}>
        {kpis.map((k) => (
          <div key={k.id} className="p-4 text-center">
            <span className="text-xs font-semibold block" style={{ color: 'var(--lp-ws-text-muted)' }}>{k.label}</span>
            <span dir={k.ltr ? 'ltr' : undefined} className="text-lg font-extrabold font-mono tabular-nums mt-1 block" style={{ color: k.tone }}>
              {k.val}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}

export default OrdersHeader;
