import React, { useMemo } from 'react';
import { canAccessSettingsTab } from '../../../config/rbac.js';

export const SETTINGS_HUBS = [
  { id: 'brand_fin', label: 'الهوية والمالية', tabs: [{ id: 'company', label: 'المؤسسة والمظهر' }, { id: 'currencies', label: 'العملات والصرف' }, { id: 'zatca', label: 'الفوترة ZATCA' }] },
  { id: 'gov_rbac', label: 'المستخدمون والحوكمة', tabs: [{ id: 'users', label: 'المستخدمين والصلاحيات', badgeKey: 'users' }, { id: 'security', label: 'الأمان والمصادقة MFA' }, { id: 'radar', label: 'رادار المطابقة والفترات' }] },
  { id: 'ops_tpl', label: 'التشغيل والقوالب', tabs: [{ id: 'templates', label: 'قوالب الطباعة' }, { id: 'size_matrices', label: 'مصفوفة المقاسات القياسية' }] },
  { id: 'int_dr', label: 'التكامل والنسخ الاحتياطي', tabs: [{ id: 'integrations', label: 'رسائل WhatsApp' }, { id: 'backup', label: 'النسخ الاحتياطي', badgeKey: 'backup' }] },
];

export function SettingsHeader({ currentUser, activeTab, setActiveTab, backupStatus, usersCount = 0, totalLogs = 0, onOpenAuditLogs }) {
  const visibleHubs = useMemo(() => (
    SETTINGS_HUBS.map((h) => ({ ...h, tabs: h.tabs.filter((t) => !currentUser || canAccessSettingsTab(currentUser, t.id)) }))
      .filter((h) => h.tabs.length > 0)
  ), [currentUser]);
  const normTab = activeTab === 'general' ? 'company' : activeTab;
  const activeHub = visibleHubs.find((h) => h.tabs.some((t) => t.id === normTab)) || visibleHubs[0] || { id: '', tabs: [] };
  const getBadge = (k) => (k === 'users' && usersCount > 0 ? usersCount : (k === 'backup' && backupStatus?.db_size_formatted ? backupStatus.db_size_formatted : null));

  return (
    <div className="shrink-0 space-y-2 select-none text-right" dir="rtl">
      <div className="lp-crm-portal-card min-h-[48px] py-2 px-4 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-[20px] flex flex-wrap items-center justify-between gap-2.5">
        <div className="flex items-center gap-2.5 min-w-0 flex-wrap">
          <span className="lp-mini-medallion w-8 h-8 rounded-full shrink-0 flex items-center justify-center">
            <svg className="w-4 h-4 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.065 2.572c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.572 1.065c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.065-2.572c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065z" /><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" /></svg>
          </span>
          <span className="text-[13px] font-extrabold text-slate-900 dark:text-slate-100 truncate">إعدادات النظام والحوكمة</span>
          <span className="text-[10px] bg-emerald-50 dark:bg-emerald-950/60 text-emerald-700 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800/60 px-2.5 py-0.5 rounded-full font-mono font-bold shrink-0">v2.4 Active</span>
        </div>

        <div className="flex items-center gap-2 shrink-0 flex-wrap">
          {onOpenAuditLogs && (
            <button type="button" onClick={onOpenAuditLogs} className="h-8 px-3.5 text-[11px] font-bold bg-white hover:bg-rose-50/60 dark:bg-slate-800 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-200 border border-slate-200 dark:border-slate-700 rounded-full flex items-center gap-1.5 transition cursor-pointer shrink-0">
              <svg className="w-3.5 h-3.5 text-rose-600 dark:text-pink-400 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M9 12l2 2 4-4m5.618-4.016A11.955 11.955 0 0112 2.944a11.955 11.955 0 01-8.618 3.04A12.02 12.02 0 003 9c0 5.591 3.824 10.29 9 11.622 5.176-1.332 9-6.03 9-11.622 0-1.042-.133-2.052-.382-3.016z" /></svg>
              <span>سجلات الأمان</span>
              {totalLogs > 0 && <span className="lp-crm-kpi-chip text-[10px] bg-rose-50 text-rose-700 dark:bg-pink-950/70 dark:text-pink-300 px-2 py-0.2 rounded-full font-mono font-bold border border-rose-200 dark:border-pink-800/60">{totalLogs}</span>}
            </button>
          )}
          <div className="h-8 px-3 text-[10.5px] font-mono font-bold rounded-full bg-slate-50 dark:bg-slate-800/80 border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-300 flex items-center gap-1.5 shrink-0">
            <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse" />
            <span>PostgreSQL Cloud</span>
          </div>
        </div>
      </div>

      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-2 flex flex-col sm:flex-row sm:items-center justify-between gap-2 shadow-xs">
        <div className="flex items-center gap-1 bg-slate-100 dark:bg-slate-800/90 p-1 rounded-full border border-slate-200 dark:border-slate-700 overflow-x-auto custom-scrollbar max-w-full">
          {visibleHubs.map((hub) => (
            <button key={hub.id} type="button" onClick={() => setActiveTab(hub.tabs[0].id)} className={`h-7 px-3.5 rounded-full text-[11px] font-bold transition whitespace-nowrap cursor-pointer shrink-0 border ${hub.id === activeHub.id ? 'lp-brand-cta border-transparent shadow-xs' : 'border-transparent text-slate-700 dark:text-slate-300 hover:bg-white dark:hover:bg-slate-700/70'}`}>
              {hub.label}
            </button>
          ))}
        </div>

        <div className="flex items-center gap-1.5 overflow-x-auto custom-scrollbar">
          {activeHub.tabs.map((t) => {
            const on = normTab === t.id;
            const badge = getBadge(t.badgeKey);
            return (
              <button key={t.id} type="button" onClick={() => setActiveTab(t.id)} className={`h-7 px-3 rounded-full text-[11px] font-bold transition whitespace-nowrap cursor-pointer shrink-0 flex items-center gap-1.5 border ${on ? 'lp-brand-active bg-rose-50 text-rose-800 border-rose-200 dark:bg-pink-950/60 dark:text-pink-200 dark:border-pink-800/70 shadow-2xs' : 'border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800/60 text-slate-600 dark:text-slate-300 hover:bg-slate-50 dark:hover:bg-slate-700'}`}>
                <span>{t.label}</span>
                {badge && <span className="text-[9.5px] px-1.5 py-0.2 rounded-full font-mono bg-white/80 dark:bg-slate-900/70 border border-current/20">{badge}</span>}
              </button>
            );
          })}
        </div>
      </div>
    </div>
  );
}
export default SettingsHeader;
