import React from 'react';
import { Journal } from '../../Journal.jsx';

// src/features/journal/components/JournalHeader.jsx
// Page header, KPI stats bar, and sub-tab navigation for the Journal feature

export function JournalHeader({ journal, trialBalance, activeSubTab, setActiveSubTab }) {
  const tabs = [
    { id: 'entries',       icon: '📑', label: `القيود اليومية (${(journal || []).length})` },
    { id: 'ledger',        icon: '📖', label: 'دفتر الأستاذ العام' },
    { id: 'trial_balance', icon: '⚖️', label: 'ميزان المراجعة' }
  ];

  const tb = trialBalance || { grand_total_debit: 0, grand_total_credit: 0, is_balanced: true, diff: 0 };

  return (
    <div className="lp-crm-portal-card bg-white dark:bg-[#111C38] rounded-[24px] border border-slate-200 dark:border-slate-800 shadow-xs overflow-hidden">
      {/* ── رأس الصفحة ── */}
      <div className="p-4 border-b border-slate-200 dark:border-slate-800 flex flex-col sm:flex-row sm:items-center justify-between gap-3 lp-crm-portal-header">
        <div className="flex items-center gap-3.5">
          <div className="w-12 h-12 rounded-2xl bg-rose-50 dark:bg-pink-950/60 text-fuchsia-700 dark:text-pink-300 border border-rose-200 dark:border-pink-800/60 flex items-center justify-center text-xl font-bold shadow-xs">
            📑
          </div>
          <div>
            <h1 className="text-base md:text-lg font-bold text-slate-900 dark:text-white">
              نظام المحاسبة والقيود اليومية ودفتر الأستاذ (General Ledger & Double-Entry)
            </h1>
            <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
              إدارة القيود المحاسبية المزدوجة المتوازنة بالريال اليمني والعملات الأجنبية
            </p>
          </div>
        </div>

        {/* تبويبات التنقل */}
        <div className="flex bg-slate-50 dark:bg-[#0F172A] p-1 rounded-xl border border-slate-200 dark:border-slate-800 gap-1">
          {tabs.map(t => (
            <button
              key={t.id}
              onClick={() => setActiveSubTab(t.id)}
              className={`px-4 py-2 rounded-lg text-xs font-bold transition cursor-pointer flex items-center gap-1.5 ${
                activeSubTab === t.id
                  ? 'lp-brand-active bg-rose-50 text-rose-800 dark:bg-pink-950/60 dark:text-pink-200 dark:text-pink-300 shadow-xs border border-slate-200 dark:border-slate-800'
                  : 'text-slate-500 dark:text-slate-400 hover:text-slate-900 dark:text-white'
              }`}
            >
              <span>{t.icon}</span>
              <span>{t.label}</span>
            </button>
          ))}
        </div>
      </div>

      {/* ── شريط المؤشرات السريعة (KPIs) ── */}
      <div className="grid grid-cols-2 sm:grid-cols-4 border-b border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-[#0F172A] divide-x divide-x-reverse divide-slate-200/70 dark:divide-slate-800">
        <div className="p-4 text-center">
          <span className="text-xs font-semibold text-slate-500 dark:text-slate-400 block">إجمالي القيود المرحلة</span>
          <span className="text-xl font-extrabold font-mono tabular-nums text-slate-900 dark:text-white mt-1 block">
            {(journal || []).length} <span className="text-xs font-medium text-slate-500 dark:text-slate-400">قيد</span>
          </span>
        </div>
        <div className="p-4 text-center">
          <span className="text-xs font-semibold text-slate-500 dark:text-slate-400 block">إجمالي مدين ميزان المراجعة</span>
          <span className="text-xl font-extrabold font-mono tabular-nums text-teal-700 dark:text-teal-400 mt-1 block">
            {tb.grand_total_debit.toLocaleString('en-US')} <span className="text-xs font-medium text-slate-500 dark:text-slate-400">YER ﷼</span>
          </span>
        </div>
        <div className="p-4 text-center">
          <span className="text-xs font-semibold text-slate-500 dark:text-slate-400 block">إجمالي دائن ميزان المراجعة</span>
          <span className="text-xl font-extrabold font-mono tabular-nums text-teal-700 dark:text-teal-400 mt-1 block">
            {tb.grand_total_credit.toLocaleString('en-US')} <span className="text-xs font-medium text-slate-500 dark:text-slate-400">YER ﷼</span>
          </span>
        </div>
        <div className="p-4 text-center">
          <span className="text-xs font-semibold text-slate-500 dark:text-slate-400 block">حالة توازن النظام المحاسبي</span>
          <span className={`text-sm font-bold mt-1 inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full ${
            tb.is_balanced ? 'bg-emerald-50 text-[#137333] border border-emerald-200' : 'bg-rose-50 text-[#D64545] border border-rose-200'
          }`}>
            {tb.is_balanced ? '✓ متوازن تماماً (0.00 فرق)' : `⚠️ غير متوازن (فرق: ${tb.diff})`}
          </span>
        </div>
      </div>
    </div>
  );
}

export default JournalHeader;
