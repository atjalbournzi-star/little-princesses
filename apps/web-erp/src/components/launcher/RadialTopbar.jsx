// RadialTopbar.jsx  Transparent Top Header for Radial Launcher Hub

import React from 'react';
import { RadialUtilityControls } from './RadialUtilityControls.jsx';
import { TenantSwitcherBadge } from '../header/TenantSwitcherBadge.jsx';
import { ROLE_CATALOG, normalizeRole } from '../../config/rbac.js';

function cleanBadgeText(value) {
  return String(value || '')
    .replace(/[\u{1F451}\u{1F464}]/gu, '')
    .replace(/\s+/g, ' ')
    .trim();
}

export function RadialTopbar({
  currentUser,
  systemCurrency,
  setSystemCurrency,
  onOpenQuickJump = () => {},
  onLogout = () => {},
}) {
  const roleKey = normalizeRole(currentUser?.role);
  const roleMeta = ROLE_CATALOG.find((r) => r.value === roleKey);
  const rawRoleLabel = currentUser?.role_label || roleMeta?.shortLabel || currentUser?.role || '';
  const rawUserName = currentUser?.full_name || currentUser?.username || '';

  const userName = cleanBadgeText(rawUserName);
  const roleLabel = cleanBadgeText(rawRoleLabel);
  const primaryTitle = userName || roleLabel;
  const showRoleSubtitle = Boolean(
    userName && roleLabel && userName.toLowerCase() !== roleLabel.toLowerCase()
  );

  return (
    <header className="lp-radial-topbar relative z-20 w-full px-5 sm:px-10 pt-4 pb-2 flex flex-wrap items-center justify-between gap-3">
      {/* User identity & monochrome brand crown badge */}
      <div className="flex items-center gap-3 min-w-0">
        <div
          className="lp-radial-glass-panel w-9 h-9 rounded-full flex items-center justify-center shrink-0 lp-radial-text-white"
          aria-hidden="true"
        >
          <svg viewBox="0 0 24 24" fill="none" className="w-4 h-4">
            <path
              d="M3.5 8.2a1 1 0 0 1 1.56-.42l3.44 2.64 2.24-4.52a1.4 1.4 0 0 1 2.52 0l2.24 4.52 3.44-2.64a1 1 0 0 1 1.56 1.02L18.9 16.5a1.5 1.5 0 0 1-1.47 1.2H6.57A1.5 1.5 0 0 1 5.1 16.5L3.5 8.2Z"
              stroke="currentColor"
              strokeWidth="1.7"
              strokeLinejoin="round"
            />
            <path
              d="M6.5 20h11"
              stroke="currentColor"
              strokeWidth="1.7"
              strokeLinecap="round"
            />
          </svg>
        </div>
        <div className="flex flex-col min-w-0">
          {primaryTitle && (
            <span className="lp-radial-text-white text-xs sm:text-sm font-bold truncate">
              {primaryTitle}
            </span>
          )}
          {showRoleSubtitle && (
            <span className="lp-radial-text-accent text-[11px] font-semibold truncate">
              {roleLabel}
            </span>
          )}
        </div>
        <TenantSwitcherBadge userRole={currentUser?.role} variant="radial" dropdownAlign="right" />
      </div>

      {/* Controls: Unified Glass Pills (Sync Status, Quick Jump, Currency Switcher, Logout) */}
      <RadialUtilityControls
        currentUser={currentUser}
        systemCurrency={systemCurrency}
        setSystemCurrency={setSystemCurrency}
        onOpenQuickJump={onOpenQuickJump}
        onLogout={onLogout}
      />
    </header>
  );
}

export default RadialTopbar;