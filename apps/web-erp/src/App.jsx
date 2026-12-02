// App.jsx — Central Application Orchestrator & React Router Layout Coordinator

import React, { useState, useEffect, useCallback } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { AppRouter } from './components/app/AppRouter.jsx';
import { AppModals } from './components/app/AppModals.jsx';
import { useAppData } from './components/app/useAppData.js';
import { AppLayout } from './components/AppLayout.jsx';
import { Toast } from './components/Toast.jsx';
import { LoginModal } from './components/LoginModal.jsx';
import { BrandService } from './services/brandService.js';
import { authAPI } from './services/api/authApi.js';
import { LP_OFFLINE_MSG } from './services/api/networkResilience.js';
import { getAllowedTabs, canAccessTab } from './config/rbac.js';

const CURRENCY_OPTS = [
  { code: 'YER', symbol: '﷼', label: 'ريال يمني', display: 'YER ﷼', is_base: true },
  { code: 'SAR', symbol: '﷼', label: 'ريال سعودي', display: 'SAR ﷼', is_base: false },
  { code: 'USD', symbol: '$', label: 'دولار أمريكي', display: 'USD $', is_base: false },
];

function extractTabFromPath(pathname) {
  const seg = String(pathname || '/').replace(/^\/+|\/+$/g, '').split('/')[0];
  return seg || 'dashboard';
}

export function App() {
  const location = useLocation();
  const navigate = useNavigate();
  const activeTab = extractTabFromPath(location.pathname);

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
      return CURRENCY_OPTS.find((c) => c.code === stored) || CURRENCY_OPTS[0];
    } catch (e) {
      return CURRENCY_OPTS[0];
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

  useEffect(() => {
    if (!canAccessTab(currentUser, activeTab)) {
      const allowed = getAllowedTabs(currentUser);
      setActiveTab(allowed[0] || 'dashboard');
    }
  }, [currentUser, activeTab, setActiveTab]);

  useEffect(() => {
    let bootTimer = null;
    const token = localStorage.getItem('erp_auth_token');
    if (!token) {
      setIsAuthenticated(false);
      setLoginModalOpen(true);
      setAuthChecked(true);
    } else {
      bootTimer = setTimeout(() => setAuthChecked(true), 9000);
      Promise.resolve(authAPI.getCurrentUser())
        .then((u) => {
          if (u) {
            setCurrentUser(u);
            setIsAuthenticated(true);
            setLoginModalOpen(false);
            BrandService.syncFromBackend().catch(() => {});
          } else {
            setIsAuthenticated(false);
            setLoginModalOpen(true);
          }
        })
        .catch(() => { setIsAuthenticated(false); setLoginModalOpen(true); })
        .finally(() => { if (bootTimer) clearTimeout(bootTimer); setAuthChecked(true); });
    }

    const onUnauth = () => {
      if (bootTimer) clearTimeout(bootTimer);
      setIsAuthenticated(false);
      setCurrentUser(null);
      setLoginModalOpen(true);
      setAuthChecked(true);
    };
    const onNetErr = (e) => showToast(e?.detail?.message || LP_OFFLINE_MSG);
    const onCurr = (e) => { const f = CURRENCY_OPTS.find((c) => c.code === e.detail?.code); if (f) setSystemCurrency(f); };
    const onBrand = (e) => { if (e.detail) setBrandProfile(e.detail); };
    const onInput = (e) => {
      if ((e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA') && typeof e.target.value === 'string' && /[٠-٩]/.test(e.target.value)) {
        e.target.value = e.target.value.replace(/[٠-٩]/g, (c) => '0123456789'['٠١٢٣٤٥٦٧٨٩'.indexOf(c)]);
        e.target.dispatchEvent(new Event('input', { bubbles: true }));
      }
    };

    window.addEventListener('erp:unauthorized', onUnauth);
    window.addEventListener('lp:networkError', onNetErr);
    window.addEventListener('erp:currencyChanged', onCurr);
    window.addEventListener('erp:brandProfileChanged', onBrand);
    document.addEventListener('input', onInput, true);
    return () => {
      window.removeEventListener('erp:unauthorized', onUnauth);
      window.removeEventListener('lp:networkError', onNetErr);
      window.removeEventListener('erp:currencyChanged', onCurr);
      window.removeEventListener('erp:brandProfileChanged', onBrand);
      document.removeEventListener('input', onInput, true);
    };
  }, [showToast]);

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
  }, [showToast]);

  if (!authChecked) {
    return (
      <div className="min-h-screen w-screen flex items-center justify-center bg-[#F8FAFC] dark:bg-[#0F172A] text-[#0F172A] dark:text-slate-100" dir="rtl">
        <div className="w-8 h-8 border-2 border-[#E11D48]/30 border-t-[#E11D48] rounded-full animate-spin" />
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
          onLoginSuccess={(user) => {
            setCurrentUser(user);
            setIsAuthenticated(true);
            setLoginModalOpen(false);
            BrandService.syncFromBackend().catch(() => {});
            showToast(`مرحباً بك ${user.full_name || user.username} 👤`);
          }}
          showToast={showToast}
        />
      </React.Fragment>
    );
  }

  return (
    <React.Fragment>
      <AppLayout
        activeTab={activeTab}
        setActiveTab={setActiveTab}
        currentUser={currentUser}
        systemCurrency={systemCurrency}
        setSystemCurrency={setSystemCurrency}
        isSidebarCollapsed={isSidebarCollapsed}
        setIsSidebarCollapsed={setIsSidebarCollapsed}
        onOpenLogin={() => setLoginModalOpen(true)}
        onOpenUsersModal={() => setUsersModalOpen(true)}
        onOpenQuickAddCustomer={handleOpenQuickAddCustomer}
        onLogout={handleLogout}
        footer={activeTab !== 'orders' && activeTab !== 'hr' && activeTab !== 'measurement' && (
          <footer className="mt-auto h-7 min-h-[28px] px-4 text-[10.5px] bg-white dark:bg-[#0B132B] text-[#475569] dark:text-slate-400 border-t border-[#E2E8F0] dark:border-[#263248] flex items-center justify-between shrink-0 select-none z-20">
            <div className="flex items-center gap-1.5 truncate">
              <span className="font-bold text-[#E11D48]">{brandProfile.name || 'نظام الإدارة المتكامل'}</span>
              <span>•</span>
              <span className="truncate">{brandProfile.tagline || 'نظام تخطيط وإدارة موارد المؤسسات الموحد'}</span>
            </div>
            <span className="text-[9.5px] font-mono font-semibold text-[#475569] dark:text-slate-400 shrink-0">Enterprise SaaS Edition</span>
          </footer>
        )}
      >
        <AppRouter activeTab={activeTab} setActiveTab={setActiveTab} currentUser={currentUser} systemCurrency={systemCurrency} showToast={showToast} {...appData} />
      </AppLayout>
      <AppModals
        toast={toast} setToast={setToast} loginModalOpen={loginModalOpen} setLoginModalOpen={setLoginModalOpen}
        usersModalOpen={usersModalOpen} setUsersModalOpen={setUsersModalOpen} currentUser={currentUser}
        setCurrentUser={setCurrentUser} showToast={showToast}
      />
    </React.Fragment>
  );
}

export default App;
