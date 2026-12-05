// appRouteHelper.js — Pure URL Path Resolver, Nav Mode Persistence & RBAC Route Guard

import { useEffect } from 'react';
import { getAllowedTabs, canAccessTab } from '../../config/rbac.js';
import { ALL_TABS } from '../../config/navigationTabs.js';
import { getVisibleSuites } from '../../config/suiteRegistry.js';

export const NAV_MODE_STORAGE_KEY = 'lp_nav_mode';

export function getStoredNavMode() {
  try {
    return localStorage.getItem(NAV_MODE_STORAGE_KEY) === 'sidebar' ? 'sidebar' : 'radial';
  } catch (e) {
    return 'radial';
  }
}

export function setStoredNavMode(mode) {
  const normalized = mode === 'sidebar' ? 'sidebar' : 'radial';
  try {
    localStorage.setItem(NAV_MODE_STORAGE_KEY, normalized);
  } catch (e) {}
  return normalized;
}

export function isRadialHubPath(pathname, navMode = 'radial') {
  const normalized = String(pathname || '/').trim().toLowerCase().replace(/\/+$/, '') || '/';
  if (normalized === '/hub' || normalized.startsWith('/hub/')) return true;
  return navMode === 'radial' && normalized === '/';
}

export function extractSuiteIdFromPath(pathname) {
  const normalized = String(pathname || '/').trim().replace(/^\/+|\/+$/g, '');
  const parts = normalized.split('/');
  if ((parts[0] || '').toLowerCase() === 'suite' && parts[1]) {
    return parts[1].toLowerCase();
  }
  return null;
}

export function isSuiteBaseWithoutId(pathname) {
  const normalized = String(pathname || '/').trim().toLowerCase().replace(/\/+$/, '');
  return normalized === '/suite';
}

const ROUTE_ALIASES = {
  production: 'factory',
  qa: 'feedback',
  journals: 'journal',
  'fixed-assets': 'fixed_assets',
  assets: 'fixed_assets',
};

export function extractTabFromPath(pathname, navMode = 'radial') {
  if (isRadialHubPath(pathname, navMode)) return 'hub';
  if (extractSuiteIdFromPath(pathname) || isSuiteBaseWithoutId(pathname)) return 'suite';
  const seg = String(pathname || '/').replace(/^\/+|\/+$/g, '').split('/')[0].toLowerCase();
  return ROUTE_ALIASES[seg] || seg || 'dashboard';
}

export function useTabAccessSync({
  isHubRoute,
  activeSuiteId,
  pathname,
  currentUser,
  activeTab,
  setActiveTab,
  onGoHub,
}) {
  useEffect(() => {
    if (isHubRoute) return;
    if (isSuiteBaseWithoutId(pathname)) {
      if (onGoHub) onGoHub();
      return;
    }
    if (activeSuiteId) {
      const visibleSuites = getVisibleSuites(currentUser, ALL_TABS);
      if (!visibleSuites.some((s) => s.id === activeSuiteId) && onGoHub) {
        onGoHub();
      }
      return;
    }
    if (!canAccessTab(currentUser, activeTab)) {
      const allowed = getAllowedTabs(currentUser);
      setActiveTab(allowed[0] || 'dashboard');
    }
  }, [isHubRoute, activeSuiteId, pathname, currentUser, activeTab, setActiveTab, onGoHub]);
}
