import React from 'react';
import DataTable from '../../../components/ui/DataTable.jsx';
import { CurrencyService } from '../../../services/currencyService.js';

export function VouchersTable({
  vouchers = [], accounts = [],
  activeTargetCurr = CurrencyService.getActiveCurrencyCode(),
  onOpenReverseModal, onSendWhatsApp
}) {
  const formatPay = (m) => {
    if (!m) return 'نقدي';
    const s = String(m).toLowerCase();
    if (s.includes('kuraimi') || s.includes('كريمي')) return 'كريمي إكسبرس';
    if (s.includes('jawali') || s.includes('جوالي')) return 'محفظة جوالي';
    if (s.includes('floosak') || s.includes('فلوسك')) return 'محفظة فلوسك';
    if (s.includes('onecash') || s.includes('ون كاش') || s.includes('ونكاش')) return 'ون كاش';
    if (s.includes('bank') || s.includes('تحويل') || s.includes('بنك')) return 'تحويل بنكي';
    if (s.includes('cheque') || s.includes('شيك')) return 'شيك بنكي';
    if (s.includes('network') || s.includes('شبكة')) return 'شبكة مصرفية';
    if (s.includes('cash') || s.includes('كاش') || s.includes('صندوق') || s.includes('خزين') || s.includes('101')) return 'نقدي';
    return m;
  };

  const getAccLabel = (raw, fallback) => {
    if (!raw) return fallback;
    const code = String(raw).trim().split(' - ')[0].trim();
    const m = (accounts || []).find((a) => [String(a.id), String(a.code), String(a.acc_code), `ACC-${a.code}`].includes(code) || String(a.id) === `ACC-${code}`);
    if (m && m.is_group) {
      const child = (accounts || []).find((a) => !a.is_group && (a.parent_account_id === m.id || String(a.parent_account_code) === String(m.code) || String(a.code || '').startsWith(`${m.code}.`)));
      if (child) return `${child.code || child.acc_code} - ${child.name || child.account_name || child.acc_name || child.code}`;
    }
    return m ? `${m.code || m.acc_code} - ${m.name || m.account_name || m.acc_name || m.name_en || m.code}` : raw;
  };

  if (!vouchers || !vouchers.length) {
    return (
      <div className="flex-1 flex flex-col items-center justify-center rounded-2xl border border-dashed border-slate-200 dark:border-slate-800 p-10 text-slate-500 dark:text-slate-400 text-xs font-bold select-none">
        <svg className="w-8 h-8 text-slate-400 mb-2 opacity-75" fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="1.5" d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
        </svg>
        <span>لا توجد سندات مسجلة تطابق معايير البحث والتصفية</span>
      </div>
    );
  }

  const baseCode = CurrencyService.BASE_CURRENCY;
  const prepared = vouchers.map((v) => {
    const rawAcc = v.account || v.acc_code || v.account_id || v.payment_source || '';
    const rawTarget = v.target_account || v.target_acc || '';
    const vCurr = CurrencyService.normalizeCode(v.currency || baseCode);
    const isSameCurr = vCurr === activeTargetCurr;
    const rawNum = isSameCurr ? (parseFloat(v.amount) || 0) : ((activeTargetCurr === baseCode && parseFloat(v.base_amount) > 0) ? parseFloat(v.base_amount) : CurrencyService.convert(v.amount, vCurr, activeTargetCurr, v.exchange_rate));
    const formattedAmt = (parseFloat(rawNum) || 0).toLocaleString('en-US', { minimumFractionDigits: activeTargetCurr === baseCode ? 0 : 2, maximumFractionDigits: 2 });
    const amtTooltip = !isSameCurr ? `${formattedAmt} ${activeTargetCurr} (المسجل: ${(parseFloat(v.amount) || 0).toLocaleString('en-US', { minimumFractionDigits: 2 })} ${vCurr})` : `${formattedAmt} ${activeTargetCurr}`;
    const typeCls = v.v_type === 'إيداع رأس مال' ? 'bg-amber-50 dark:bg-amber-950/60 text-amber-800 dark:text-amber-300 border-amber-200 dark:border-amber-800/60' : (v.v_type && (v.v_type.includes('قيد') || v.v_type.includes('تسوية'))) ? 'bg-indigo-50 dark:bg-indigo-950/60 text-indigo-700 dark:text-indigo-300 border-indigo-200 dark:border-indigo-800/60' : (v.isReceipt ? 'bg-emerald-50 dark:bg-teal-950/60 text-emerald-700 dark:text-teal-300 border-emerald-200 dark:border-teal-800/60' : 'bg-rose-50 dark:bg-rose-950/60 text-rose-700 dark:text-rose-300 border-rose-200 dark:border-rose-800/60');
    return { v, accLabel: getAccLabel(rawAcc, rawAcc || 'حساب مالي'), targetLabel: getAccLabel(rawTarget, rawTarget || 'حساب مقابل'), formattedAmt, amtTooltip, isReversed: v.status === 'reversed', typeCls };
  });

  const tableCols = [
    { key: 'type', header: 'النوع', align: 'center', nowrap: true, headerClassName: 'w-[92px]', cellClassName: 'px-1.5 truncate', cellTitle: ({ v }) => v.v_type, render: ({ v, isReversed, typeCls }) => (isReversed ? <span className="inline-flex px-2 py-0.5 rounded-full text-[10px] font-bold border bg-slate-100 dark:bg-slate-800 text-slate-500 border-slate-300 dark:border-slate-700">ملغى بقيد</span> : <span className={`inline-flex px-2 py-0.5 rounded-full text-[10px] font-bold border whitespace-nowrap ${typeCls}`}>{v.v_type}</span>) },
    { key: 'v_no', header: 'رقم السند', align: 'right', dir: 'ltr', nowrap: true, headerClassName: 'w-[125px]', cellClassName: 'truncate', cellTitle: ({ v }) => v.v_no, render: ({ v }) => <span className="font-mono text-slate-600 dark:text-slate-400 font-bold text-[11px] block truncate">{v.v_no}</span> },
    { key: 'party', header: 'الطرف / المستفيد', align: 'right', nowrap: true, headerClassName: 'w-[13%]', cellClassName: 'truncate', cellTitle: ({ v }) => v.party || '', render: ({ v }) => <span className="font-bold text-slate-900 dark:text-slate-100 block truncate">{v.party || ''}</span> },
    { key: 'amount', header: `المبلغ (${activeTargetCurr})`, align: 'left', dir: 'ltr', nowrap: true, headerClassName: 'w-[95px]', cellClassName: 'truncate', cellTitle: ({ amtTooltip }) => amtTooltip, render: ({ formattedAmt, isReversed }) => <span className={`inline-block font-mono font-extrabold text-xs tabular-nums ${isReversed ? 'line-through text-slate-400' : 'text-slate-900 dark:text-white'}`}>{formattedAmt}</span> },
    { key: 'pay_method', header: 'طريقة الدفع', align: 'center', nowrap: true, headerClassName: 'w-[95px]', cellClassName: 'px-1.5 truncate', cellTitle: ({ v }) => formatPay(v.pay_method), render: ({ v }) => <span className="lp-crm-kpi-chip inline-block px-2 py-0.5 rounded-full text-[10px] font-semibold bg-slate-50 dark:bg-slate-800/80 text-slate-600 dark:text-slate-300 border border-slate-200 dark:border-slate-700/70 truncate max-w-full">{formatPay(v.pay_method)}</span> },
    { key: 'account', header: 'الحساب المالي', align: 'right', nowrap: true, headerClassName: 'w-auto', cellClassName: 'truncate', cellTitle: ({ accLabel }) => accLabel, render: ({ accLabel }) => <span className="text-slate-700 dark:text-slate-200 text-[11px] block truncate">{accLabel}</span> },
    { key: 'target_account', header: 'الحساب المقابل', align: 'right', nowrap: true, headerClassName: 'w-auto', cellClassName: 'truncate', cellTitle: ({ targetLabel }) => targetLabel, render: ({ targetLabel }) => <span className="text-slate-700 dark:text-slate-200 text-[11px] block truncate">{targetLabel}</span> },
    { key: 'date', header: 'التاريخ', align: 'center', dir: 'ltr', nowrap: true, headerClassName: 'w-[88px]', cellClassName: 'px-1.5 truncate', cellTitle: ({ v }) => v.date || '', render: ({ v }) => <span className="font-mono text-slate-500 dark:text-slate-400 text-[11px] block truncate">{v.date || ''}</span> },
    { key: 'actions', header: 'إجراءات', align: 'center', nowrap: true, headerClassName: 'w-[100px]', render: ({ v, isReversed }) => (
      <div className="flex items-center justify-center gap-1">
        <a href={`/voucher.html?id=${encodeURIComponent(v.v_no || v.payment_no || v.id)}`} target="_blank" rel="noopener noreferrer" title="معاينة وطباعة السند الرسمي" className="w-6 h-6 rounded-full bg-white hover:bg-slate-100 dark:bg-slate-800 dark:hover:bg-slate-700 border border-slate-200 dark:border-slate-700 flex items-center justify-center transition shrink-0" style={{ color: 'var(--lp-ws-medallion-fg)' }}><svg className="w-3 h-3" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" /><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M2.458 12C3.732 7.943 7.523 5 12 5c4.478 0 8.268 2.943 9.542 7-1.274 4.057-5.064 7-9.542 7-4.477 0-8.268-2.943-9.542-7z" /></svg></a>
        <button type="button" onClick={() => onSendWhatsApp?.(v)} title="إرسال عبر واتساب" className="w-6 h-6 rounded-full bg-emerald-50 hover:bg-emerald-100 dark:bg-emerald-950/40 text-emerald-600 dark:text-emerald-400 border border-emerald-200 dark:border-emerald-800/60 flex items-center justify-center transition cursor-pointer shrink-0"><svg className="w-3 h-3" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M8 12h.01M12 12h.01M16 12h.01M21 12c0 4.418-4.03 8-9 8a9.863 9.863 0 01-4.255-.949L3 20l1.395-3.72C3.512 15.042 3 13.574 3 12c0-4.418 4.03-8 9-8s9 3.582 9 8z" /></svg></button>
        {!isReversed ? <button type="button" onClick={() => onOpenReverseModal?.(v)} title="إلغاء السند بقيد عكسي" className="w-6 h-6 rounded-full bg-rose-50 hover:bg-rose-100 dark:bg-rose-950/40 text-rose-600 dark:text-rose-400 border border-rose-200 dark:border-rose-800/60 flex items-center justify-center transition cursor-pointer shrink-0"><svg className="w-3 h-3" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M3 10h10a5 5 0 015 5v2m0 0l-3-3m3 3l3-3M3 10l3-3m-3 3l3 3" /></svg></button> : <span className="text-[9.5px] font-bold text-slate-400 bg-slate-100 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 px-1.5 py-0.5 rounded-full">معكوس</span>}
      </div>
    ) },
  ];

  return (
    <DataTable
      variant="dense"
      wrapperClassName="overflow-x-auto custom-scrollbar rounded-2xl border border-slate-200/80 dark:border-slate-800 bg-white dark:bg-[#111C38]/90 select-none"
      tableClassName="min-w-[980px]"
      theadClassName="sticky top-0 z-10 bg-slate-50/90 dark:bg-[#0F172A] border-b border-slate-200 dark:border-slate-800"
      theadRowClassName="h-9"
      thClassName="py-2 px-2 text-[11px] font-bold text-slate-700 dark:text-slate-200 whitespace-nowrap overflow-hidden"
      tbodyClassName="divide-y divide-slate-200/70 dark:divide-slate-800/60 bg-white dark:bg-transparent"
      rowClassName="h-9 hover:bg-fuchsia-50/40 dark:hover:bg-slate-800/40 text-[11.5px] font-medium transition-colors"
      rows={prepared}
      rowKey={({ v }) => v.id || v.v_no}
      columns={tableCols}
    />
  );
}
export default VouchersTable;
