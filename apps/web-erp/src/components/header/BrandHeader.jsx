import React from 'react';
import { Icons } from '../Icons.jsx';
import { TenantSwitcherBadge } from './TenantSwitcherBadge.jsx';

export function BrandHeader({
  onToggleSidebar,
  tabMetadata,
  userRole,
  activeTenant,
  tenants,
}) {
  return (
    <div className="flex items-center gap-3">
      <button
        onClick={onToggleSidebar}
        className="p-2 rounded-xl border border-[#E8E5EA] dark:border-slate-700 text-[#6F6B75] dark:text-slate-400 hover:text-[#B0005A] dark:hover:text-purple-400 hover:bg-[#FCE8F2] dark:hover:bg-slate-800 md:hidden transition cursor-pointer"
        aria-label="Toggle Menu"
      >
        <Icons.Menu className="w-5 h-5" />
      </button>

      <div className="flex flex-col justify-center">
        <div className="flex items-center gap-1.5 text-xs text-[#6F6B75] dark:text-slate-400">
          <span className="font-semibold">{tabMetadata.category}</span>
          <Icons.ChevronLeft className="w-3.5 h-3.5 text-[#D1CDD4] dark:text-slate-600" />
          <span className="font-bold text-[#25232A] dark:text-white">{tabMetadata.title}</span>
        </div>
      </div>

      <TenantSwitcherBadge
        userRole={userRole}
        activeTenant={activeTenant}
        tenants={tenants}
        variant="sidebar"
        dropdownAlign="right"
      />
    </div>
  );
}

export default BrandHeader;
