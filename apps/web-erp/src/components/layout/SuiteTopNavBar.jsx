// SuiteTopNavBar.jsx — Unified Plum Floating Capsule Topbar & Deduplicated Breadcrumb

import React, { useMemo } from 'react';
import { ALL_TABS } from '../../config/navigationTabs.js';
import { getVisibleSuites } from '../../config/suiteRegistry.js';
import { SuiteCardIcon } from '../launcher/SuiteIcons.jsx';
import { SuiteTopbarControls } from './SuiteTopbarControls.jsx';
import { TenantSwitcherBadge } from '../header/TenantSwitcherBadge.jsx';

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

  return (
    <header
      className="lp-suite-topbar w-full h-12 min-h-[48px] max-w-full rounded-full px-3 sm:px-4 flex items-center justify-between gap-2 shrink-0 z-30 select-none"
      dir="rtl"
    >
      {/* Rightmost: Clean Deduplicated Breadcrumb (⊞ البوابة ➔ [اسم الجناح إذا متعدد الشاشات] / اسم الشاشة) */}
      <nav
        className="flex items-center gap-1 sm:gap-1.5 min-w-0 flex-1 overflow-hidden"
        aria-label="مسار التنقل"
      >
        <button
          type="button"
          onClick={onGoHub}
          data-testid="suite-apps-btn"
          className="lp-suite-apps-btn no-lift h-8 px-3 rounded-full text-xs font-extrabold flex items-center gap-1.5 cursor-pointer transition-all whitespace-nowrap shrink-0"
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

        {hasMultipleScreens && activeSuite && (
          <button
            type="button"
            onClick={() => onOpenSuite(activeSuite.id)}
            data-testid="suite-back-btn"
            className="lp-suite-back-btn lp-radial-pill-btn no-lift h-8 px-2.5 sm:px-3 rounded-full text-xs font-bold flex items-center gap-1.5 cursor-pointer transition-all whitespace-nowrap shrink-0 max-w-[165px] sm:max-w-none"
            title={`الرجوع إلى بوابة ${activeSuite.title}`}
          >
            <span aria-hidden="true">→</span>
            <SuiteCardIcon iconKey={activeSuite.iconKey} className="w-3.5 h-3.5 shrink-0 hidden md:block opacity-90" />
            <span className="truncate">{activeSuite.title}</span>
          </button>
        )}

        {activeScreen && (
          <React.Fragment>
            <span className="lp-suite-topbar-divider text-xs font-semibold shrink-0 select-none" aria-hidden="true">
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

      <TenantSwitcherBadge userRole={currentUser?.role} variant="radial" dropdownAlign="left" />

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
