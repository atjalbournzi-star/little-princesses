// AppWorkspaceShell.jsx — Authenticated Route Switch (Radial Hub, Full-Width Suite Topbar, Classic Sidebar) & Global Ctrl+K

import React, { useState, useEffect, useMemo } from 'react';
import { ALL_TABS } from '../../config/navigationTabs.js';
import { getVisibleScreensFlat } from '../../config/suiteRegistry.js';
import { AppLayout } from '../AppLayout.jsx';
import { RadialWorkspaceLayout } from '../layout/RadialWorkspaceLayout.jsx';
import { RadialLauncherHub } from '../launcher/RadialLauncherHub.jsx';
import { SuitePortalView } from '../launcher/SuitePortalView.jsx';
import { QuickJumpModal } from '../launcher/QuickJumpModal.jsx';
import { AppRouter } from './AppRouter.jsx';

export function AppWorkspaceShell({
  isHubRoute,
  activeSuiteId = null,
  navMode = 'radial',
  activeTab,
  setActiveTab,
  onGoHub,
  onOpenSuite,
  onToggleNavMode,
  currentUser,
  brandProfile,
  systemCurrency,
  setSystemCurrency,
  isSidebarCollapsed,
  setIsSidebarCollapsed,
  onOpenLogin,
  onOpenUsersModal,
  onOpenQuickAddCustomer,
  onLogout,
  showToast,
  appData,
}) {
  const [quickJumpOpen, setQuickJumpOpen] = useState(false);

  const visibleScreens = useMemo(
    () => getVisibleScreensFlat(currentUser, ALL_TABS),
    [currentUser]
  );

  useEffect(() => {
    const onKeyDown = (e) => {
      if ((e.ctrlKey || e.metaKey) && (e.code === 'KeyK' || String(e.key).toLowerCase() === 'k')) {
        e.preventDefault();
        setQuickJumpOpen((prev) => !prev);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, []);

  const footerNode = activeTab !== 'orders' && activeTab !== 'hr' && activeTab !== 'measurement' && (
    <footer className="mt-auto h-7 min-h-[28px] px-4 text-[10.5px] bg-[var(--lp-ws-surface)] text-[var(--lp-ws-text-muted)] border-t border-[var(--lp-ws-border)] flex items-center justify-between shrink-0 select-none z-20">
      <div className="flex items-center gap-1.5 truncate">
        <span className="font-bold text-[var(--lp-plum-mid)] dark:text-[var(--lp-wedge-hover)]">{brandProfile.name || ''}</span>
        {brandProfile.tagline && (
          <React.Fragment>
            <span>•</span>
            <span className="truncate">{brandProfile.tagline}</span>
          </React.Fragment>
        )}
      </div>
      <span
        className="text-[9.5px] font-mono font-bold px-2 py-0.5 rounded-full border shrink-0"
        style={{
          backgroundColor: 'var(--lp-ws-medallion-bg)',
          color: 'var(--lp-ws-medallion-fg)',
          borderColor: 'var(--lp-ws-medallion-border)',
        }}
      >
        v2.2
      </span>
    </footer>
  );

  const routerNode = (
    <AppRouter
      activeTab={activeTab}
      setActiveTab={setActiveTab}
      currentUser={currentUser}
      systemCurrency={systemCurrency}
      showToast={showToast}
      {...appData}
    />
  );

  return (
    <React.Fragment>
      {isHubRoute ? (
        <RadialLauncherHub
          currentUser={currentUser}
          brandProfile={brandProfile}
          systemCurrency={systemCurrency}
          setSystemCurrency={setSystemCurrency}
          onSelectTab={setActiveTab}
          onOpenSuite={onOpenSuite}
          onOpenQuickJump={() => setQuickJumpOpen(true)}
          onLogout={onLogout}
        />
      ) : activeSuiteId ? (
        <SuitePortalView
          suiteId={activeSuiteId}
          currentUser={currentUser}
          systemCurrency={systemCurrency}
          setSystemCurrency={setSystemCurrency}
          onBackToHub={onGoHub}
          onSelectTab={setActiveTab}
          onOpenQuickJump={() => setQuickJumpOpen(true)}
          onLogout={onLogout}
        />
      ) : navMode === 'radial' ? (
        <RadialWorkspaceLayout
          activeTab={activeTab}
          setActiveTab={setActiveTab}
          currentUser={currentUser}
          systemCurrency={systemCurrency}
          setSystemCurrency={setSystemCurrency}
          navMode={navMode}
          onGoHub={onGoHub}
          onOpenSuite={onOpenSuite}
          onToggleNavMode={onToggleNavMode}
          onOpenQuickJump={() => setQuickJumpOpen(true)}
          onOpenLogin={onOpenLogin}
          onOpenUsersModal={onOpenUsersModal}
          onOpenQuickAddCustomer={onOpenQuickAddCustomer}
          onLogout={onLogout}
          footer={footerNode}
        >
          {routerNode}
        </RadialWorkspaceLayout>
      ) : (
        <AppLayout
          activeTab={activeTab}
          setActiveTab={setActiveTab}
          currentUser={currentUser}
          systemCurrency={systemCurrency}
          setSystemCurrency={setSystemCurrency}
          isSidebarCollapsed={isSidebarCollapsed}
          setIsSidebarCollapsed={setIsSidebarCollapsed}
          onToggleNavMode={onToggleNavMode}
          onOpenLogin={onOpenLogin}
          onOpenUsersModal={onOpenUsersModal}
          onOpenQuickAddCustomer={onOpenQuickAddCustomer}
          onLogout={onLogout}
          footer={footerNode}
        >
          {routerNode}
        </AppLayout>
      )}

      <QuickJumpModal
        isOpen={quickJumpOpen}
        screens={visibleScreens}
        onClose={() => setQuickJumpOpen(false)}
        onSelect={setActiveTab}
      />
    </React.Fragment>
  );
}

export default AppWorkspaceShell;
