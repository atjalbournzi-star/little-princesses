// RadialWorkspaceLayout.jsx — Full-Width (100%) Workspace Shell with Plum SuiteTopNavBar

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
      ? 'px-2.5 pb-2 pt-0'
      : activeTab === 'orders' || activeTab === 'hr'
        ? 'p-0 overflow-hidden'
        : activeTab === 'products' || activeTab === 'measurement'
          ? 'p-2 overflow-hidden'
          : activeTab === 'customers'
            ? 'px-2.5 sm:px-4 py-1.5'
            : 'p-4 sm:p-6';

  return (
    <div
      className="lp-workspace-shell flex flex-col min-h-screen h-screen w-screen overflow-hidden bg-[var(--lp-workspace-bg)] text-[var(--lp-ws-text)] font-sans"
      dir="rtl"
    >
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

      <div className={`flex-1 w-full overflow-y-auto custom-scrollbar flex flex-col min-h-0 overflow-x-hidden ${viewportPadCls}`}>
        <div className="flex-1 flex flex-col w-full">{children}</div>
      </div>

      {footer}
    </div>
  );
}

export default RadialWorkspaceLayout;
