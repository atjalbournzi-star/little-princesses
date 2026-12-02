import React from 'react';
import { UiIcons } from '../icons/UiIcons.jsx';

/**
 * AppTopbar.jsx — Compact Enterprise Top Navigation Header
 * Modular Layout Component | Little Princesses ERP
 */
export function AppTopbar({
  activeTab, setActiveTab, currentUser, systemCurrency, setSystemCurrency,
  onOpenLogin, onOpenUsersModal, onLogout,
  isSidebarCollapsed: propCollapsed, setIsSidebarCollapsed: propSetCollapsed
}) {
  const [searchQuery, setSearchQuery] = React.useState('');
  const [branchDropdown, setBranchDropdown] = React.useState(false);
  const [currencyDropdown, setCurrencyDropdown] = React.useState(false);

  const [internalCollapsed, setInternalCollapsed] = React.useState(() => {
    try { return localStorage.getItem('erp_sidebar_collapsed') === 'true'; } catch(e) { return false; }
  });
  const isCollapsed = propCollapsed !== undefined ? propCollapsed : internalCollapsed;

  const toggleSidebar = () => {
    const next = !isCollapsed;
    if (propSetCollapsed) propSetCollapsed(next);
    setInternalCollapsed(next);
    try { localStorage.setItem('erp_sidebar_collapsed', String(next)); } catch(e) {}
    window.dispatchEvent(new CustomEvent('erp:sidebarToggle', { detail: { isCollapsed: next } }));
  };

  React.useEffect(() => {
    const handler = (e) => {
      if (e.detail && typeof e.detail.isCollapsed === 'boolean') {
        if (propSetCollapsed) propSetCollapsed(e.detail.isCollapsed);
        setInternalCollapsed(e.detail.isCollapsed);
      }
    };
    window.addEventListener('erp:sidebarToggle', handler);
    return () => window.removeEventListener('erp:sidebarToggle', handler);
  }, [propSetCollapsed]);

  const toggleTheme = () => {
    const next = document.documentElement.classList.contains('dark') ? 'light' : 'dark';
    try {
      localStorage.setItem('lp_theme', next);
      document.documentElement.classList.toggle('dark', next === 'dark');
      if (document.body) document.body.classList.toggle('dark', next === 'dark');
      window.dispatchEvent(new CustomEvent('lp:themeChanged', { detail: { theme: next } }));
    } catch(e) {}
  };

  const currencyOpts = [{ code: 'YER', symbol: '﷼', label: 'ريال يمني', display: 'YER ﷼' }, { code: 'SAR', symbol: '﷼', label: 'ريال سعودي', display: 'SAR ﷼' }, { code: 'USD', symbol: '$', label: 'دولار أمريكي', display: 'USD $' }];
  const currentCurr = systemCurrency || currencyOpts[0];

  const handleSelectCurrency = (c) => {
    if (setSystemCurrency) setSystemCurrency(c);
    try {
      localStorage.setItem('erp_system_currency', c.code);
      window.dispatchEvent(new CustomEvent('erp:currencyChanged', { detail: c }));
    } catch(e) {}
    setCurrencyDropdown(false);
  };

  const tabTitles = {
    dashboard: 'لوحة التحكم والعمليات', customers: 'العملاء وإدارة العلاقات (CRM)', orders: 'أوامر المبيعات ونقاط البيع (POS)',
    products: 'المنتجات ومواصفات التشغيل', factory: 'خطوط التصنيع والتشغيل', inventory: 'المخزون وسلاسل الإمداد',
    purchases: 'المشتريات وإدارة الموردين', accounts: 'شجرة الحسابات والدليل المالي', vouchers: 'السندات والمعاملات المالية',
    expenses: 'المصروفات التشغيلية', reports: 'التقارير المالية والتشغيلية', marketing: 'التسويق ونمو الأعمال',
    hr: 'الموارد البشرية والرواتب', feedback: 'إدارة الجودة الشاملة (QA)', settings: 'إعدادات النظام والحوكمة'
  };

  const role = currentUser?.role || 'admin';
  const canCreateOrder = ['admin', 'data_entry', 'sales_rep', 'cashier'].includes(role);

  return (
    <header className="lp-top-header h-10 min-h-[40px] px-2.5 bg-gradient-to-r from-pink-600 to-fuchsia-700 border-b border-white/15 flex items-center justify-between shrink-0 z-30 select-none">
      <div className="flex items-center gap-1.5 shrink-0">
        <button
          type="button"
          onClick={toggleSidebar}
          className="lp-topbar-btn w-[26px] h-[26px] flex items-center justify-center rounded-md bg-white/15 hover:bg-white/25 dark:bg-slate-900 dark:hover:bg-slate-800 border border-white/25 dark:border-[#263248] text-white dark:text-slate-300 dark:hover:text-white transition cursor-pointer text-xs font-bold"
          title={isCollapsed ? "توسيع القائمة" : "طي القائمة"}
        >
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" className="w-3.5 h-3.5">
            <line x1="4" y1="6" x2="20" y2="6" />
            <line x1="8" y1="12" x2="20" y2="12" />
            <line x1="4" y1="18" x2="20" y2="18" />
          </svg>
        </button>
      </div>

      {/* Left / End: Actions, Theme, Currency, Bell */}
      <div className="flex items-center gap-1.5">
        {canCreateOrder && (
          <button
            type="button"
            onClick={() => setActiveTab && setActiveTab('orders')}
            className="lp-topbar-btn h-[26px] px-2 text-[10.5px] font-bold bg-white/20 hover:bg-white/30 text-white border border-white/35 dark:bg-[#E11D48] dark:hover:bg-[#BE123C] dark:text-white dark:border-transparent dark:font-semibold rounded-md flex items-center gap-1 transition-all cursor-pointer"
            title="إنشاء طلب مبيعات جديد"
          >
            <span>+</span>
            <span>طلب بيع</span>
          </button>
        )}

        <button type="button" onClick={toggleTheme} className="lp-topbar-btn w-[26px] h-[26px] rounded-md bg-white/15 hover:bg-white/25 dark:bg-slate-900 dark:hover:bg-slate-800 border border-white/25 dark:border-[#263248] flex items-center justify-center text-white dark:text-slate-300 dark:hover:text-white transition cursor-pointer" title="تبديل المظهر" aria-label="تبديل المظهر">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className="w-3.5 h-3.5"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z" /></svg>
        </button>

        <div className="relative">
          <button type="button" onClick={() => setCurrencyDropdown(!currencyDropdown)} className="lp-topbar-btn lp-currency-btn h-[26px] px-2 text-[10.5px] font-mono font-bold text-white dark:text-slate-300 bg-white/15 hover:bg-white/25 dark:bg-slate-900 dark:hover:bg-slate-800 border border-white/25 dark:border-[#263248] rounded-md flex items-center gap-1 cursor-pointer transition">
            <span>{currentCurr.display || currentCurr.code}</span>
            <span className="text-[8px] text-white dark:text-slate-400">▼</span>
          </button>
          {currencyDropdown && (
            <div className="absolute left-0 mt-1 w-36 bg-white dark:bg-slate-900 border border-slate-200 dark:border-[#263248] rounded-xl shadow-xl p-1 z-50 text-xs space-y-1">
              {currencyOpts.map(c => (
                <button key={c.code} type="button" onClick={() => handleSelectCurrency(c)} className={`w-full text-right px-2.5 py-1.5 rounded-lg cursor-pointer flex items-center justify-between ${currentCurr.code === c.code ? 'text-rose-600 dark:text-pink-400 font-bold bg-rose-50 dark:bg-slate-800' : 'text-slate-900 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800'}`}>
                  <span>{c.label}</span>
                  <span className="font-mono text-[10px] opacity-70">{c.code}</span>
                </button>
              ))}
            </div>
          )}
        </div>

        <button type="button" onClick={() => setActiveTab && setActiveTab('factory')} className="lp-topbar-btn w-[26px] h-[26px] rounded-md bg-white/15 hover:bg-white/25 dark:bg-slate-900 dark:hover:bg-slate-800 border border-white/25 dark:border-[#263248] flex items-center justify-center text-white dark:text-slate-300 dark:hover:text-white transition cursor-pointer" title="التنبيهات" aria-label="التنبيهات">
          <UiIcons.Bell className="w-3.5 h-3.5" />
        </button>
      </div>
    </header>
  );
}

export default AppTopbar;
