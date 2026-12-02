// RadialUtilityControls.jsx — Shared Glass Utility Pills (Ctrl+K, Currency Switcher, Logout)

import React, { useState, useEffect, useRef } from 'react';
import { DEFINITIONS as CURRENCY_DEFS } from '../../services/currency/currencyRates.js';

export function RadialUtilityControls({
  systemCurrency,
  setSystemCurrency,
  onOpenQuickJump = () => {},
  onLogout = () => {},
}) {
  const [currencyOpen, setCurrencyOpen] = useState(false);
  const currencyRef = useRef(null);

  const currencies = Array.isArray(CURRENCY_DEFS) && CURRENCY_DEFS.length > 0
    ? CURRENCY_DEFS
    : [];
  const activeCurrency = systemCurrency || currencies[0] || {};

  useEffect(() => {
    const onOutside = (e) => {
      if (currencyRef.current && !currencyRef.current.contains(e.target)) {
        setCurrencyOpen(false);
      }
    };
    document.addEventListener('mousedown', onOutside);
    return () => document.removeEventListener('mousedown', onOutside);
  }, []);

  const handleSelectCurrency = (curr) => {
    if (setSystemCurrency) setSystemCurrency(curr);
    try {
      localStorage.setItem('erp_system_currency', curr.code);
      window.dispatchEvent(new CustomEvent('erp:currencyChanged', { detail: curr }));
    } catch (e) {}
    setCurrencyOpen(false);
  };

  return (
    <div className="flex items-center gap-2 shrink-0">
      <button
        type="button"
        onClick={onOpenQuickJump}
        className="lp-radial-pill-btn no-lift h-8 px-3 rounded-xl bg-white/10 hover:bg-white/[0.18] border border-white/15 backdrop-blur-md text-xs font-bold flex items-center gap-2 cursor-pointer"
        title="القفز السريع للشاشات (Ctrl+K)"
      >
        <span className="hidden sm:inline">قفز سريع</span>
        <kbd className="px-1.5 py-0.5 text-[10px] font-mono rounded bg-black/25 border border-white/20">
          Ctrl+K
        </kbd>
      </button>

      {currencies.length > 0 && (
        <div className="relative" ref={currencyRef}>
          <button
            type="button"
            onClick={() => setCurrencyOpen((prev) => !prev)}
            className="lp-radial-pill-btn no-lift h-8 px-2.5 rounded-xl bg-white/10 hover:bg-white/[0.18] border border-white/15 backdrop-blur-md text-xs font-mono font-bold flex items-center gap-1.5 cursor-pointer"
            title="تبديل عملة العرض"
          >
            <span>{activeCurrency.code}</span>
            <svg viewBox="0 0 16 16" fill="none" className="w-3 h-3 opacity-80" aria-hidden="true">
              <path d="M4.5 6.5L8 10L11.5 6.5" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          </button>

          {currencyOpen && (
            <div
              className="absolute left-0 mt-1.5 w-40 rounded-xl p-1 z-40 shadow-2xl border backdrop-blur-md"
              style={{
                backgroundColor: 'var(--lp-plum-blob-dark)',
                borderColor: 'var(--lp-radial-glass-border)',
              }}
            >
              {currencies.map((c) => {
                const selected = c.code === activeCurrency.code;
                return (
                  <button
                    key={c.code}
                    type="button"
                    onClick={() => handleSelectCurrency(c)}
                    className="no-lift w-full text-right px-2.5 py-1.5 rounded-lg text-xs flex items-center justify-between cursor-pointer transition-colors"
                    style={{
                      backgroundColor: selected ? 'var(--lp-wedge-start)' : 'transparent',
                      color: 'var(--lp-white)',
                    }}
                  >
                    <span className="font-semibold">{c.name || c.label || c.code}</span>
                    <span className="font-mono text-[10px] opacity-85">{c.code}</span>
                  </button>
                );
              })}
            </div>
          )}
        </div>
      )}

      <button
        type="button"
        onClick={onLogout}
        className="lp-radial-pill-btn no-lift h-8 px-3 rounded-xl bg-white/10 hover:bg-white/[0.18] border border-white/15 backdrop-blur-md text-xs font-bold flex items-center gap-1.5 cursor-pointer"
        title="تسجيل الخروج"
      >
        <span>خروج</span>
        <svg viewBox="0 0 16 16" fill="none" className="w-3.5 h-3.5 opacity-90" aria-hidden="true">
          <path d="M6.5 4L2.5 8L6.5 12" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
          <path d="M3 8H11.5C12.6 8 13.5 8.9 13.5 10V11.5" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
        </svg>
      </button>
    </div>
  );
}

export default RadialUtilityControls;
