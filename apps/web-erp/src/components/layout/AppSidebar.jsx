// AppSidebar.jsx — Compact Enterprise Navigation Sidebar (ES Module)

import React, { useState, useEffect, useMemo } from 'react';
import { BrandService } from '../../services/brandService.js';
import { filterNavSectionsForUser } from '../../config/navSections.js';

export function AppSidebar({
  activeTab, setActiveTab, currentUser, onOpenUsersModal, onLogout,
  isSidebarCollapsed: propCollapsed, setIsSidebarCollapsed: propSetCollapsed,
}) {
  const role = currentUser?.role || 'admin';
  const [internalCollapsed, setInternalCollapsed] = useState(() => {
    try { return localStorage.getItem('erp_sidebar_collapsed') === 'true'; } catch (e) { return false; }
  });
  const isCollapsed = propCollapsed !== undefined ? propCollapsed : internalCollapsed;
  const setIsCollapsed = (val) => {
    const next = typeof val === 'function' ? val(isCollapsed) : val;
    if (propSetCollapsed) propSetCollapsed(next);
    setInternalCollapsed(next);
    try { localStorage.setItem('erp_sidebar_collapsed', String(next)); } catch (e) {}
    window.dispatchEvent(new CustomEvent('erp:sidebarToggle', { detail: { isCollapsed: next } }));
  };
  const toggleSidebar = () => setIsCollapsed(!isCollapsed);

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

  const [brandProfile, setBrandProfile] = useState(() => BrandService.getProfile());
  useEffect(() => {
    const hb = (e) => { if (e.detail) setBrandProfile(e.detail); };
    window.addEventListener('erp:brandProfileChanged', hb);
    return () => window.removeEventListener('erp:brandProfileChanged', hb);
  }, []);

  const navSections = useMemo(() => filterNavSectionsForUser(currentUser), [currentUser]);
  const SW = isCollapsed ? 64 : 256;

  return (
    <aside style={{ width: SW }} className={`${isCollapsed ? 'w-16 min-w-[64px]' : 'w-64 min-w-[256px]'} h-screen fixed right-0 top-0 bottom-0 flex flex-col bg-white dark:bg-[#0F172A] border-l border-slate-200 dark:border-slate-800/80 z-40 select-none transition-[width] duration-200 ease-in-out`}>
      <div className={`h-11 py-1 flex items-center border-b border-slate-200 dark:border-slate-800 flex-shrink-0 ${isCollapsed ? 'justify-center px-1.5' : 'justify-between px-3 gap-2'}`}>
        <div className="flex items-center gap-2 min-w-0">
          <button type="button" onClick={toggleSidebar} className="w-7 h-7 rounded-lg bg-gradient-to-tr from-[#B0005A] via-[#8F2A87] to-[#F28A00] flex items-center justify-center text-white text-xs shadow-xs shrink-0 cursor-pointer hover:scale-105 transition-transform" title={isCollapsed ? 'توسيع القائمة' : 'طي القائمة'}><svg viewBox="0 0 100 100" fill="none" xmlns="http://www.w3.org/2000/svg" className="w-5 h-5 text-white"><path d="M10 56 C18 32 42 28 54 46 C64 62 52 78 39 71 C28 64 34 38 56 28 C74 20 94 34 87 60" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round" /><path fillRule="evenodd" clipRule="evenodd" d="M32 84 L61.6 32.4 L70.5 17.9 C71.8 15.8 75.8 18.4 74.5 20.5 L65.4 34.8 Z M71.5 20.8 Q66.8 24.5 65.5 30.4 Q70.2 26.7 71.5 20.8 Z" fill="currentColor" /></svg></button>
          {!isCollapsed && (<div className="flex flex-col min-w-0 flex-1"><span className="text-xs font-bold text-slate-900 dark:text-white leading-tight">{brandProfile.shortName || 'ERP Master'}</span><span className="text-[11px] font-semibold text-[#E11D48] dark:text-pink-400 whitespace-normal leading-tight">{brandProfile.name || 'نظام الإدارة المتكامل'}</span></div>)}
        </div>
        {!isCollapsed && (<button type="button" onClick={toggleSidebar} className="p-1 rounded-md text-slate-400 hover:text-slate-700 dark:text-white dark:hover:text-white hover:bg-slate-100 dark:hover:bg-slate-800 transition cursor-pointer shrink-0" title="طي القائمة الجانبية"><span className="text-xs font-bold">⇤</span></button>)}
      </div>
      <nav className={`flex-1 min-h-0 overflow-y-auto overflow-x-hidden custom-scrollbar ${isCollapsed ? 'px-1' : 'px-2'} pt-1 pb-2 space-y-0.5`}>
        {navSections.map((section, sIdx) => (
          <React.Fragment key={section.group || section.title || sIdx}>
            {sIdx > 0 && <div className="my-1 border-t border-slate-200 dark:border-slate-800/80 mx-2" />}
            {!isCollapsed && (section.group || section.title) && (
              <div className="px-2.5 pt-0.5 pb-0.5 text-[9.5px] font-bold tracking-wide text-slate-400 dark:text-slate-500 select-none">
                {section.group || section.title}
              </div>
            )}
            {section.items.map((item) => {
              const isActive = activeTab === item.id;
              const IconComp = item.icon || (() => null);
              const activeCls = 'bg-pink-50 text-pink-700 border-pink-500 dark:text-white dark:font-bold dark:bg-purple-600/25 dark:border-r-2 dark:border-purple-400';
              const inactiveCls = 'text-slate-700 hover:bg-slate-100 dark:text-white dark:hover:bg-slate-800/80 transition-colors';
              const aCls = isActive ? activeCls : 'text-slate-500 hover:bg-slate-100 dark:text-white dark:hover:bg-slate-800/80 transition-colors';
              return (
                <button key={item.id} type="button" title={isCollapsed ? item.label : undefined} onClick={() => setActiveTab(item.id)}
                  className={`nav-item group relative transition-colors cursor-pointer flex ${isCollapsed ? `h-6.5 w-6.5 mx-auto rounded-lg items-center justify-center ${aCls}` : `w-full h-[26px] px-2 rounded-lg items-center gap-2 ${isActive ? activeCls : inactiveCls}`}`}>
                  <div className={`shrink-0 flex items-center justify-center ${isActive ? 'text-pink-600 dark:text-white' : 'text-slate-500 dark:text-slate-200 group-hover:text-slate-700 dark:group-hover:text-white'}`}>
                    <IconComp className="w-3.5 h-3.5 flex-shrink-0" />
                  </div>
                  {!isCollapsed && (<span className="text-[11.5px] font-medium leading-none flex-1 text-right whitespace-nowrap truncate select-none text-slate-800 dark:text-white">{item.label}</span>)}
                  {!isCollapsed && isActive && <span className="w-1.5 h-1.5 rounded-full bg-pink-500 dark:bg-white shrink-0" />}
                  {isCollapsed && (<div className="hidden group-hover:flex absolute top-1/2 -translate-y-1/2 z-[9999] px-2.5 py-1.5 bg-slate-900 dark:bg-slate-800 text-white text-xs font-medium rounded-md shadow-xl whitespace-nowrap pointer-events-none items-center border border-slate-700" style={{ right: 'calc(100% + 8px)', direction: 'rtl' }}>{item.label}</div>)}
                </button>
              );
            })}
          </React.Fragment>
        ))}
      </nav>
      <div className={`h-10 px-3 flex items-center ${isCollapsed ? 'justify-center' : 'justify-between'} border-t border-slate-200 dark:border-slate-800 bg-slate-50/60 dark:bg-[#0B132B]/50 flex-shrink-0`}>
        <div className="flex items-center gap-2 min-w-0">
          <div className="w-6 h-6 rounded-md bg-[#B0005A]/20 text-pink-600 dark:text-pink-300 font-bold flex items-center justify-center text-[10px] border border-pink-500/30 shrink-0">{currentUser?.full_name ? currentUser.full_name[0] : '👤'}</div>
          {!isCollapsed && (<div className="flex flex-col min-w-0 overflow-hidden"><span className="text-[11px] font-bold text-slate-900 dark:text-white truncate leading-tight">{currentUser?.full_name || 'المدير التنفيذي'}</span><span className="text-[9.5px] text-slate-500 dark:text-slate-200 truncate leading-tight">{role === 'admin' ? 'الإدارة العامة' : (currentUser?.role_label || 'مستخدم النظام')}</span></div>)}
        </div>
        {!isCollapsed && (<div className="flex items-center gap-1 shrink-0">{role === 'admin' && onOpenUsersModal && (<button type="button" onClick={onOpenUsersModal} className="p-1 rounded-md text-slate-500 dark:text-slate-200 hover:text-slate-900 dark:hover:text-white hover:bg-slate-100 dark:hover:bg-slate-800 transition cursor-pointer text-xs" title="المستخدمين">👥</button>)}{onLogout && (<button type="button" onClick={onLogout} className="p-1 rounded-md text-slate-500 dark:text-slate-200 hover:text-rose-600 dark:hover:text-rose-400 hover:bg-slate-100 dark:hover:bg-slate-800 transition cursor-pointer text-xs" title="تسجيل الخروج">↩️</button>)}</div>)}
      </div>
    </aside>
  );
}

export default AppSidebar;
