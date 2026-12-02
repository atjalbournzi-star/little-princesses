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
            <span className="text-[8px] opacity-85">▼</span>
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
        title={theme === 'dark' ? 'التبديل إلى الوضع الفاتح' : 'التبديل إلى الوضع المظلم'}
        aria-label="تبديل المظهر"
      >
        {theme === 'dark' ? '☀️' : '🌙'}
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
