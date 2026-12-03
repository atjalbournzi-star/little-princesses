import React, { useState, useMemo } from 'react';
import { getCustomerName } from '../utils/orderUtils.js';
import { CurrencyService } from '../../../services/currencyService.js';

// src/features/orders/components/ReadyOrdersPanel.jsx
// لوحة الطلبات الجاهزة للتسليم والتحصيل المالي (Ready Orders Panel)
export function ReadyOrdersPanel({
  orders = [],
  customers = [],
  currencyDisplay,
  onOpenDeliveryModal,
  onOpenCustomerMessage,
  onOpenPrintModal,
  setActiveMode
}) {
  const [filterSearch, setFilterSearch] = useState('');
  const getCustName = getCustomerName || ((c) => c?.name || '');
  const currCode = CurrencyService.getActiveCurrencyDef(currencyDisplay).code || '';

  const readyOrders = useMemo(() => {
    return (orders || []).filter(o => {
      if (!o) return false;
      const s = String(o.status || o.production_status || '').toLowerCase();
      const isReady = s.includes('جاهز') || s.includes('ready');
      if (!isReady) return false;
      if (!filterSearch) return true;
      const q = filterSearch.toLowerCase();
      return (
        String(o.order_no || o.id || '').toLowerCase().includes(q) ||
        String(o.customer_name || '').toLowerCase().includes(q) ||
        String(o.child_name || '').toLowerCase().includes(q) ||
        String(o.product_name || '').toLowerCase().includes(q)
      );
    });
  }, [orders, filterSearch]);

  return (
    <div className="w-full h-full flex flex-col space-y-3 p-2 select-none overflow-hidden" dir="rtl">
      {/* Header Bar */}
      <div className="h-9 px-3 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl shrink-0 flex items-center justify-between shadow-2xs">
        <div className="flex items-center gap-2">
          <span className="w-6 h-6 lp-mini-medallion flex items-center justify-center shrink-0">
            <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M20 7l-8-4-8 4m16 0l-8 4m8-4v10l-8 4m0-10L4 7m8 4v10M4 7v10l8 4" />
            </svg>
          </span>
          <h2 className="text-xs font-bold text-slate-900 dark:text-slate-100">
            الطلبات الجاهزة للتسليم النهائي والتحصيل
          </h2>
          <span className="h-5 px-2 rounded-full text-[10px] font-mono font-bold border flex items-center tabular-nums" style={{ backgroundColor: 'var(--lp-ws-medallion-bg)', color: 'var(--lp-ws-medallion-fg)', borderColor: 'var(--lp-ws-medallion-border)' }}>
            {readyOrders.length} طلب
          </span>
        </div>

        <div className="flex items-center gap-2">
          <input
            type="text"
            value={filterSearch}
            onChange={e => setFilterSearch(e.target.value)}
            className="h-6 w-44 px-2 text-[11px] rounded-md border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 text-slate-800 dark:text-slate-200 outline-none"
          />
          {setActiveMode && (
            <button
              type="button"
              onClick={() => setActiveMode('pos')}
              className="h-6 px-2.5 rounded-md bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-300 text-[10.5px] font-medium transition cursor-pointer"
            >
              العودة للكاشير
            </button>
          )}
        </div>
      </div>

      {/* Orders Grid / Cards Container */}
      <div className="flex-1 overflow-y-auto custom-scrollbar p-0.5 space-y-2 min-h-0">
        {readyOrders.length === 0 ? (
          <div className="h-64 flex flex-col items-center justify-center rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 p-6 text-center text-slate-400 gap-2">
            <div className="w-11 h-11 lp-mini-medallion flex items-center justify-center">
              <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="1.8" d="M20 7l-8-4-8 4m16 0l-8 4m8-4v10l-8 4m0-10L4 7m8 4v10M4 7v10l8 4" />
              </svg>
            </div>
            <span className="text-xs font-bold text-slate-700 dark:text-slate-300">
              لا توجد طلبات جاهزة للتسليم حالياً
            </span>
            <span className="text-[11px] text-slate-400">
              جميع الفساتين الجاهزة في المعمل تم تسليمها أو هي قيد الخياطة والتشطيب
            </span>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-2.5">
            {readyOrders.map(ord => {
              const cust = (customers || []).find(c => getCustName(c) === ord.customer_name);
              const childName = ord.child_name || cust?.measurements?.[0]?.child_name || 'الأميرة';
              const tot = parseFloat(ord.total ?? ord.total_amount ?? 0);
              const pd = parseFloat(ord.paid ?? ord.paid_amount ?? 0);
              const rem = Math.max(0, tot - pd);
              const orderId = ord.order_no || ord.id;

              return (
                <div
                  key={ord.id || orderId}
                  className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-3 shadow-xs transition flex flex-col justify-between space-y-2.5"
                >
                  {/* Card Header */}
                  <div className="flex items-center justify-between pb-1.5 border-b border-slate-100 dark:border-slate-800/80">
                    <div className="flex items-center gap-1.5">
                      <span className="font-mono font-bold text-[11.5px]" style={{ color: 'var(--lp-ws-medallion-fg)' }}>
                        {orderId}
                      </span>
                    </div>
                    <span className="h-5 px-1.5 rounded text-[9.5px] font-bold border" style={{ backgroundColor: 'var(--lp-ws-success-bg)', color: 'var(--lp-ws-success)', borderColor: 'var(--lp-ws-success-border)' }}>
                      جاهز للتسليم
                    </span>
                  </div>

                  {/* Body Details */}
                  <div className="space-y-1 text-xs">
                    <div className="flex justify-between items-center">
                      <span className="text-slate-500 dark:text-slate-400 text-[11px]">العميل:</span>
                      <span className="font-bold text-slate-800 dark:text-slate-100 text-[11.5px]">{ord.customer_name || 'عميل عام'}</span>
                    </div>
                    <div className="flex justify-between items-center">
                      <span className="text-slate-500 dark:text-slate-400 text-[11px]">الأميرة:</span>
                      <span className="font-semibold text-[11px]" style={{ color: 'var(--lp-ws-medallion-fg)' }}>{childName}</span>
                    </div>
                    <div className="flex justify-between items-center">
                      <span className="text-slate-500 dark:text-slate-400 text-[11px]">الموديل:</span>
                      <span className="font-medium text-slate-700 dark:text-slate-300 text-[11px] truncate max-w-[170px]" title={ord.product_name}>
                        {ord.product_name || 'فستان ملكي'}
                      </span>
                    </div>
                    {(ord.selected_color || ord.color) && (
                      <div className="flex justify-between items-center">
                        <span className="text-slate-500 dark:text-slate-400 text-[11px]">اللون:</span>
                        <span className="font-semibold text-[11px]" style={{ color: 'var(--lp-ws-medallion-fg)' }}>
                          {ord.selected_color || ord.color}
                        </span>
                      </div>
                    )}
                  </div>

                  {/* Financial Balance Summary */}
                  <div className="grid grid-cols-3 gap-1 p-1.5 rounded-lg bg-slate-50 dark:bg-slate-950 border border-slate-200/80 dark:border-slate-800 text-center font-mono tabular-nums">
                    <div>
                      <span className="block text-[9.5px] text-slate-400">الإجمالي</span>
                      <b dir="ltr" className="text-[11px] text-slate-800 dark:text-slate-200">{tot.toLocaleString('en-US')} {currCode}</b>
                    </div>
                    <div>
                      <span className="block text-[9.5px] text-slate-400">العربون</span>
                      <b dir="ltr" className="text-[11px]" style={{ color: 'var(--lp-ws-success)' }}>{pd.toLocaleString('en-US')} {currCode}</b>
                    </div>
                    <div>
                      <span className="block text-[9.5px] text-slate-400">المتبقي</span>
                      <b dir="ltr" className="text-[11px]" style={{ color: 'var(--lp-ws-medallion-fg)' }}>{rem.toLocaleString('en-US')} {currCode}</b>
                    </div>
                  </div>

                  {/* Action Buttons */}
                  <div className="flex items-center gap-1.5 pt-1">
                    <button
                      type="button"
                      onClick={() => onOpenDeliveryModal && onOpenDeliveryModal(ord)}
                      className="lp-brand-cta flex-1 h-8 rounded-lg font-bold text-[11px] shadow-xs flex items-center justify-center gap-1 transition cursor-pointer"
                    >
                      <span>تسليم وتحصيل</span>
                    </button>
                    {onOpenPrintModal && (
                      <button
                        type="button"
                        onClick={() => onOpenPrintModal(ord)}
                        title="طباعة الفاتورة"
                        className="w-8 h-8 rounded-lg bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-300 border border-slate-200 dark:border-slate-700 flex items-center justify-center transition cursor-pointer"
                      >
                        <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M17 17h2a2 2 0 002-2v-4a2 2 0 00-2-2H5a2 2 0 00-2 2v4a2 2 0 002 2h2m2 4h6a2 2 0 002-2v-4a2 2 0 00-2-2H9a2 2 0 00-2 2v4a2 2 0 002 2zm8-12V5a2 2 0 00-2-2H9a2 2 0 00-2 2v4h10z" />
                        </svg>
                      </button>
                    )}
                    {onOpenCustomerMessage && (
                      <button
                        type="button"
                        onClick={() => onOpenCustomerMessage(ord)}
                        title="إرسال إشعار للعميل"
                        className="w-8 h-8 rounded-lg border flex items-center justify-center transition cursor-pointer"
                        style={{ backgroundColor: 'var(--lp-ws-medallion-bg)', color: 'var(--lp-ws-medallion-fg)', borderColor: 'var(--lp-ws-medallion-border)' }}
                      >
                        <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M8 10h.01M12 10h.01M16 10h.01M9 16H5a2 2 0 01-2-2V6a2 2 0 012-2h14a2 2 0 012 2v8a2 2 0 01-2 2h-5l-5 5v-5z" />
                        </svg>
                      </button>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}

export default ReadyOrdersPanel;
