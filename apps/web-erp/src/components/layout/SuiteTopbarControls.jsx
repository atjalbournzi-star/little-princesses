// SuiteTopbarControls.jsx — Leftmost Utility Controls for Odoo-Style Contextual Topbar

import React, { useState, useEffect, useRef } from 'react';
import { TopbarQuickActions } from './TopbarQuickActions.jsx';
import { HeaderNotificationCenter } from '../header/HeaderNotificationCenter.jsx';
import { UserProfileDropdown } from '../header/UserProfileDropdown.jsx';
import { HeaderUtils } from '../header/headerUtils.js';
import { useWatchdogAlerts } from '../app/useWatchdogAlerts.js';
import { DEFINITIONS as CURRENCY_DEFS } from '../../services/currency/currencyRates.js';
import { settingsAPI } from '../../services/api/systemApi.js';

export function SuiteTopbarControls({
  currentUser,
  setActiveTab,
  systemCurrency,
  setSystemCurrency,
  navMode = 'radial',
  onToggleNavMode = () => {},
  onOpenQuickJump = () => {},
  onOpenLogin,
  onOpenUsersModal,
  onOpenQuickAddCustomer,
  onLogout,
}) {
  const [currencyOpen, setCurrencyOpen] = useState(false);
  const currencyRef = useRef(null);
  const [theme, setTheme] = useState(() => {
    try {
      return localStorage.getItem('lp_theme') || (document.documentElement.classList.contains('dark') ? 'dark' : 'light');
    } catch (e) {
      return 'light';
    }
  });

  const { watchdogData, totalAlerts } = useWatchdogAlerts(true);
  const currencies = Array.isArray(CURRENCY_DEFS) ? CURRENCY_DEFS : [];
  const activeCurrency = systemCurrency || currencies[0] || {};

  useEffect(() => {
    const onTheme = (e) => { if (e.detail?.theme) setTheme(e.detail.theme); };
    const onOutside = (e) => {
      if (currencyRef.current && !currencyRef.current.contains(e.target)) setCurrencyOpen(false);
    };
    window.addEventListener('lp:themeChanged', onTheme);
    document.addEventListener('mousedown', onOutside);
    return () => {
      window.removeEventListener('lp:themeChanged', onTheme);
      document.removeEventListener('mousedown', onOutside);
    };
  }, []);

  const toggleTheme = () => {
    const next = theme === 'dark' ? 'light' : 'dark';
    setTheme(next);
    try {
      localStorage.setItem('lp_theme', next);
      document.documentElement.classList.toggle('dark', next === 'dark');
      if (document.body) document.body.classList.toggle('dark', next === 'dark');
      window.dispatchEvent(new CustomEvent('lp:themeChanged', { detail: { theme: next } }));
      if (settingsAPI?.saveSettings) {
        settingsAPI.saveSettings({ theme_mode: next }).catch(() => {});
      }
    } catch (e) {}
  };

  const handleSelectCurrency = (curr) => {
    if (setSystemCurrency) setSystemCurrency(curr);
    try {
      localStorage.setItem('erp_system_currency', curr.code);
      window.dispatchEvent(new CustomEvent('erp:currencyChanged', { detail: { ...curr, currency: curr } }));
    } catch (e) {}
    setCurrencyOpen(false);
  };

  const user = currentUser || {};
  const userRole = user.role || 'admin';

  return (
    <div className="flex items-center gap-1.5 shrink-0">
      <TopbarQuickActions
        currentUser={currentUser}
        setActiveTab={setActiveTab}
        onOpenQuickAddCustomer={onOpenQuickAddCustomer}
      />

      <button
        type="button"
        onClick={onOpenQuickJump}
        data-testid="suite-quick-jump-btn"
        className="lp-radial-pill-btn lp-suite-pill no-lift h-7 px-2 rounded-lg text-[10.5px] font-bold hidden sm:flex items-center gap-1 cursor-pointer shrink-0"
        title="القفز السريع للشاشات (Ctrl+K)"
        aria-label="القفز السريع للشاشات"
      >
        <kbd className="font-mono text-[10px] opacity-90">Ctrl+K</kbd>
      </button>

      {currencies.length > 0 && (
        <div className="relative shrink-0" ref={currencyRef}>
          <button
            type="button"
            onClick={() => setCurrencyOpen((prev) => !prev)}
            data-testid="suite-currency-btn"
            className="lp-radial-pill-btn lp-suite-pill no-lift h-7 px-2 rounded-lg text-[11px] font-mono font-bold flex items-center gap-1 cursor-pointer"
            title="تبديل عملة العرض"
          >
            <span>{activeCurrency.code}</span>
            <svg className="w-2.5 h-2.5 opacity-85 shrink-0" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M4.5 6.25 8 9.75l3.5-3.5"/></svg>
          </button>

          {currencyOpen && (
            <div
              className="absolute left-0 mt-1.5 w-40 rounded-xl p-1 z-50 shadow-2xl border backdrop-blur-md"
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
        onClick={toggleTheme}
        data-testid="suite-theme-toggle"
        className="lp-radial-pill-btn lp-suite-pill no-lift w-7 h-7 rounded-lg flex items-center justify-center text-xs cursor-pointer shrink-0"
        title={theme === 'dark' ? (<svg className="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round"><circle cx="12" cy="12" r="4" fill="currentColor" fillOpacity="0.22"/><path d="M12 2.5v2.2M12 19.3v2.2M4.93 4.93l1.56 1.56M17.51 17.51l1.56 1.56M2.5 12h2.2M19.3 12h2.2M4.93 19.07l1.56-1.56M17.51 6.49l1.56-1.56"/></svg>) : (<svg className="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round"><path d="M20.2 14.8A8.3 8.3 0 0 1 9.2 3.8a8.5 8.5 0 1 0 11 11Z" fill="currentColor" fillOpacity="0.22"/></svg>)}
        aria-label="تبديل المظهر"
      >
        {theme === 'dark' ? (<svg className="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round"><circle cx="12" cy="12" r="4" fill="currentColor" fillOpacity="0.22"/><path d="M12 2.5v2.2M12 19.3v2.2M4.93 4.93l1.56 1.56M17.51 17.51l1.56 1.56M2.5 12h2.2M19.3 12h2.2M4.93 19.07l1.56-1.56M17.51 6.49l1.56-1.56"/></svg>) : (<svg className="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round"><path d="M20.2 14.8A8.3 8.3 0 0 1 9.2 3.8a8.5 8.5 0 1 0 11 11Z" fill="currentColor" fillOpacity="0.22"/></svg>)}
      </button>

      <div className="lp-suite-notif-slot shrink-0">
        <HeaderNotificationCenter watchdogData={watchdogData} totalAlerts={totalAlerts} setActiveTab={setActiveTab} />
      </div>

      <UserProfileDropdown
        user={user}
        userRole={userRole}
        compact
        navMode={navMode}
        onToggleNavMode={onToggleNavMode}
        getRoleBadgeColor={HeaderUtils.getRoleBadgeColor}
        sanitizeDisplayName={HeaderUtils.sanitizeDisplayName}
        onOpenLogin={onOpenLogin}
        onOpenUsersModal={onOpenUsersModal}
        onLogout={onLogout}
      />
    </div>
  );
}

export default SuiteTopbarControls;
