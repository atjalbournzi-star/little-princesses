// MobileNav.jsx — Mobile Bottom Navigation Bar (ES Module)

import React from 'react';
import { Icons } from './Icons.jsx';
import { ROLES } from '../config/rbac.js';

export function MobileNav({ activeTab, setActiveTab, currentUser }) {
  const userRole = currentUser?.role || ROLES.ADMIN;
  const allNavItems = [
    { id: 'dashboard', label: 'الرئيسية', icon: Icons.Dashboard, roles: [ROLES.ADMIN] },
    { id: 'customers', label: 'العملاء', icon: Icons.Users, roles: [ROLES.ADMIN, ROLES.WORKSHOP_MANAGER, ROLES.DATA_ENTRY] },
    { id: 'orders', label: 'الطلبات', icon: Icons.ShoppingBag, roles: [ROLES.ADMIN, ROLES.ACCOUNTANT] },
    { id: 'purchases', label: 'المشتريات', icon: Icons.Purchases, roles: [ROLES.ADMIN, ROLES.ACCOUNTANT] },
    { id: 'factory', label: 'الورشة', icon: Icons.Factory, roles: [ROLES.ADMIN, ROLES.WORKSHOP_MANAGER] },
    { id: 'accounts', label: 'الحسابات', icon: Icons.Accounts, roles: [ROLES.ADMIN, ROLES.ACCOUNTANT] },
  ];
  const visibleItems = allNavItems.filter((item) => item.roles.includes(userRole));

  return (
    <nav className="md:hidden fixed bottom-0 w-full z-40 bg-slate-950/95 backdrop-blur-lg border-t-2 border-[#D81B60] pb-safe shadow-2xl">
      <div className="flex items-center justify-around p-2">
        {visibleItems.map((item) => {
          const isActive = activeTab === item.id;
          const IconComp = item.icon;
          return (
            <button
              key={item.id}
              onClick={() => setActiveTab(item.id)}
              className={`flex flex-col items-center justify-center min-w-[54px] h-14 px-2 rounded-2xl transition-all duration-300 cursor-pointer ${
                isActive ? 'bg-gradient-to-tr from-pink-600/25 to-cyan-600/25 text-pink-400 scale-105 shadow-xs' : 'text-slate-400 hover:text-white'
              }`}
            >
              <div className={isActive ? 'animate-bounce-slight' : ''}><IconComp /></div>
              <span className={`text-[10px] font-bold mt-1 truncate ${isActive ? 'text-pink-300 font-bold' : 'text-slate-400'}`}>{item.label}</span>
            </button>
          );
        })}
      </div>
    </nav>
  );
}

export default MobileNav;
