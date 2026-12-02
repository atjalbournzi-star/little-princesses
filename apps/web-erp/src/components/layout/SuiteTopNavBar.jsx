// SuiteTopNavBar.jsx — Decluttered Plum Breadcrumb Topbar (Zero Horizontal Tabs / Zero Scrollbar)

import React, { useMemo } from 'react';
import { ALL_TABS } from '../../config/navigationTabs.js';
import { getVisibleSuites } from '../../config/suiteRegistry.js';
import { SuiteCardIcon } from '../launcher/SuiteIcons.jsx';
import { SuiteTopbarControls } from './SuiteTopbarControls.jsx';

export function SuiteTopNavBar({
  activeTab,
  setActiveTab,
  currentUser,
  systemCurrency,
  setSystemCurrency,
  navMode = 'radial',
  onGoHub = () => {},
  onOpenSuite = () => {},
  onToggleNavMode = () => {},
  onOpenQuickJump = () => {},
  onOpenLogin,
  onOpenUsersModal,
  onOpenQuickAddCustomer,
  onLogout,
}) {
  const visibleSuites = useMemo(
    () => getVisibleSuites(currentUser, ALL_TABS),
    [currentUser]
  );

  const activeSuite = useMemo(() => {
    const matched = visibleSuites.find((suite) =>
      suite.screens.some((screen) => screen.id === activeTab)
    );
    return matched || visibleSuites[0] || null;
  }, [visibleSuites, activeTab]);

  const activeScreen = useMemo(() => {
    if (activeSuite) {
      const found = activeSuite.screens.find((screen) => screen.id === activeTab);
      if (found) return found;
    }
    return ALL_TABS.find((t) => t.id === activeTab) || null;
  }, [activeSuite, activeTab]);

  const hasMultipleScreens = Boolean(activeSuite && activeSuite.screens && activeSuite.screens.length > 1);
  const backTargetLabel = hasMultipleScreens ? activeSuite.title : 'البوابة';

  return (
    <header
      className="lp-suite-topbar w-full h-12 min-h-[48px] max-w-full px-3 sm:px-4 flex items-center justify-between gap-2 shrink-0 z-30 select-none"
      dir="rtl"
    >
      {/* Rightmost: Clean Breadcrumb (⊞ البوابة + سهم الرجوع للمستوى الثاني / الجناح / الشاشة) */}
      <nav
        className="flex items-center gap-1 sm:gap-1.5 min-w-0 flex-1 overflow-hidden"
        aria-label="مسار التنقل"
      >
        <button
          type="button"
          onClick={onGoHub}
          data-testid="suite-apps-btn"
          className="lp-suite-apps-btn no-lift h-8 px-2.5 sm:px-3 rounded-xl text-xs font-extrabold flex items-center gap-1.5 cursor-pointer transition-all whitespace-nowrap shrink-0"
          title="العودة إلى البوابة الرئيسية (/hub)"
        >
          <svg viewBox="0 0 16 16" fill="currentColor" className="w-3.5 h-3.5 shrink-0" aria-hidden="true">
            <rect x="2" y="2" width="5" height="5" rx="1.2" />
            <rect x="9" y="2" width="5" height="5" rx="1.2" />
            <rect x="2" y="9" width="5" height="5" rx="1.2" />
            <rect x="9" y="9" width="5" height="5" rx="1.2" />
          </svg>
          <span>البوابة</span>
        </button>

        <button
          type="button"
          onClick={() => (hasMultipleScreens ? onOpenSuite(activeSuite.id) : onGoHub())}
          data-testid="suite-back-btn"
          className="lp-suite-back-btn no-lift h-8 px-2.5 rounded-xl bg-white/15 hover:bg-white/25 border border-white/20 text-xs font-bold flex items-center gap-1.5 cursor-pointer transition-all whitespace-nowrap shrink-0 max-w-[155px] sm:max-w-none"
          title={hasMultipleScreens ? `الرجوع إلى بوابة ${activeSuite.title}` : 'الرجوع إلى البوابة الرئيسية (/hub)'}
        >
          <span aria-hidden="true">→</span>
          <span className="truncate">{backTargetLabel}</span>
        </button>

        {activeSuite && (
          <React.Fragment>
            <span className="text-white/40 text-xs font-semibold shrink-0 select-none" aria-hidden="true">
              /
            </span>
            <button
              type="button"
              onClick={() => onOpenSuite(activeSuite.id)}
              data-testid="suite-breadcrumb-suite"
              className="lp-suite-breadcrumb-btn no-lift h-8 px-2 rounded-lg text-xs sm:text-[13px] font-bold flex items-center gap-1.5 cursor-pointer transition-colors whitespace-nowrap shrink-0 max-w-[140px] sm:max-w-none"
              title={`بوابة ${activeSuite.title}`}
            >
              <SuiteCardIcon iconKey={activeSuite.iconKey} className="w-3.5 h-3.5 shrink-0 hidden md:block opacity-90" />
              <span className="truncate">{activeSuite.title}</span>
            </button>
          </React.Fragment>
        )}

        {activeScreen && (
          <React.Fragment>
            <span className="text-white/40 text-xs font-semibold shrink-0 select-none" aria-hidden="true">
              /
            </span>
            <span
              data-testid="suite-breadcrumb-screen"
              className="lp-suite-text-white text-xs sm:text-[13px] font-extrabold truncate min-w-0"
              title={activeScreen.label}
            >
              {activeScreen.label}
            </span>
          </React.Fragment>
        )}
      </nav>

      {/* Leftmost: Decluttered Utility Controls & Compact User Menu */}
      <SuiteTopbarControls
        currentUser={currentUser}
        setActiveTab={setActiveTab}
        systemCurrency={systemCurrency}
        setSystemCurrency={setSystemCurrency}
        navMode={navMode}
        onToggleNavMode={onToggleNavMode}
        onOpenQuickJump={onOpenQuickJump}
        onOpenLogin={onOpenLogin}
        onOpenUsersModal={onOpenUsersModal}
        onOpenQuickAddCustomer={onOpenQuickAddCustomer}
        onLogout={onLogout}
      />
    </header>
  );
}

export default SuiteTopNavBar;
