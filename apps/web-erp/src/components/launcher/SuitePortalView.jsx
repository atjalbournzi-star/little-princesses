// SuitePortalView.jsx — Crystal Orbital Lenses Inner Suite Portal (/suite/:suiteId)

import React, { useMemo, useEffect, useRef } from 'react';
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
  const isMultiRow = screens.length > 5;
  const hubRef = useRef(null);

  useEffect(() => {
    if (hubRef.current) hubRef.current.scrollTop = 0;
    const rootEl = document.getElementById('root');
    if (rootEl) rootEl.scrollTop = 0;
    window.scrollTo(0, 0);
  }, [suiteId]);

  return (
    <div
      ref={hubRef}
      className={`lp-radial-hub flex flex-col ${isMultiRow ? 'min-h-screen overflow-y-auto' : 'h-screen lg:overflow-hidden'}`}
      dir="rtl"
      data-testid="suite-portal-view"
    >
      <PlumOrganicBackdrop />

      {/* Warm Ambient Halo Behind Center Orbital Lenses */}
      <div
        className="lp-radial-ring-halo pointer-events-none absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[380px] h-[380px] sm:w-[580px] sm:h-[580px] rounded-full opacity-75"
        aria-hidden="true"
      />

      {/* Floating Topbar */}
      <header className="lp-radial-topbar relative z-20 w-full px-5 sm:px-10 pt-4 pb-2 flex flex-wrap items-center justify-between gap-3 shrink-0">
        <button
          type="button"
          onClick={onBackToHub}
          data-testid="suite-portal-back-btn"
          className="lp-radial-pill-btn no-lift h-8 px-3.5 rounded-xl backdrop-blur-md text-xs font-bold flex items-center gap-2 cursor-pointer"
          title="العودة إلى البوابة الرئيسية (/hub)"
        >
          <span aria-hidden="true">→</span>
          <span>العودة للبوابة الرئيسية</span>
        </button>

        <RadialUtilityControls
        currentUser={currentUser}
          systemCurrency={systemCurrency}
          setSystemCurrency={setSystemCurrency}
          onOpenQuickJump={onOpenQuickJump}
          onLogout={onLogout}
        />
      </header>

      {/* Centered Crystal Lenses on Orbital Track */}
      <main className={`relative z-10 flex-1 w-full px-5 sm:px-8 ${isMultiRow ? 'py-4' : 'py-6 lg:py-0'} flex flex-col items-center justify-center`}>
        {activeSuite ? (
          <div className={`w-full max-w-[1160px] mx-auto flex flex-col items-center ${isMultiRow ? 'gap-5 lg:gap-6' : 'gap-8 lg:gap-10'}`}>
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

            {/* Horizontal Orbital Line + Crystal Lenses */}
            <div className="relative w-full flex items-start justify-center">
              {!isMultiRow && (
                <div className="lp-suite-orbital-track hidden lg:flex items-center justify-between absolute left-6 right-6 top-[81px] h-px z-0" aria-hidden="true">
                  <span className="lp-suite-orbital-node w-2 h-2 rounded-full" />
                  <span className="lp-suite-orbital-node w-2 h-2 rounded-full" />
                </div>
              )}

              <div
                className={isMultiRow ? 'relative z-10 w-full max-w-[820px] grid grid-cols-2 md:grid-cols-3 gap-x-6 gap-y-5 justify-items-center' : 'relative z-10 w-full flex flex-wrap lg:flex-nowrap items-start justify-center gap-6 sm:gap-7 lg:gap-6'}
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
                    className={`group no-lift flex flex-col items-center text-center ${isMultiRow ? 'w-full max-w-[220px]' : 'w-[176px] sm:w-[190px] lg:w-[184px]'} cursor-pointer focus:outline-none`}
                  >
                    <div className="relative flex items-center justify-center">
                      <span
                        className="lp-suite-orb-aura absolute -inset-3 rounded-full"
                        aria-hidden="true"
                      />
                      <div
                        className={`lp-suite-orb ${isMultiRow ? 'w-[114px] h-[114px] sm:w-[122px] sm:h-[122px]' : 'w-[148px] h-[148px] sm:w-[156px] sm:h-[156px] lg:w-[162px] lg:h-[162px]'} rounded-full flex items-center justify-center overflow-hidden group-hover:-translate-y-1.5 group-hover:scale-[1.03] group-focus-visible:-translate-y-1.5 group-focus-visible:scale-[1.03]`}
                      >
                        <span
                          className="lp-suite-lens-inner-ring absolute inset-2.5 rounded-full"
                          aria-hidden="true"
                        />
                        <span
                          className="lp-suite-orb-specular absolute top-1.5 inset-x-4 h-12 rounded-full opacity-90"
                          aria-hidden="true"
                        />
                        <Glass3DScreenIcon
                          screenId={screen.id}
                          className={`relative z-10 ${isMultiRow ? 'w-10 h-10 sm:w-11 sm:h-11' : 'w-12 h-12 sm:w-14 sm:h-14'} shrink-0 transition-transform duration-300 group-hover:scale-105`}
                        />
                      </div>
                    </div>

                    <div className={`${isMultiRow ? 'mt-2.5 gap-1' : 'mt-4 gap-1.5'} w-full flex flex-col items-center px-1`}>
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
