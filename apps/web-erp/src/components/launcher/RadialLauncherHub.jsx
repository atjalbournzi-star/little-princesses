// RadialLauncherHub.jsx — Exact Plum & Magenta C-Ring Application Launcher Hub

import React, { useState, useEffect, useMemo, useCallback } from 'react';
import { ALL_TABS } from '../../config/navigationTabs.js';
import { getVisibleSuites, getVisibleScreensFlat } from '../../config/suiteRegistry.js';
import { BrandService } from '../../services/brandService.js';
import { RadialTopbar } from './RadialTopbar.jsx';
import { RadialBrandPanel } from './RadialBrandPanel.jsx';
import { RadialRingSvg } from './RadialRingSvg.jsx';
import { PlumOrganicBackdrop } from './PlumOrganicBackdrop.jsx';
import { SuiteCardIcon } from './SuiteIcons.jsx';
import { QuickJumpModal } from './QuickJumpModal.jsx';

export function RadialLauncherHub({
  currentUser,
  brandProfile: propBrandProfile,
  systemCurrency,
  setSystemCurrency,
  onSelectTab = () => {},
  onOpenSuite = () => {},
  onOpenQuickJump: propOnOpenQuickJump,
  onLogout = () => {},
}) {
  const isParentQuickJump = typeof propOnOpenQuickJump === 'function';
  const [brandProfile, setBrandProfile] = useState(
    () => propBrandProfile || BrandService.getProfile()
  );
  const [quickJumpOpen, setQuickJumpOpen] = useState(false);

  useEffect(() => {
    if (propBrandProfile) setBrandProfile(propBrandProfile);
  }, [propBrandProfile]);

  useEffect(() => {
    const onBrandChanged = (e) => {
      if (e?.detail) setBrandProfile(e.detail);
    };
    window.addEventListener('erp:brandProfileChanged', onBrandChanged);
    return () => window.removeEventListener('erp:brandProfileChanged', onBrandChanged);
  }, []);

  const visibleSuites = useMemo(
    () => getVisibleSuites(currentUser, ALL_TABS),
    [currentUser]
  );

  const visibleScreens = useMemo(
    () => getVisibleScreensFlat(currentUser, ALL_TABS),
    [currentUser]
  );

  const [activeSuiteId, setActiveSuiteId] = useState(() => visibleSuites[0]?.id || null);

  useEffect(() => {
    if (!visibleSuites.some((s) => s.id === activeSuiteId)) {
      setActiveSuiteId(visibleSuites[0]?.id || null);
    }
  }, [visibleSuites, activeSuiteId]);

  useEffect(() => {
    if (isParentQuickJump) return undefined;
    const onKeyDown = (e) => {
      if ((e.ctrlKey || e.metaKey) && (e.code === 'KeyK' || String(e.key).toLowerCase() === 'k')) {
        e.preventDefault();
        setQuickJumpOpen((prev) => !prev);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [isParentQuickJump]);

  const activeSuite = useMemo(
    () => visibleSuites.find((s) => s.id === activeSuiteId) || visibleSuites[0] || null,
    [visibleSuites, activeSuiteId]
  );

  const handleSelectSuite = useCallback(
    (suite) => {
      if (!suite || !suite.screens?.length) return;
      setActiveSuiteId(suite.id);
      if (suite.screens.length === 1) {
        onSelectTab(suite.screens[0].id);
        return;
      }
      onOpenSuite(suite.id);
    },
    [onSelectTab, onOpenSuite]
  );

  return (
    <div className="lp-radial-hub flex flex-col min-h-screen lg:h-screen lg:overflow-hidden" dir="rtl">
      <PlumOrganicBackdrop />

      <RadialTopbar
        currentUser={currentUser}
        systemCurrency={systemCurrency}
        setSystemCurrency={setSystemCurrency}
        onOpenQuickJump={isParentQuickJump ? propOnOpenQuickJump : () => setQuickJumpOpen(true)}
        onLogout={onLogout}
      />

      <main className="relative z-10 flex-1 w-full px-5 sm:px-8 py-4 lg:py-0 flex items-center justify-center">
        {/* Desktop (>= 900px): Cohesive centerpiece — Left (1.15fr): Magenta C-Ring, Right (0.85fr): RTL Brand + Sub-screens */}
        <div
          className="lp-radial-desktop-stage w-full max-w-[1140px] mx-auto grid grid-cols-[1.15fr_0.85fr] lg:grid-cols-[1.15fr_0.85fr] items-center gap-6"
          dir="ltr"
        >
          <div className="flex items-center justify-center">
            <RadialRingSvg
              suites={visibleSuites}
              activeSuiteId={activeSuite?.id}
              onHoverSuite={setActiveSuiteId}
              onSelectSuite={handleSelectSuite}
            />
          </div>
          <div className="flex items-center justify-start" dir="rtl">
            <RadialBrandPanel
              brandProfile={brandProfile}
              activeSuite={activeSuite}
              onSelectTab={onSelectTab}
            />
          </div>
        </div>

        {/* Mobile / Tablet (< 900px): Responsive Gradient Magenta Cards Grid */}
        <div className="lp-radial-mobile-stage w-full grid-cols-1 sm:grid-cols-2 gap-4 py-2">
          <div className="sm:col-span-2 mb-2">
            <RadialBrandPanel
              brandProfile={brandProfile}
              activeSuite={activeSuite}
              onSelectTab={onSelectTab}
              showPreviewPanel={false}
            />
          </div>
          {visibleSuites.map((suite) => (
            <div key={suite.id} className="lp-radial-mobile-card rounded-2xl p-4 flex flex-col gap-3">
              <button
                type="button"
                onClick={() => handleSelectSuite(suite)}
                className="no-lift flex items-center gap-3 text-right cursor-pointer"
              >
                <div className="w-10 h-10 rounded-xl bg-white/20 flex items-center justify-center shrink-0">
                  <SuiteCardIcon iconKey={suite.iconKey} className="w-5 h-5" />
                </div>
                <div className="min-w-0">
                  <h3 className="lp-radial-text-white text-sm font-extrabold">{suite.title}</h3>
                  <p className="lp-radial-text-muted text-[11px] leading-snug">{suite.subtitle}</p>
                </div>
              </button>
              <div className="flex flex-wrap gap-1.5">
                {suite.screens.map((screen) => (
                  <button
                    key={screen.id}
                    type="button"
                    onClick={() => onSelectTab(screen.id)}
                    className="lp-radial-pill-btn no-lift px-2.5 py-1.5 rounded-lg text-xs font-bold cursor-pointer"
                  >
                    {screen.label}
                  </button>
                ))}
              </div>
            </div>
          ))}
        </div>
      </main>

      {!isParentQuickJump && (
        <QuickJumpModal
          isOpen={quickJumpOpen}
          screens={visibleScreens}
          onClose={() => setQuickJumpOpen(false)}
          onSelect={onSelectTab}
        />
      )}
    </div>
  );
}

export default RadialLauncherHub;
