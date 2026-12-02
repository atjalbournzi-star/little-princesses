// SuitePortalView.jsx — Clean Inner Suite Portal with Luminous Circular Medallions (/suite/:suiteId)

import React, { useMemo } from 'react';
import { ALL_TABS } from '../../config/navigationTabs.js';
import { getVisibleSuites } from '../../config/suiteRegistry.js';
import { PlumOrganicBackdrop } from './PlumOrganicBackdrop.jsx';
import { RadialUtilityControls } from './RadialUtilityControls.jsx';
import { SuiteCardIcon } from './SuiteIcons.jsx';

export function SuitePortalView({
  suiteId,
  currentUser,
  systemCurrency,
  setSystemCurrency,
  onBackToHub = () => {},
  onSelectTab = () => {},
  onOpenQuickJump = () => {},
  onLogout = () => {},
}) {
  const visibleSuites = useMemo(
    () => getVisibleSuites(currentUser, ALL_TABS),
    [currentUser]
  );

  const activeSuite = useMemo(() => {
    const normalized = String(suiteId || '').trim().toLowerCase();
    return visibleSuites.find((s) => s.id === normalized) || visibleSuites[0] || null;
  }, [visibleSuites, suiteId]);

  const screens = activeSuite?.screens || [];

  return (
    <div
      className="lp-radial-hub flex flex-col min-h-screen lg:h-screen lg:overflow-hidden"
      dir="rtl"
      data-testid="suite-portal-view"
    >
      <PlumOrganicBackdrop />

      {/* Luminous Ambient Halo Behind Center Medallions */}
      <div
        className="lp-radial-ring-halo pointer-events-none absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[360px] h-[360px] sm:w-[540px] sm:h-[540px] rounded-full opacity-80"
        aria-hidden="true"
      />

      {/* Light Floating Topbar */}
      <header className="lp-radial-topbar relative z-20 w-full px-5 sm:px-10 pt-4 pb-2 flex flex-wrap items-center justify-between gap-3 shrink-0">
        <button
          type="button"
          onClick={onBackToHub}
          data-testid="suite-portal-back-btn"
          className="lp-radial-pill-btn no-lift h-8 px-3.5 rounded-xl bg-white/10 hover:bg-white/[0.18] border border-white/15 backdrop-blur-md text-xs font-bold flex items-center gap-2 cursor-pointer"
          title="العودة إلى البوابة الرئيسية (/hub)"
        >
          <span aria-hidden="true">←</span>
          <span>العودة للبوابة الرئيسية</span>
        </button>

        <RadialUtilityControls
          systemCurrency={systemCurrency}
          setSystemCurrency={setSystemCurrency}
          onOpenQuickJump={onOpenQuickJump}
          onLogout={onLogout}
        />
      </header>

      {/* Centered Clean Medallions Stage */}
      <main className="relative z-10 flex-1 w-full px-5 sm:px-8 py-6 lg:py-0 flex flex-col items-center justify-center">
        {activeSuite ? (
          <div className="w-full max-w-[1040px] mx-auto flex flex-col items-center gap-8 sm:gap-10">
            {/* Suite Heading */}
            <div className="text-center flex flex-col items-center gap-2 max-w-xl px-2">
              <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-white/10 border border-white/15 backdrop-blur-md mb-1">
                <SuiteCardIcon iconKey={activeSuite.iconKey} className="w-4 h-4 shrink-0" />
                <span className="lp-radial-text-accent text-[11px] font-bold">
                  بوابة القسم
                </span>
              </div>
              <h1 className="lp-radial-text-white text-2xl sm:text-3xl lg:text-[34px] font-black tracking-tight leading-tight">
                {activeSuite.title}
              </h1>
              {activeSuite.subtitle && (
                <p className="lp-radial-text-muted text-xs sm:text-sm font-medium leading-relaxed opacity-90">
                  {activeSuite.subtitle}
                </p>
              )}
            </div>

            {/* Balanced Circular Medallions Grid */}
            <div
              className="w-full flex flex-wrap items-start justify-center gap-6 sm:gap-9 lg:gap-11"
              role="list"
              aria-label={`شاشات ${activeSuite.title}`}
            >
              {screens.map((screen) => {
                const ScreenIcon = screen.icon;
                return (
                  <button
                    key={screen.id}
                    type="button"
                    role="listitem"
                    data-testid={`suite-medallion-${screen.id}`}
                    onClick={() => onSelectTab(screen.id)}
                    className="group no-lift flex flex-col items-center text-center w-[144px] sm:w-[164px] cursor-pointer focus:outline-none"
                  >
                    <div
                      className="lp-suite-medallion w-[114px] h-[114px] sm:w-[122px] sm:h-[122px] rounded-full border border-white/25 flex items-center justify-center transition-all duration-300 group-hover:-translate-y-1.5 group-focus-visible:-translate-y-1.5"
                    >
                      {ScreenIcon ? (
                        <ScreenIcon className="w-10 h-10 shrink-0 transition-transform duration-300 group-hover:scale-105" />
                      ) : (
                        <SuiteCardIcon iconKey={activeSuite.iconKey} className="w-10 h-10 shrink-0" />
                      )}
                    </div>

                    <span className="lp-radial-text-white mt-3.5 text-[13.5px] sm:text-sm font-extrabold leading-snug break-words">
                      {screen.label}
                    </span>

                    {screen.description && (
                      <span className="lp-radial-text-muted mt-1 text-[11px] font-medium leading-snug opacity-80 line-clamp-1 max-w-full">
                        {screen.description}
                      </span>
                    )}
                  </button>
                );
              })}
            </div>
          </div>
        ) : (
          <div className="lp-radial-glass-panel rounded-2xl p-6 text-center max-w-sm">
            <p className="lp-radial-text-muted text-sm font-semibold mb-4">
              لا توجد شاشات متاحة داخل هذا القسم لصلاحيات هذا الحساب.
            </p>
            <button
              type="button"
              onClick={onBackToHub}
              className="lp-radial-pill-btn no-lift px-4 py-2 rounded-xl text-xs font-bold cursor-pointer"
            >
              العودة للبوابة الرئيسية
            </button>
          </div>
        )}
      </main>
    </div>
  );
}

export default SuitePortalView;
