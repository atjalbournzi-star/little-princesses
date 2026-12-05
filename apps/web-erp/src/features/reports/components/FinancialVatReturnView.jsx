import React, { useState, useEffect } from 'react';
import { reportsAPI } from '../../../services/api/accountingApi.js';
import { CurrencyService } from '../../../services/currencyService.js';

const BOX_LABELS = {
  STANDARD: 'خاضع للنسبة القياسية (15%)',
  ZERO_RATED: 'خاضع للنسبة الصفرية (0% - Zero-Rated)',
  EXEMPT: 'معفى من الضريبة (0% - Exempt)',
};

export function FinancialVatReturnView({ dateRange = {}, reportCurrency, fmtMoney, targetCode }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    setLoading(true);
    const params = {};
    if (dateRange?.start) params.start_date = dateRange.start;
    if (dateRange?.end) params.end_date = dateRange.end;
    reportsAPI.getVatReturn(params)
      .then((res) => { if (active && res?.success && res.data) setData(res.data); })
      .catch(() => {})
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [dateRange?.start, dateRange?.end]);

  const conv = (v) => CurrencyService.fromBase(Number(v || 0), targetCode, null, true);
  const kpi = 'lp-crm-kpi-card rounded-[20px] border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#111C38] px-4 py-3 flex items-center justify-between gap-2';

  if (loading) {
    return <div className="p-10 text-center text-xs font-bold text-slate-400">جاري إعداد تقرير الإقرار الضريبي ومطابقته مع ميزان المراجعة...</div>;
  }

  const s = data || {};
  const renderVatTable = (title, boxes = {}) => (
    <div className="lp-crm-portal-card rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#111C38] overflow-hidden">
      <div className="px-4 py-2.5 bg-slate-50/80 dark:bg-[#0F172A] border-b border-slate-200 dark:border-slate-800 font-extrabold text-xs text-slate-900 dark:text-white">{title}</div>
      <table className="w-full text-[11.5px] text-right border-collapse">
        <thead>
          <tr className="h-8 bg-slate-50/50 dark:bg-slate-900/50 text-slate-600 dark:text-slate-300 font-bold border-b border-slate-200 dark:border-slate-800">
            <th className="px-3 py-1.5">الشريحة الضريبية</th>
            <th className="px-3 py-1.5 text-left font-mono">الوعاء الخاضع / الصافي ({reportCurrency})</th>
            <th className="px-3 py-1.5 text-left font-mono">مبلغ الضريبة ({reportCurrency})</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-200/70 dark:divide-slate-800/80">
          {['STANDARD', 'ZERO_RATED', 'EXEMPT'].map((k) => (
            <tr key={k} className="h-9 hover:bg-fuchsia-50/30 dark:hover:bg-slate-800/40">
              <td className="px-3 py-1.5 font-bold text-slate-800 dark:text-slate-200">{BOX_LABELS[k]}</td>
              <td dir="ltr" className="px-3 py-1.5 text-left font-mono font-bold tabular-nums">{fmtMoney(conv(boxes[k]?.taxable_base))} {targetCode}</td>
              <td dir="ltr" className="px-3 py-1.5 text-left font-mono font-extrabold text-pink-600 dark:text-pink-400 tabular-nums">{fmtMoney(conv(boxes[k]?.vat_amount))} {targetCode}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );

  return (
    <div className="space-y-3 animate-fadeIn">
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5">
        <div className={kpi}><span className="text-xs font-bold text-slate-600 dark:text-slate-300">ضريبة المخرجات (204)</span><span dir="ltr" className="font-mono font-extrabold text-rose-600 dark:text-rose-400">{fmtMoney(conv(s.output_vat))} {targetCode}</span></div>
        <div className={kpi}><span className="text-xs font-bold text-slate-600 dark:text-slate-300">ضريبة المدخلات (109)</span><span dir="ltr" className="font-mono font-extrabold text-sky-600 dark:text-sky-400">{fmtMoney(conv(s.input_vat))} {targetCode}</span></div>
        <div className={kpi}><span className="text-xs font-bold text-slate-600 dark:text-slate-300">صافي الضريبة المستحقة</span><span dir="ltr" className="font-mono font-extrabold text-slate-900 dark:text-white">{fmtMoney(conv(s.net_vat_payable))} {targetCode}</span></div>
        <div className={kpi}>
          <span className="text-xs font-bold text-slate-600 dark:text-slate-300">مطابقة ميزان المراجعة</span>
          <span className={`px-2.5 py-0.5 rounded-full text-[10.5px] font-bold border ${s.is_reconciled ? 'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-500/10 dark:text-emerald-300 dark:border-emerald-800' : 'bg-rose-50 text-rose-700 border-rose-200'}`}>
            {s.is_reconciled ? 'مطابق 0.00 ' : `فرق: ${fmtMoney(conv(s.reconciliation_diff))}`}
          </span>
        </div>
      </div>

      {renderVatTable('1. المبيعات وضريبة المخرجات (Output VAT - حساب 204)', s.sales)}
      {renderVatTable('2. المشتريات وضريبة المدخلات المستردة (Input VAT - حساب 109)', s.purchases)}

      <div className="lp-crm-portal-card rounded-2xl border border-slate-200 dark:border-slate-800 bg-slate-50/80 dark:bg-[#0F172A] px-4 py-3 flex flex-wrap items-center justify-between gap-2 text-xs font-bold">
        <span>صافي الإقرار (مخرجات - مدخلات): <strong dir="ltr" className="font-mono">{fmtMoney(conv(s.net_vat_payable))} {targetCode}</strong></span>
        <span>صافي ميزان المراجعة (204 - 109): <strong dir="ltr" className="font-mono">{fmtMoney(conv(s.trial_balance_net_vat))} {targetCode}</strong></span>
        <span>فرق المطابقة: <strong dir="ltr" className="font-mono text-emerald-600 dark:text-emerald-400">{fmtMoney(conv(s.reconciliation_diff))} {targetCode}</strong></span>
      </div>
    </div>
  );
}

export default FinancialVatReturnView;