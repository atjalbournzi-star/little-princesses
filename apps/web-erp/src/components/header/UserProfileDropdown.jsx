import React, { useState, useEffect, useRef } from 'react';
import { Icons } from '../Icons.jsx';

/**
 * ============================================================================
 * UserProfileDropdown.jsx — User Profile Card & Role Switcher Menu
 * Architecture: Modular Header Component | Little Princesses ERP
 * ============================================================================
 */

export function UserProfileDropdown({
  user,
  userRole,
  compact = false,
  navMode = 'radial',
  onToggleNavMode,
  getRoleBadgeColor,
  sanitizeDisplayName,
  onOpenLogin,
  onOpenUsersModal,
  onLogout,
}) {
  const [userDropdown, setUserDropdown] = useState(false);
  const containerRef = useRef(null);

  useEffect(() => {
    const onOutside = (e) => {
      if (containerRef.current && !containerRef.current.contains(e.target)) {
        setUserDropdown(false);
      }
    };
    document.addEventListener('mousedown', onOutside);
    return () => document.removeEventListener('mousedown', onOutside);
  }, []);

  const displayName = sanitizeDisplayName(user.full_name || user.username);
  const initials = user.username ? user.username.slice(0, 2).toUpperCase() : 'ERP';
  const isSidebarMode = navMode === 'sidebar';

  return (
    <div className="relative shrink-0" ref={containerRef}>
      {compact ? (
        <button
          type="button"
          onClick={() => setUserDropdown((prev) => !prev)}
          data-testid="suite-user-menu-btn"
          className="lp-radial-pill-btn lp-suite-pill no-lift h-[30px] px-2 rounded-lg flex items-center gap-1.5 cursor-pointer"
          title={displayName}
        >
          <span className="w-5 h-5 rounded-md bg-white/20 text-white flex items-center justify-center text-[10px] font-bold shrink-0">
            {initials}
          </span>
          <span className="hidden sm:inline text-xs font-bold whitespace-nowrap max-w-[120px] truncate">
            {displayName}
          </span>
          <Icons.ChevronDown className="w-3.5 h-3.5 opacity-85 shrink-0" />
        </button>
      ) : (
        <button
          type="button"
          onClick={() => setUserDropdown((prev) => !prev)}
          className="flex items-center gap-2 py-1 px-2 rounded-xl bg-[#FAFAFB] dark:bg-slate-900 hover:bg-white dark:hover:bg-slate-800 border border-[#E8E5EA] dark:border-slate-800 transition cursor-pointer"
        >
          <div className="w-8 h-8 rounded-lg bg-gradient-to-tr from-[#B0005A] via-[#8F2A87] to-[#009FAE] text-white flex items-center justify-center text-xs font-bold shadow-xs">
            {initials}
          </div>
          <div className="flex flex-col text-right hidden sm:flex">
            <span className="text-xs font-bold text-[#25232A] dark:text-slate-100 leading-tight">
              {displayName}
            </span>
            <span className="text-[10.5px] text-[#6F6B75] dark:text-slate-400">
              {userRole === 'admin' ? 'المدير التنفيذي' : (user.role_label || user.role)}
            </span>
          </div>
          <span className={`text-[10.5px] font-bold px-1.5 py-0.5 rounded-md border ${getRoleBadgeColor(userRole)}`}>
            {userRole === 'admin' ? '🛡️ تنفيذي' : userRole === 'accountant' ? '💼 محاسب' : userRole === 'workshop_manager' ? '⚙️ تشغيل' : 'مدخل'}
          </span>
          <Icons.ChevronDown className="w-3.5 h-3.5 text-[#6F6B75] dark:text-slate-400" />
        </button>
      )}

      {userDropdown && (
        <div className="absolute left-0 mt-2 w-64 bg-white dark:bg-slate-900 border border-[#E8E5EA] dark:border-slate-800 rounded-2xl shadow-xl p-2 z-50 animate-fadeIn space-y-1.5">
          <div className="p-3 bg-[#FAFAFB] dark:bg-slate-800/60 rounded-xl border border-[#E8E5EA] dark:border-slate-700/60 text-right">
            <div className="font-bold text-sm text-[#25232A] dark:text-slate-100">{displayName}</div>
            <div className="text-xs text-[#6F6B75] dark:text-slate-400 font-mono">@{user.username}</div>
            <div className={`mt-2 inline-block text-[11px] font-bold px-2 py-0.5 rounded-md border ${getRoleBadgeColor(userRole)}`}>
              {userRole === 'admin' ? '🛡️ المدير التنفيذي (Executive Admin)' : (user.role_label || userRole)}
            </div>
          </div>

          {typeof onToggleNavMode === 'function' && (
            <button
              type="button"
              data-testid="suite-nav-mode-toggle"
              onClick={() => { setUserDropdown(false); onToggleNavMode(); }}
              className="w-full text-right px-3 py-2 rounded-xl text-xs font-bold text-[#25232A] dark:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800 flex items-center gap-2 transition cursor-pointer"
            >
              <svg viewBox="0 0 16 16" fill="none" className="w-4 h-4 text-[#8F2A87] dark:text-purple-400 shrink-0" aria-hidden="true">
                <rect x="2" y="2.5" width="4" height="11" rx="1" stroke="currentColor" strokeWidth="1.4" />
                <path d="M8.5 4.5h5.5M8.5 8h5.5M8.5 11.5h5.5" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" />
              </svg>
              <span>{isSidebarMode ? 'التبديل إلى البوابة الدائرية' : 'القائمة الجانبية الكلاسيكية'}</span>
            </button>
          )}

          {userRole === 'admin' && (
            <button
              type="button"
              onClick={() => { setUserDropdown(false); if (onOpenUsersModal) onOpenUsersModal(); }}
              className="w-full text-right px-3 py-2 rounded-xl text-xs font-bold text-[#25232A] dark:text-slate-200 hover:bg-[#FCE8F2] dark:hover:bg-purple-950/40 hover:text-[#B0005A] dark:hover:text-purple-300 flex items-center gap-2 transition cursor-pointer"
            >
              <Icons.Users className="w-4 h-4 text-[#B0005A] dark:text-purple-400" />
              <span>إدارة المستخدمين والصلاحيات (RBAC)</span>
            </button>
          )}

          <button
            type="button"
            onClick={() => { setUserDropdown(false); if (onOpenLogin) onOpenLogin(); }}
            className="w-full text-right px-3 py-2 rounded-xl text-xs font-bold text-[#25232A] dark:text-slate-200 hover:bg-[#E2F5F7] dark:hover:bg-cyan-950/40 hover:text-[#007F8C] dark:hover:text-cyan-300 flex items-center gap-2 transition cursor-pointer"
          >
            <svg className="w-4 h-4 text-[#007F8C] dark:text-cyan-400 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M16 3l4 4-4 4"/><path d="M20 7H8a4 4 0 0 0-4 4v1"/><path d="M8 21l-4-4 4-4"/><path d="M4 17h12a4 4 0 0 0 4-4v-1"/></svg>
            <span>تبديل المستخدم (Switch Role)</span>
          </button>

          <div className="border-t border-[#E8E5EA] dark:border-slate-800 pt-1">
            <button
              type="button"
              onClick={() => { setUserDropdown(false); if (onLogout) onLogout(); }}
              className="w-full text-right px-3 py-2 rounded-xl text-xs font-bold text-[#D64545] hover:bg-rose-50 dark:hover:bg-rose-950/40 flex items-center gap-2 transition cursor-pointer"
            >
              <svg className="w-4 h-4 text-[#D64545] shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><polyline points="16 17 21 12 16 7"/><line x1="21" y1="12" x2="9" y2="12"/></svg>
              <span>تسجيل الخروج</span>
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

export default UserProfileDropdown;
