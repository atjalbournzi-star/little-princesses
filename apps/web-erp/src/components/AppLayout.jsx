// AppLayout.jsx — Main Application Shell & Master Layout Coordinator (ES Module)

import React, { useState, useEffect, useMemo } from 'react';
import { BrandService } from '../services/brandService.js';
import { CurrencyService } from '../services/currencyService.js';
import { filterNavSectionsForUser } from '../config/navSections.js';
import { TopbarQuickActions } from './layout/TopbarQuickActions.jsx';
import { UiIcons } from './icons/UiIcons.jsx';

const CURRENCY_OPTS = CurrencyService.getSupportedCurrencies().map((c) => ({
  code: c.code,
  label: c.name,
  symbol: c.symbol,
  display: c.code,
}));

export function AppLayout({
  activeTab = 'dashboard', setActiveTab = () => {}, currentUser, systemCurrency,
  setSystemCurrency, onToggleNavMode, onOpenUsersModal, onOpenQuickAddCustomer, onLogout, children, modals, footer,
  isSidebarCollapsed: propCollapsed, setIsSidebarCollapsed: propSetCollapsed,
}) {
  const role = currentUser?.role || 'admin';
  const [currencyDropdown, setCurrencyDropdown] = useState(false);
  const [isMobile, setIsMobile] = useState(() => (typeof window !== 'undefined' ? window.innerWidth < 768 : false));
  const [mobileOpen, setMobileOpen] = useState(false);
  const [brand, setBrand] = useState(() => BrandService.getProfile());

  useEffect(() => {
    const hb = (e) => { if (e.detail) setBrand(e.detail); };
    window.addEventListener('erp:brandProfileChanged', hb);
    return () => window.removeEventListener('erp:brandProfileChanged', hb);
  }, []);

  const [internalCollapsed, setInternalCollapsed] = useState(() => {
    try {
      const saved = localStorage.getItem('erp_sidebar_collapsed');
      if (saved !== null) return saved === 'true';
      return typeof window !== 'undefined' && window.innerWidth < 1024;
    } catch (e) { return false; }
  });

  useEffect(() => {
    const onResize = () => {
      const mob = window.innerWidth < 768;
      setIsMobile(mob);
      if (!mob) {
        setMobileOpen(false);
        if (window.innerWidth < 1024) setInternalCollapsed(true);
      }
    };
    window.addEventListener('resize', onResize);
    return () => window.removeEventListener('resize', onResize);
  }, []);

  const isCollapsed = isMobile ? false : (propCollapsed !== undefined ? propCollapsed : internalCollapsed);
  const setIsCollapsed = (val) => {
    if (isMobile) { setMobileOpen((prev) => !prev); return; }
    const next = typeof val === 'function' ? val(isCollapsed) : val;
    if (propSetCollapsed) propSetCollapsed(next);
    setInternalCollapsed(next);
    try { localStorage.setItem('erp_sidebar_collapsed', String(next)); } catch (e) {}
    window.dispatchEvent(new CustomEvent('erp:sidebarToggle', { detail: { isCollapsed: next } }));
  };
  const toggleSidebar = () => (isMobile ? setMobileOpen((prev) => !prev) : setIsCollapsed(!isCollapsed));

  useEffect(() => {
    const h = (e) => {
      if (e.detail && typeof e.detail.isCollapsed === 'boolean') {
        if (propSetCollapsed) propSetCollapsed(e.detail.isCollapsed);
        setInternalCollapsed(e.detail.isCollapsed);
      }
    };
    window.addEventListener('erp:sidebarToggle', h);
    return () => window.removeEventListener('erp:sidebarToggle', h);
  }, [propSetCollapsed]);

  const toggleTheme = () => {
    const next = document.documentElement.classList.contains('dark') ? 'light' : 'dark';
    try {
      localStorage.setItem('lp_theme', next);
      document.documentElement.classList.toggle('dark', next === 'dark');
      if (document.body) document.body.classList.toggle('dark', next === 'dark');
      window.dispatchEvent(new CustomEvent('lp:themeChanged', { detail: { theme: next } }));
    } catch (e) {}
  };

  const currentCurr = systemCurrency || CURRENCY_OPTS[0];
  const handleSelectCurrency = (c) => {
    if (setSystemCurrency) setSystemCurrency(c);
    try {
      localStorage.setItem('erp_system_currency', c.code);
      window.dispatchEvent(new CustomEvent('erp:currencyChanged', { detail: c }));
    } catch (e) {}
    setCurrencyDropdown(false);
  };

  const navSections = useMemo(() => filterNavSectionsForUser(currentUser), [currentUser]);
  const SW = isMobile ? 0 : (isCollapsed ? 64 : 256);
  const asideWidth = isMobile ? 256 : SW;

  return (
    <div className="lp-workspace-shell flex min-h-screen h-screen w-screen overflow-hidden bg-[var(--lp-workspace-bg)] text-[var(--lp-ws-text)] font-sans" dir="rtl">
      {isMobile && mobileOpen && <div className="fixed inset-0 bg-black/55 backdrop-blur-[2px]" style={{ zIndex: 35 }} onClick={() => setMobileOpen(false)} />}
      <aside style={{ width: asideWidth, zIndex: isMobile ? 45 : 40 }} className={`${isMobile ? (mobileOpen ? 'translate-x-0' : 'translate-x-full') : 'translate-x-0'} ${isCollapsed ? 'w-16 min-w-[64px]' : 'w-64 min-w-[256px]'} h-screen fixed right-0 top-0 bottom-0 flex flex-col bg-white dark:bg-[#0F172A] dark:border-l dark:border-[#263248] select-none transition-all duration-200 ease-in-out`}>
        <div className={`lp-sidebar-header h-10 min-h-[40px] py-1 flex items-center bg-gradient-to-r from-pink-600 to-fuchsia-700 border-b border-white/15 flex-shrink-0 ${isCollapsed ? 'justify-center px-1.5' : 'px-3 gap-2'}`}>
          <div className="flex items-center gap-2 min-w-0">
            <div className="w-7 h-7 rounded-xl bg-white/15 border border-white/25 dark:bg-[#E11D48] dark:border-transparent flex items-center justify-center text-white text-xs shadow-xs shrink-0 overflow-hidden">
              {brand.logoUrl ? <img src={brand.logoUrl} alt="Logo" className="w-full h-full object-cover p-0.5" /> : (!brand.systemIcon || brand.systemIcon === '🏢' || brand.systemIcon === '🪡') ? (
                <svg viewBox="0 0 100 100" fill="none" xmlns="http://www.w3.org/2000/svg" className="w-5 h-5 text-white"><path d="M10 56 C18 32 42 28 54 46 C64 62 52 78 39 71 C28 64 34 38 56 28 C74 20 94 34 87 60" stroke="#FFFFFF" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round" /><path fillRule="evenodd" clipRule="evenodd" d="M32 84 L61.6 32.4 L70.5 17.9 C71.8 15.8 75.8 18.4 74.5 20.5 L65.4 34.8 Z M71.5 20.8 Q66.8 24.5 65.5 30.4 Q70.2 26.7 71.5 20.8 Z" fill="#FFFFFF" /></svg>
              ) : brand.systemIcon}
            </div>
            {!isCollapsed && (<div className="flex flex-col min-w-0 overflow-hidden"><span className="lp-brand-title text-xs font-bold text-[#FFFFFF] dark:text-white truncate leading-tight">{brand.shortName || 'ERP Master'}</span><span className="text-[10px] font-semibold text-white/85 dark:text-pink-400 truncate leading-tight">{brand.name || 'نظام الإدارة المتكامل'}</span></div>)}
          </div>
        </div>
        <nav className={`flex-1 min-h-0 overflow-y-auto overflow-x-hidden custom-scrollbar border-l border-[#E2E8F0] dark:border-l-0 ${isCollapsed ? 'px-1' : 'px-2'} pt-1 pb-2 space-y-0.5`}>
          {navSections.map((section, sIdx) => (
            <React.Fragment key={section.group || section.title || sIdx}>
              {sIdx > 0 && <div className="my-1 border-t border-[#E2E8F0] dark:border-[#263248] mx-2" />}
              {!isCollapsed && (section.group || section.title) && (
                <div className="px-2.5 pt-0.5 pb-0.5 text-[9.5px] font-bold tracking-wide text-slate-400 dark:text-slate-500 select-none">
                  {section.group || section.title}
                </div>
              )}
              {section.items.map((item) => {
                const isActive = activeTab === item.id;
                const IconComp = item.icon || (() => null);
                const activeCls = 'bg-rose-50 text-[#E11D48] font-bold border-r-2 border-[#E11D48] dark:text-white dark:bg-purple-600/25 dark:border-purple-400';
                const inactiveCls = 'text-[#475569] hover:bg-slate-100 hover:text-[#0F172A] dark:text-white dark:hover:bg-slate-800/80 transition-colors';
                const aCls = isActive ? 'bg-rose-50 text-[#E11D48] dark:text-white dark:font-bold dark:bg-purple-600/25 dark:border-r-2 dark:border-purple-400' : 'text-[#475569] hover:bg-slate-100 dark:text-white dark:hover:bg-slate-800/80 transition-colors';
                return (
                  <button key={item.id} type="button" title={isCollapsed ? item.label : undefined} onClick={() => { setActiveTab(item.id); if (isMobile) setMobileOpen(false); }}
                    className={`nav-item group relative transition-colors cursor-pointer flex ${isCollapsed ? `h-6.5 w-6.5 mx-auto rounded-lg items-center justify-center ${aCls}` : `w-full h-[26px] px-2 rounded-lg items-center gap-2 ${isActive ? activeCls : inactiveCls}`}`}>
                    <div className={`shrink-0 flex items-center justify-center ${isActive ? 'text-[#E11D48] dark:text-white' : 'text-[#475569] dark:text-slate-200 group-hover:text-[#0F172A] dark:group-hover:text-white'}`}>
                      <IconComp className="w-3.5 h-3.5 flex-shrink-0" />
                    </div>
                    {!isCollapsed && (<span className={`text-[11.5px] leading-none flex-1 text-right whitespace-nowrap truncate select-none ${isActive ? 'font-bold text-[#E11D48] dark:text-white' : 'font-medium text-[#0F172A] dark:text-white'}`}>{item.label}</span>)}
                    {!isCollapsed && isActive && <span className="w-1.5 h-1.5 rounded-full bg-[#E11D48] dark:bg-white shrink-0" />}
                    {isCollapsed && (<div className="hidden group-hover:flex absolute top-1/2 -translate-y-1/2 z-[9999] px-2.5 py-1.5 bg-[#0F172A] dark:bg-slate-800 text-white text-xs font-medium rounded-md shadow-xl whitespace-nowrap pointer-events-none items-center border border-slate-700" style={{ right: 'calc(100% + 8px)', direction: 'rtl' }}>{item.label}</div>)}
                  </button>
                );
              })}
            </React.Fragment>
          ))}
        </nav>
        <div className={`h-10 px-3 flex items-center ${isCollapsed ? 'justify-center' : 'justify-between'} border-t border-l border-slate-200 dark:border-slate-800 dark:border-l-0 bg-slate-50/60 dark:bg-[#0B132B]/50 flex-shrink-0`}>
          <div className="flex items-center gap-2 min-w-0">
            <div className="w-6 h-6 rounded-md bg-[#B0005A]/20 text-pink-600 dark:text-pink-300 font-bold flex items-center justify-center text-[10px] border border-pink-500/30 shrink-0">{currentUser?.full_name ? currentUser.full_name[0] : '👤'}</div>
            {!isCollapsed && (<div className="flex flex-col min-w-0 overflow-hidden"><span className="text-[11px] font-bold text-slate-900 dark:text-white truncate leading-tight">{currentUser?.full_name || 'المدير التنفيذي'}</span><span className="text-[9.5px] text-slate-500 dark:text-slate-200 truncate leading-tight">{role === 'admin' ? 'الإدارة العامة' : (currentUser?.role_label || 'مستخدم')}</span></div>)}
          </div>
          {!isCollapsed && (<div className="flex items-center gap-1 shrink-0">{role === 'admin' && onOpenUsersModal && (<button type="button" onClick={onOpenUsersModal} className="p-1 rounded-md text-slate-500 dark:text-slate-200 hover:text-slate-900 dark:hover:text-white hover:bg-slate-100 dark:hover:bg-slate-800 transition cursor-pointer text-xs" title="إدارة المستخدمين">👥</button>)}{onLogout && (<button type="button" onClick={onLogout} className="p-1 rounded-md text-slate-500 dark:text-slate-200 hover:text-rose-600 dark:hover:text-rose-400 hover:bg-slate-100 dark:hover:bg-slate-800 transition cursor-pointer text-xs" title="تسجيل الخروج">↩️</button>)}</div>)}
        </div>
      </aside>
      <div style={{ marginRight: SW }} className="flex-1 min-w-0 flex flex-col min-h-screen h-screen overflow-hidden transition-[margin-right] duration-200 ease-in-out">
        <header className="lp-top-header h-10 min-h-[40px] px-2 sm:px-2.5 bg-gradient-to-r from-pink-600 to-fuchsia-700 border-b border-white/15 flex items-center justify-between gap-2 shrink-0 z-30 select-none">
          <div className="flex items-center gap-1.5 min-w-0 shrink-0">
            <button type="button" onClick={toggleSidebar} className="lp-topbar-btn w-[26px] h-[26px] flex items-center justify-center rounded-md bg-white/15 hover:bg-white/25 dark:bg-slate-900 dark:hover:bg-slate-800 border border-white/25 dark:border-[#263248] text-white dark:text-slate-300 dark:hover:text-white transition cursor-pointer text-xs font-bold shrink-0" title={isMobile ? (mobileOpen ? 'إغلاق القائمة' : 'فتح القائمة') : (isCollapsed ? 'توسيع القائمة' : 'طي القائمة')}>
              <span>{isMobile && mobileOpen ? '✕' : (<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" className="w-3.5 h-3.5"><line x1="4" y1="6" x2="20" y2="6" /><line x1="8" y1="12" x2="20" y2="12" /><line x1="4" y1="18" x2="20" y2="18" /></svg>)}</span>
            </button>
            {onToggleNavMode && (
              <button type="button" onClick={onToggleNavMode} data-testid="sidebar-to-radial-btn" className="lp-topbar-btn h-[26px] px-2 rounded-md bg-white/15 hover:bg-white/25 dark:bg-slate-900 dark:hover:bg-slate-800 border border-white/25 dark:border-[#263248] text-white dark:text-slate-300 dark:hover:text-white transition cursor-pointer text-[10.5px] font-bold flex items-center gap-1 shrink-0" title="التبديل إلى وضع البوابة الدائرية">
                <span>⊞</span>
                <span className="hidden sm:inline">بوابة دائرية</span>
              </button>
            )}
          </div>
          <div className="flex items-center gap-1 sm:gap-1.5 shrink-0">
            <TopbarQuickActions currentUser={currentUser} setActiveTab={setActiveTab} onOpenQuickAddCustomer={onOpenQuickAddCustomer} />
            <button type="button" onClick={toggleTheme} className="lp-topbar-btn w-[26px] h-[26px] rounded-md bg-white/15 hover:bg-white/25 dark:bg-slate-900 dark:hover:bg-slate-800 border border-white/25 dark:border-[#263248] flex items-center justify-center text-white dark:text-slate-300 dark:hover:text-white transition cursor-pointer" title="تبديل المظهر" aria-label="تبديل المظهر">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className="w-3.5 h-3.5"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z" /></svg>
            </button>
            <div className="relative">
              <button type="button" onClick={() => setCurrencyDropdown(!currencyDropdown)} className="lp-topbar-btn lp-currency-btn h-[26px] px-2 text-[10.5px] font-mono font-bold text-white dark:text-slate-300 bg-white/15 hover:bg-white/25 dark:bg-slate-900 dark:hover:bg-slate-800 border border-white/25 dark:border-[#263248] rounded-md flex items-center gap-1 cursor-pointer transition"><span>{currentCurr.code || currentCurr.display}</span><span className="text-[8px] text-white dark:text-slate-400">▼</span></button>
              {currencyDropdown && (
                <div className="absolute left-0 mt-1 w-36 bg-white dark:bg-slate-900 border border-slate-200 dark:border-[#263248] rounded-xl shadow-xl p-1 z-50 text-xs space-y-1">
                  {CURRENCY_OPTS.map((c) => (<button key={c.code} type="button" onClick={() => handleSelectCurrency(c)} className={`w-full text-right px-2.5 py-1.5 rounded-lg cursor-pointer flex items-center justify-between ${currentCurr.code === c.code ? 'text-rose-600 dark:text-pink-400 font-bold bg-rose-50 dark:bg-slate-800' : 'text-slate-900 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800'}`}><span>{c.label}</span><span className="font-mono text-[10px] opacity-70">{c.code}</span></button>))}
                </div>
              )}
            </div>
            <button type="button" onClick={() => setActiveTab('factory')} className="lp-topbar-btn w-[26px] h-[26px] rounded-md bg-white/15 hover:bg-white/25 dark:bg-slate-900 dark:hover:bg-slate-800 border border-white/25 dark:border-[#263248] flex items-center justify-center text-white dark:text-slate-300 dark:hover:text-white transition cursor-pointer" title="التنبيهات" aria-label="التنبيهات">
              <UiIcons.Bell className="w-3.5 h-3.5" />
            </button>
          </div>
        </header>
        <main className={`flex-1 overflow-y-auto custom-scrollbar flex flex-col min-h-0 overflow-x-hidden ${activeTab === 'dashboard' ? 'px-2.5 pb-2 pt-0' : activeTab === 'orders' || activeTab === 'hr' ? 'p-0 overflow-hidden' : activeTab === 'products' || activeTab === 'measurement' ? 'p-2 overflow-hidden' : activeTab === 'customers' ? 'px-2.5 sm:px-4 py-1.5' : 'p-4 sm:p-6'}`}>
          <div className="flex-1 flex flex-col">{children}</div>
        </main>
        {footer}
      </div>
      {modals}
    </div>
  );
}

export const MainLayout = AppLayout;
export default AppLayout;
