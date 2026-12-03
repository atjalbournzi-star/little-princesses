// RadialWorkspaceLayout.jsx — Full-Width Sculpted Crystal Workspace Shell with Floating Capsule Topbar

import React from 'react';
import { SuiteTopNavBar } from './SuiteTopNavBar.jsx';

export function RadialWorkspaceLayout({
  activeTab = 'dashboard',
  setActiveTab = () => {},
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
  footer,
  children,
}) {
  const viewportPadCls =
    activeTab === 'dashboard'
      ? 'px-3 sm:px-5 pb-2 pt-1'
      : activeTab === 'orders' || activeTab === 'hr'
        ? 'p-0 overflow-hidden'
        : activeTab === 'products' || activeTab === 'measurement'
          ? 'px-3 sm:px-5 py-2 overflow-hidden'
          : activeTab === 'customers'
            ? 'px-3 sm:px-5 py-1.5'
            : 'px-3 sm:px-5 py-3 sm:py-4';

  return (
    <div
      className="lp-workspace-shell relative isolate flex flex-col min-h-screen h-screen w-screen overflow-hidden bg-[var(--lp-ws-canvas)] text-[var(--lp-ws-text)] font-sans"
      dir="rtl"
    >
      {/* Ambient Light Layer for Frosted Crystal Refraction */}
      <div className="fixed inset-0 z-0 pointer-events-none overflow-hidden" aria-hidden="true">
        <div className="lp-ambient-orb-1 absolute -top-32 right-[6%] w-[540px] h-[540px] rounded-full blur-3xl" />
        <div className="lp-ambient-orb-2 absolute -bottom-40 left-[4%] w-[620px] h-[620px] rounded-full blur-3xl" />
        <div className="lp-ambient-orb-3 absolute top-[32%] left-[38%] w-[440px] h-[440px] rounded-full blur-3xl" />
      </div>

      <div className="relative w-full px-3 sm:px-5 pt-2.5 pb-1.5 shrink-0 z-30">
        <SuiteTopNavBar
          activeTab={activeTab}
          setActiveTab={setActiveTab}
          currentUser={currentUser}
          systemCurrency={systemCurrency}
          setSystemCurrency={setSystemCurrency}
          navMode={navMode}
          onGoHub={onGoHub}
          onOpenSuite={onOpenSuite}
          onToggleNavMode={onToggleNavMode}
          onOpenQuickJump={onOpenQuickJump}
          onOpenLogin={onOpenLogin}
          onOpenUsersModal={onOpenUsersModal}
          onOpenQuickAddCustomer={onOpenQuickAddCustomer}
          onLogout={onLogout}
        />
      </div>

      <div className={`relative z-10 flex-1 w-full overflow-y-auto custom-scrollbar flex flex-col min-h-0 overflow-x-hidden ${viewportPadCls}`}>
        <div className="flex-1 flex flex-col w-full">{children}</div>
      </div>

      {footer}
    </div>
  );
}

export default RadialWorkspaceLayout;
