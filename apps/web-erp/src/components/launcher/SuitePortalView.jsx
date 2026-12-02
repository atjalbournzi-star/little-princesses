// SuitePortalView.jsx — Luminous 3D Glass Orb Inner Suite Portal (/suite/:suiteId)

import React, { useMemo } from 'react';
import { ALL_TABS } from '../../config/navigationTabs.js';
import { getVisibleSuites } from '../../config/suiteRegistry.js';
import { PlumOrganicBackdrop } from './PlumOrganicBackdrop.jsx';
import { RadialUtilityControls } from './RadialUtilityControls.jsx';
import { Glass3DSuiteIcon } from './Glass3DSuiteIcons.jsx';
import { Glass3DScreenIcon } from './Glass3DScreenIcons.jsx';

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
      className="lp-radial-hub flex flex-col min-h-screen overflow-x-hidden"
      dir="rtl"
      data-testid="suite-portal-view"
    >
      <PlumOrganicBackdrop />

      {/* Luminous Ambient Halo Behind Center Orbs */}
      <div
        className="lp-radial-ring-halo pointer-events-none absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[380px] h-[380px] sm:w-[580px] sm:h-[580px] rounded-full opacity-80"
        aria-hidden="true"
      />

      {/* Light Floating Topbar */}
      <header className="lp-radial-topbar relative z-20 w-full px-5 sm:px-10 pt-4 pb-2 flex flex-wrap items-center justify-between gap-3 shrink-0">
        <button
          type="button"
          onClick={onBackToHub}
          data-testid="suite-portal-back-btn"
          className="lp-radial-pill-btn no-lift h-8 px-3.5 rounded-xl backdrop-blur-md text-xs font-bold flex items-center gap-2 cursor-pointer"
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

      {/* Centered Luminous 3D Glass Orbs Stage */}
      <main className="relative z-10 flex-1 w-full px-5 sm:px-8 py-6 lg:py-4 flex flex-col items-center justify-center">
        {activeSuite ? (
          <div className="w-full max-w-[1160px] mx-auto flex flex-col items-center gap-8 sm:gap-10">
            {/* Suite Heading */}
            <div className="text-center flex flex-col items-center gap-2 max-w-2xl px-2">
              <div className="lp-radial-pill-btn inline-flex items-center gap-2 px-3.5 py-1 rounded-full mb-1">
                <Glass3DSuiteIcon iconKey={activeSuite.iconKey} className="w-4 h-4 shrink-0" />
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

            {/* Balanced Luminous 3D Glass Orbs Grid */}
            <div
              className="w-full flex flex-wrap items-start justify-center gap-6 sm:gap-8 lg:gap-10"
              role="list"
              aria-label={`شاشات ${activeSuite.title}`}
            >
              {screens.map((screen) => (
                <button
                  key={screen.id}
                  type="button"
                  role="listitem"
                  data-testid={`suite-medallion-${screen.id}`}
                  onClick={() => onSelectTab(screen.id)}
                  className="group no-lift flex flex-col items-center text-center w-[180px] sm:w-[215px] lg:w-[230px] cursor-pointer focus:outline-none"
                >
                  <div className="relative flex items-center justify-center">
                    <span
                      className="lp-suite-orb-aura absolute -inset-3 rounded-full"
                      aria-hidden="true"
                    />
                    <div
                      className="lp-suite-orb w-[132px] h-[132px] sm:w-[144px] sm:h-[144px] rounded-full flex items-center justify-center overflow-hidden group-hover:-translate-y-2 group-hover:scale-[1.03] group-focus-visible:-translate-y-2 group-focus-visible:scale-[1.03]"
                    >
                      <span
                        className="lp-suite-orb-specular absolute top-1.5 inset-x-4 h-12 rounded-full opacity-90"
                        aria-hidden="true"
                      />
                      <Glass3DScreenIcon
                        screenId={screen.id}
                        className="relative z-10 w-14 h-14 sm:w-16 sm:h-16 shrink-0 transition-transform duration-300 group-hover:scale-105"
                      />
                    </div>
                  </div>

                  <div className="mt-4 w-full max-w-[230px] flex flex-col items-center gap-1.5">
                    <span className="lp-radial-text-white text-sm sm:text-[15px] font-extrabold leading-snug">
                      {screen.label}
                    </span>

                    {screen.description && (
                      <span className="lp-radial-text-muted text-[11.5px] sm:text-xs font-medium leading-relaxed opacity-85">
                        {screen.description}
                      </span>
                    )}
                  </div>
                </button>
              ))}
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
