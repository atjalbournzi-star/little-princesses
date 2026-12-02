// App.jsx — Central Application Orchestrator & React Router Layout Coordinator

import React, { useState, useCallback } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { AppModals } from './components/app/AppModals.jsx';
import { AppWorkspaceShell } from './components/app/AppWorkspaceShell.jsx';
import {
  getStoredNavMode,
  setStoredNavMode,
  isRadialHubPath,
  extractSuiteIdFromPath,
  extractTabFromPath,
  useTabAccessSync,
} from './components/app/appRouteHelper.js';
import { useAppBootstrap } from './components/app/useAppBootstrap.js';
import { useAppData } from './components/app/useAppData.js';
import { Toast } from './components/Toast.jsx';
import { LoginModal } from './components/LoginModal.jsx';
import { getAllowedTabs } from './config/rbac.js';
import { DEFINITIONS as CURRENCY_DEFS } from './services/currency/currencyRates.js';
import { BrandService } from './services/brandService.js';
import { authAPI } from './services/api/authApi.js';

export function App() {
  const location = useLocation();
  const navigate = useNavigate();
  const [navMode, setNavMode] = useState(() => getStoredNavMode());
  const isHubRoute = isRadialHubPath(location.pathname, navMode);
  const activeSuiteId = extractSuiteIdFromPath(location.pathname);
  const activeTab = extractTabFromPath(location.pathname, navMode);

  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [authChecked, setAuthChecked] = useState(false);
  const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);
  const [toast, setToast] = useState(null);
  const [loginModalOpen, setLoginModalOpen] = useState(false);
  const [usersModalOpen, setUsersModalOpen] = useState(false);
  const [brandProfile, setBrandProfile] = useState(() => BrandService.getProfile());

  const [currentUser, setCurrentUser] = useState(() => {
    try {
      const token = localStorage.getItem('erp_auth_token');
      const stored = localStorage.getItem('erp_active_user');
      if (token && stored) return JSON.parse(stored);
    } catch (e) {}
    return null;
  });

  const [systemCurrency, setSystemCurrency] = useState(() => {
    try {
      const stored = localStorage.getItem('erp_system_currency');
      return CURRENCY_DEFS.find((c) => c.code === stored) || CURRENCY_DEFS[0];
    } catch (e) {
      return CURRENCY_DEFS[0];
    }
  });

  const setActiveTab = useCallback((tab) => {
    const clean = String(tab || 'dashboard').replace(/^\/+/, '');
    navigate(`/${clean}`);
  }, [navigate]);

  const appData = useAppData({ activeTab, isAuthenticated, currentUser });

  const showToast = useCallback((msg) => {
    const text = typeof msg === 'object' ? (msg.message || String(msg)) : String(msg);
    setToast(text);
    setTimeout(() => setToast(null), 3500);
  }, []);

  const handleGoHub = useCallback(() => {
    navigate('/hub');
  }, [navigate]);

  const handleOpenSuite = useCallback((suiteId) => {
    if (suiteId) navigate(`/suite/${suiteId}`);
  }, [navigate]);

  useTabAccessSync({
    isHubRoute,
    activeSuiteId,
    pathname: location.pathname,
    currentUser,
    activeTab,
    setActiveTab,
    onGoHub: handleGoHub,
  });

  useAppBootstrap({
    setCurrentUser,
    setIsAuthenticated,
    setLoginModalOpen,
    setAuthChecked,
    setSystemCurrency,
    setBrandProfile,
    showToast,
  });

  const handleToggleNavMode = useCallback(() => {
    const next = navMode === 'radial' ? 'sidebar' : 'radial';
    setNavMode(setStoredNavMode(next));
    if (next === 'sidebar' && (isRadialHubPath(location.pathname, 'radial') || Boolean(activeSuiteId))) {
      const allowed = getAllowedTabs(currentUser);
      navigate(`/${allowed[0] || 'dashboard'}`, { replace: true });
    }
  }, [navMode, location.pathname, activeSuiteId, currentUser, navigate]);

  const handleLoginSuccess = useCallback((user) => {
    setCurrentUser(user);
    setIsAuthenticated(true);
    setLoginModalOpen(false);
    BrandService.syncFromBackend().catch(() => {});
    showToast(`مرحباً بك ${user.full_name || user.username} 👤`);
    if (navMode === 'radial') {
      navigate('/hub', { replace: true });
    }
  }, [navMode, navigate, showToast]);

  const handleOpenQuickAddCustomer = useCallback(() => {
    setActiveTab('customers');
    setTimeout(() => {
      window.dispatchEvent(new CustomEvent('erp:openCustomerPortalCreate'));
    }, 0);
  }, [setActiveTab]);

  const handleLogout = useCallback(() => {
    authAPI.logout();
    setIsAuthenticated(false);
    setCurrentUser(null);
    showToast('👋 تم تسجيل الخروج بنجاح');
    setLoginModalOpen(true);
    if (navMode === 'radial') {
      navigate('/', { replace: true });
    }
  }, [navMode, navigate, showToast]);

  if (!authChecked) {
    return (
      <div className="min-h-screen w-screen flex flex-col items-center justify-center gap-3 p-6 text-center bg-[#F8FAFC] dark:bg-[#0F172A] text-[#0F172A] dark:text-slate-100" dir="rtl">
        <div className="w-9 h-9 border-2 border-[#E11D48]/30 border-t-[#E11D48] rounded-full animate-spin" />
        <p className="text-xs font-bold opacity-75">جاري التحقق من الجلسة وتهيئة البوابة...</p>
      </div>
    );
  }

  if (!isAuthenticated) {
    return (
      <React.Fragment>
        <Toast toast={toast} onClose={() => setToast(null)} />
        <LoginModal
          isOpen
          onClose={() => {}}
          onLoginSuccess={handleLoginSuccess}
          showToast={showToast}
        />
      </React.Fragment>
    );
  }

  return (
    <React.Fragment>
      <AppWorkspaceShell
        isHubRoute={isHubRoute}
        activeSuiteId={activeSuiteId}
        navMode={navMode}
        activeTab={activeTab}
        setActiveTab={setActiveTab}
        onGoHub={handleGoHub}
        onOpenSuite={handleOpenSuite}
        onToggleNavMode={handleToggleNavMode}
        currentUser={currentUser}
        brandProfile={brandProfile}
        systemCurrency={systemCurrency}
        setSystemCurrency={setSystemCurrency}
        isSidebarCollapsed={isSidebarCollapsed}
        setIsSidebarCollapsed={setIsSidebarCollapsed}
        onOpenLogin={() => setLoginModalOpen(true)}
        onOpenUsersModal={() => setUsersModalOpen(true)}
        onOpenQuickAddCustomer={handleOpenQuickAddCustomer}
        onLogout={handleLogout}
        showToast={showToast}
        appData={appData}
      />
      <AppModals
        toast={toast} setToast={setToast} loginModalOpen={loginModalOpen} setLoginModalOpen={setLoginModalOpen}
        usersModalOpen={usersModalOpen} setUsersModalOpen={setUsersModalOpen} currentUser={currentUser}
        setCurrentUser={setCurrentUser} onLoginSuccess={handleLoginSuccess} showToast={showToast}
      />
    </React.Fragment>
  );
}

export default App;
