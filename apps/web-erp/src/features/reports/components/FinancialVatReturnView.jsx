import React, { useState, useEffect } from 'react';
import { reportsAPI } from '../../../services/api/accountingApi.js';
import { CurrencyService } from '../../../services/currencyService.js';
import { VAT_REPORT_ORDER, VAT_BOX_LABELS } from '../../../utils/vatHelper.js';
import KpiCard from '../../../components/ui/KpiCard';
import DataTable from '../../../components/ui/DataTable';
import { TaxNotesSection } from './TaxNotesSection.jsx';

export function FinancialVatReturnView({ dateRange = {}, reportCurrency, fmtMoney, targetCode }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [refreshKey, setRefreshKey] = useState(0);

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
  }, [dateRange?.start, dateRange?.end, refreshKey]);

  const conv = (v) => CurrencyService.fromBase(Number(v || 0), targetCode, null, true);

  if (loading) {
    return <div className="p-10 text-center text-xs font-bold text-slate-400">جاري إعداد تقرير الإقرار الضريبي ومطابقته مع ميزان المراجعة...</div>;
  }

  const s = data || {};
  const renderVatTable = (title, boxes = {}) => (
    <div className="lp-crm-portal-card rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#111C38] overflow-hidden">
      <div className="px-4 py-2.5 bg-slate-50/80 dark:bg-[#0F172A] border-b border-slate-200 dark:border-slate-800 font-extrabold text-xs text-slate-900 dark:text-white">{title}</div>
      <DataTable
        rows={VAT_REPORT_ORDER}
        rowKey={(k) => k}
        theadRowClassName="h-8 bg-slate-50/50 dark:bg-slate-900/50 text-slate-600 dark:text-slate-300 font-bold border-b border-slate-200 dark:border-slate-800"
        tbodyClassName="divide-y divide-slate-200/70 dark:divide-slate-800/80"
        rowClassName="h-9 hover:bg-fuchsia-50/30 dark:hover:bg-slate-800/40"
        columns={[
          { key: 'box', header: 'الشريحة الضريبية', headerClassName: 'py-1.5', cellClassName: 'font-bold text-slate-800 dark:text-slate-200', render: (k) => VAT_BOX_LABELS[k] },
          { key: 'base', header: `الوعاء الخاضع / الصافي (${reportCurrency})`, numeric: true, headerClassName: 'py-1.5', cellClassName: 'font-bold', render: (k) => `${fmtMoney(conv(boxes[k]?.taxable_base))} ${targetCode}` },
          { key: 'vat', header: `مبلغ الضريبة (${reportCurrency})`, numeric: true, headerClassName: 'py-1.5', cellClassName: 'font-extrabold text-pink-600 dark:text-pink-400', render: (k) => `${fmtMoney(conv(boxes[k]?.vat_amount))} ${targetCode}` },
        ]}
      />
    </div>
  );

  return (
    <div className="space-y-3 animate-fadeIn">
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5">
        <KpiCard className="px-4 py-3 min-h-0" label="ضريبة المخرجات (204)" labelClassName="text-slate-600 dark:text-slate-300" ltr tone="rose" value={`${fmtMoney(conv(s.output_vat))} ${targetCode}`} />
        <KpiCard className="px-4 py-3 min-h-0" label="ضريبة المدخلات (109)" labelClassName="text-slate-600 dark:text-slate-300" ltr tone="skySoft" value={`${fmtMoney(conv(s.input_vat))} ${targetCode}`} />
        <KpiCard className="px-4 py-3 min-h-0" label="صافي الضريبة المستحقة" labelClassName="text-slate-600 dark:text-slate-300" ltr value={`${fmtMoney(conv(s.net_vat_payable))} ${targetCode}`} />
        <KpiCard className="px-4 py-3 min-h-0" label="مطابقة ميزان المراجعة" labelClassName="text-slate-600 dark:text-slate-300">
          <span className={`px-2.5 py-0.5 rounded-full text-[10.5px] font-bold border shrink-0 ${s.is_reconciled ? 'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-500/10 dark:text-emerald-300 dark:border-emerald-800' : 'bg-rose-50 text-rose-700 border-rose-200'}`}>
            {s.is_reconciled ? 'مطابق 0.00 ' : `فرق: ${fmtMoney(conv(s.reconciliation_diff))}`}
          </span>
        </KpiCard>
      </div>

      {renderVatTable('1. المبيعات وضريبة المخرجات (Output VAT - حساب 204)', s.sales)}
      {renderVatTable('2. المشتريات وضريبة المدخلات المستردة (Input VAT - حساب 109)', s.purchases)}

      <div className="lp-crm-portal-card rounded-2xl border border-slate-200 dark:border-slate-800 bg-slate-50/80 dark:bg-[#0F172A] px-4 py-3 flex flex-wrap items-center justify-between gap-2 text-xs font-bold">
        <span>صافي الإقرار (مخرجات - مدخلات): <strong dir="ltr" className="font-mono">{fmtMoney(conv(s.net_vat_payable))} {targetCode}</strong></span>
        <span>صافي ميزان المراجعة (204 - 109): <strong dir="ltr" className="font-mono">{fmtMoney(conv(s.trial_balance_net_vat))} {targetCode}</strong></span>
        <span>فرق المطابقة: <strong dir="ltr" className="font-mono text-emerald-600 dark:text-emerald-400">{fmtMoney(conv(s.reconciliation_diff))} {targetCode}</strong></span>
      </div>

      <TaxNotesSection dateRange={dateRange} fmtMoney={fmtMoney} onNoteCreated={() => setRefreshKey((k) => k + 1)} />
    </div>
  );
}

export default FinancialVatReturnView;