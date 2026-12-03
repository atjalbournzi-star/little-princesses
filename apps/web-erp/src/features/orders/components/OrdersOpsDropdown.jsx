import React, { useState, useEffect, useRef } from 'react';
import { createPortal } from 'react-dom';

// src/features/orders/components/OrdersOpsDropdown.jsx
// قائمة عمليات التسليم والاستبدال المنسدلة عبر Portal لتفادي القصّ خلف البطاقات

export function OrdersOpsDropdown({ onOpenScanDeliver, onOpenSizeExchange }) {
  const [opsOpen, setOpsOpen] = useState(false);
  const [menuPos, setMenuPos] = useState({ top: 0, left: 0 });
  const btnRef = useRef(null);
  const menuRef = useRef(null);

  useEffect(() => {
    if (!opsOpen) return undefined;
    const onOutside = (e) => {
      if (btnRef.current?.contains(e.target) || menuRef.current?.contains(e.target)) return;
      setOpsOpen(false);
    };
    const onKey = (e) => { if (e.key === 'Escape') setOpsOpen(false); };
    const onViewport = () => setOpsOpen(false);
    document.addEventListener('mousedown', onOutside);
    document.addEventListener('keydown', onKey);
    window.addEventListener('resize', onViewport);
    window.addEventListener('scroll', onViewport, true);
    return () => {
      document.removeEventListener('mousedown', onOutside);
      document.removeEventListener('keydown', onKey);
      window.removeEventListener('resize', onViewport);
      window.removeEventListener('scroll', onViewport, true);
    };
  }, [opsOpen]);

  if (!onOpenScanDeliver && !onOpenSizeExchange) return null;

  const toggleMenu = (e) => {
    e.preventDefault();
    e.stopPropagation();
    if (opsOpen) {
      setOpsOpen(false);
      return;
    }
    const rect = btnRef.current?.getBoundingClientRect();
    if (rect) {
      const menuW = 208;
      const left = Math.max(12, Math.min(rect.right - menuW, window.innerWidth - menuW - 12));
      setMenuPos({ top: rect.bottom + 8, left });
    }
    setOpsOpen(true);
  };

  return (
    <>
      <button
        ref={btnRef}
        type="button"
        data-testid="orders-ops-menu-btn"
        aria-expanded={opsOpen}
        aria-haspopup="menu"
        onClick={toggleMenu}
        className="lp-crm-btn-secondary no-lift h-7 px-3 text-[11px] font-bold rounded-full border flex items-center gap-1.5 transition cursor-pointer whitespace-nowrap shrink-0"
        title="عمليات التسليم والاستبدال"
      >
        <svg className="w-3.5 h-3.5 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M8 7h12m0 0l-4-4m4 4l-4 4m0 6H4m0 0l4 4m-4-4l4-4" />
        </svg>
        <span>عمليات التسليم</span>
        <svg className={`w-2.5 h-2.5 transition-transform ${opsOpen ? 'rotate-180' : ''}`} fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2.5" d="M19 9l-7 7-7-7" />
        </svg>
      </button>

      {opsOpen && typeof document !== 'undefined' && createPortal(
        <div
          ref={menuRef}
          role="menu"
          dir="rtl"
          onClick={(e) => e.stopPropagation()}
          className="fixed z-[9990] w-52 rounded-2xl p-1.5 border shadow-2xl space-y-0.5"
          style={{
            top: `${menuPos.top}px`,
            left: `${menuPos.left}px`,
            backgroundColor: 'var(--lp-ws-surface-solid)',
            borderColor: 'var(--lp-ws-border-strong)',
          }}
        >
          {onOpenScanDeliver && (
            <button
              type="button"
              role="menuitem"
              onClick={(e) => { e.stopPropagation(); setOpsOpen(false); onOpenScanDeliver(); }}
              className="no-lift w-full text-right px-3 py-2 rounded-xl text-[11.5px] font-bold flex items-center gap-2 cursor-pointer transition hover:bg-slate-100 dark:hover:bg-white/10"
              style={{ color: 'var(--lp-ws-text)' }}
            >
              <svg className="w-4 h-4 shrink-0" style={{ color: 'var(--lp-ws-medallion-fg)' }} fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M12 4v1m6 11h2m-6 0h-2v4m0-11v3m0 0h.01M12 12h4.01M16 20h4M4 12h4m12 0h.01M5 8h2a1 1 0 001-1V5a1 1 0 00-1-1H5a1 1 0 00-1 1v2a1 1 0 001 1zm12 0h2a1 1 0 001-1V5a1 1 0 00-1-1h-2a1 1 0 00-1 1v2a1 1 0 001 1zM5 20h2a1 1 0 001-1v-2a1 1 0 00-1-1H5a1 1 0 00-1 1v2a1 1 0 001 1z" />
              </svg>
              <span>تسليم فوري بالمسح</span>
            </button>
          )}
          {onOpenSizeExchange && (
            <button
              type="button"
              role="menuitem"
              onClick={(e) => { e.stopPropagation(); setOpsOpen(false); onOpenSizeExchange(); }}
              className="no-lift w-full text-right px-3 py-2 rounded-xl text-[11.5px] font-bold flex items-center gap-2 cursor-pointer transition hover:bg-slate-100 dark:hover:bg-white/10"
              style={{ color: 'var(--lp-ws-text)' }}
            >
              <svg className="w-4 h-4 shrink-0" style={{ color: 'var(--lp-ws-medallion-fg)' }} fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
              </svg>
              <span>استبدال مقاس</span>
            </button>
          )}
        </div>,
        document.body
      )}
    </>
  );
}

export default OrdersOpsDropdown;
