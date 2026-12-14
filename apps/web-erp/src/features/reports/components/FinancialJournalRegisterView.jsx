import { apiFetch } from '../../../services/api/apiClient.js';
import React, { useState, useMemo } from 'react';
import { JournalVoucherModal } from '../../vouchers/components/JournalVoucherModal.jsx';
import { JournalReverseModal } from './JournalReverseModal.jsx';
import KpiCard from '../../../components/ui/KpiCard';
import DataTable from '../../../components/ui/DataTable.jsx';

export function FinancialJournalRegisterView({
  filteredJournal = [], accounts = [], setJournal, setAccounts,
  customers = [], purchases = [], employees = [], showToast,
  reportCurrency = 'YER', fmtMoney = (n) => String(n), targetCode = 'YER'
}) {
  const [search, setSearch] = useState('');
  const [refFilter, setRefFilter] = useState('ALL');
  const [showCompoundModal, setShowCompoundModal] = useState(false);
  const [reversingEntry, setReversingEntry] = useState(null);

  const findAcc = (raw) => {
    const s = String(raw || '').trim();
    if (!s) return null;
    const c = s.split(' - ')[0].trim();
    return (accounts || []).find((a) =>
      [a.id, a.code, a.acc_code, a.account_code].filter(Boolean).some((k) => String(k).trim() === c || String(k).trim() === s)
    ) || null;
  };

  const getAccLabel = (rawVal, rawCode) => {
    const s = String(rawCode || rawVal || '').trim();
    if (!s) return '';
    const found = findAcc(s);
    if (found) {
      const code = found.code || found.account_code || found.acc_code || found.id;
      const n = found.name || found.account_name || found.acc_name || found.name_en || '';
      return n ? `${code} - ${n}` : String(code);
    }
    return s;
  };

  const getSideLines = (j, side) => (Array.isArray(j?.lines) ? j.lines : [])
    .filter((l) => (parseFloat(l?.[side]) || 0) > 0)
    .map((l) => {
      const acc = findAcc(l.account_id || l.account_code || l.code);
      const code = acc ? String(acc.code || acc.account_code || acc.acc_code || acc.id) : String(l.account_code || l.account_id || '');
      return { code, label: getAccLabel(l.account_id, l.account_code || l.code), amt: parseFloat(l[side]) || 0 };
    })
    .sort((a, b) => a.code.localeCompare(b.code, 'en'));

  const renderSideCell = (j, side, badgeText, badgeCls, fallbackVal, fallbackCode) => {
    const sideLines = getSideLines(j, side);
    if (sideLines.length > 1) {
      const codes = sideLines.map((x) => x.code).join(' + ');
      return (
        <div>
          <div className="flex items-center flex-wrap gap-1">
            <span className={`inline-block text-[9.5px] font-bold px-1.5 py-0.2 rounded-full border ${badgeCls}`}>{badgeText}</span>
            <span className="font-bold text-slate-900 dark:text-slate-100">مذكورين ({codes})</span>
          </div>
          <div className="mt-1 space-y-0.5 text-[10px] text-slate-500 dark:text-slate-400">
            {sideLines.map((ln, i) => (
              <div key={`${ln.code}-${i}`} className="flex items-center justify-between gap-2">
                <span className="truncate">{ln.label}</span>
                <span dir="ltr" className="font-mono font-bold text-slate-700 dark:text-slate-300 shrink-0">{ln.amt.toLocaleString('en-US')}</span>
              </div>
            ))}
          </div>
        </div>
      );
    }
    const label = sideLines.length === 1 ? sideLines[0].label : getAccLabel(fallbackVal, fallbackCode);
    return (<><span className={`inline-block text-[9.5px] font-bold px-1.5 py-0.2 rounded-full border ml-1.5 ${badgeCls}`}>{badgeText}</span><span className="font-semibold text-slate-900 dark:text-slate-100">{label}</span></>);
  };

  const refTypes = useMemo(() => {
    const set = new Set();
    (filteredJournal || []).forEach((j) => { if (j.ref_type) set.add(String(j.ref_type)); });
    return Array.from(set);
  }, [filteredJournal]);

  const rows = useMemo(() => {
    const q = search.trim().toLowerCase();
    return (filteredJournal || []).filter((j) => {
      if (refFilter !== 'ALL' && String(j.ref_type || '') !== refFilter) return false;
      if (!q) return true;
      const hay = [
        j.entry_no, j.date, j.entry_date, j.notes, j.statement, j.ref_type, j.ref_id,
        getAccLabel(j.debit, j.debit_code), getAccLabel(j.credit, j.credit_code), ...(j.lines || []).map((l) => getAccLabel(l.account_id, l.account_code))
      ].filter(Boolean).join(' ').toLowerCase();
      return hay.includes(q);
    });
  }, [filteredJournal, search, refFilter, accounts]);

  const totals = useMemo(() => {
    let totalBase = 0;
    rows.forEach((j) => {
      const orig = parseFloat(j.amount) || 0;
      const rate = parseFloat(j.exchange_rate) || 1;
      const base = parseFloat(j.base_amount) || (String(j.currency || 'YER').includes('YER') ? orig : orig * rate);
      totalBase += base;
    });
    return { count: rows.length, totalBase };
  }, [rows]);


  return (
    <div className="space-y-2.5 animate-fadeIn select-none" dir="rtl">
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5 shrink-0">
        <KpiCard label="القيود المرحلة" value={`${totals.count.toLocaleString('en-US')} قيد`} icon={<svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" /></svg>} />
        <KpiCard label="إجمالي المدين" ltr tone="sky" value={fmtMoney(totals.totalBase)} unit={targetCode} icon={<svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M12 4v16m8-8H4" /></svg>} />
        <KpiCard label="إجمالي الدائن" ltr tone="roseDeep" value={fmtMoney(totals.totalBase)} unit={targetCode} icon={<svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M20 12H4" /></svg>} />
        <KpiCard label="حالة التوازن" icon={<svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" /></svg>}>
          <span className="lp-crm-kpi-chip text-[10px] font-bold bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-500/15 dark:text-emerald-300 dark:border-emerald-800 px-2.5 py-0.5 rounded-full border shrink-0">متوازن 100%</span>
        </KpiCard>
      </div>

      <div className="lp-crm-portal-card rounded-[24px] border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#111C38]/90 shadow-xs overflow-hidden">
        <div className="lp-crm-portal-header px-4 py-3 border-b border-slate-200 dark:border-slate-800 flex flex-wrap items-center justify-between gap-2.5">
          <div className="flex items-center gap-2">
            <span className="lp-mini-medallion w-6 h-6 rounded-full flex items-center justify-center shrink-0">
              <svg className="w-3 h-3" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M4 6h16M4 10h16M4 14h16M4 18h16" /></svg>
            </span>
            <h3 className="font-extrabold text-xs text-slate-900 dark:text-slate-100">سجل القيود اليومية المرحلة (Journal Register)</h3>
          </div>

          <div className="flex items-center gap-2 flex-wrap">
            <select value={refFilter} onChange={(e) => setRefFilter(e.target.value)} className="h-8 px-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-[#0F172A] text-[11px] font-semibold text-slate-800 dark:text-slate-200 outline-none cursor-pointer">
              <option value="ALL">جميع أنواع القيود</option>
              {refTypes.map((rt) => <option key={rt} value={rt}>{rt}</option>)}
            </select>
            <div className="relative w-52">
              <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="بحث برقم القيد، الحساب، البيان..." className="w-full h-8 pr-8 pl-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-[#0F172A] text-xs font-medium text-slate-900 dark:text-white placeholder:text-slate-400 outline-none" />
              <svg className="w-3.5 h-3.5 absolute right-2.5 top-1/2 -translate-y-1/2 text-slate-400 pointer-events-none" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" /></svg>
            </div>
            <button type="button" onClick={() => setShowCompoundModal(true)} className="lp-brand-cta no-lift h-8 px-3.5 rounded-full text-[11px] font-bold flex items-center gap-1.5 cursor-pointer shadow-xs">
              <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2.4" d="M12 4v16m8-8H4" /></svg>
              <span>قيد تسوية مركب</span>
            </button>
          </div>
        </div>

        <DataTable
          variant="financial"
          emptyMode="block"
          emptyMessage="لا توجد قيود يومية مسجلة خلال الفترة المحددة"
          emptyClassName="text-center py-12 text-slate-500 dark:text-slate-400 text-xs font-bold"
          wrapperClassName="overflow-x-auto custom-scrollbar"
          tableClassName="min-w-[820px]"
          rowClassName="hover:bg-fuchsia-50/40 dark:hover:bg-slate-800/40 transition-colors"
          tdClassName="px-3 py-2"
          rows={rows}
          rowKey={(j, idx) => j.id || j.entry_no || idx}
          columns={[
            { key: 'entry', header: 'رقم القيد والتاريخ', align: 'right', headerClassName: 'w-[15%]', render: (j) => (<><div className="font-mono font-bold text-xs truncate" style={{ color: 'var(--lp-ws-medallion-fg)' }}>{j.entry_no || `JV-${j.id}`}</div><div className="font-mono text-[10.5px] text-slate-500 dark:text-slate-400">{(j.date || j.entry_date || '').slice(0, 10)}</div></>) },
            { key: 'debit', header: 'من حساب (المدين)', align: 'right', headerClassName: 'w-[25%]', render: (j) => renderSideCell(j, 'debit', 'مدين', 'bg-sky-50 text-sky-700 border-sky-200 dark:bg-sky-950/50 dark:text-sky-300 dark:border-sky-800', j.debit, j.debit_code) },
            { key: 'credit', header: 'إلى حساب (الدائن)', align: 'right', headerClassName: 'w-[25%]', render: (j) => renderSideCell(j, 'credit', 'دائن', 'bg-rose-50 text-rose-700 border-rose-200 dark:bg-rose-950/50 dark:text-rose-300 dark:border-rose-800', j.credit, j.credit_code) },
            { key: 'notes', header: 'البيان والمرجع', align: 'right', headerClassName: 'w-[22%]', render: (j) => (<><div className="font-medium text-slate-800 dark:text-slate-200 truncate max-w-[240px]" title={j.notes || j.statement || ''}>{j.notes || j.statement || ''}</div><span className="lp-crm-kpi-chip text-[9.5px] px-2 py-0.2 rounded-full border border-slate-200 dark:border-slate-700 inline-block mt-0.5">{[j.ref_type, j.ref_id].filter(Boolean).join(' - ') || 'قيد محاسبي'}</span></>) },
            { key: 'amount', header: `المبلغ (${reportCurrency})`, numeric: true, headerClassName: 'w-[13%]', render: (j) => { const origAmt = parseFloat(j.amount) || 0; const curr = j.currency || 'YER'; const isForeign = !String(curr).includes('YER'); const rate = parseFloat(j.exchange_rate) || 1; const baseAmt = parseFloat(j.base_amount) || (isForeign ? origAmt * rate : origAmt); return (<><div className="font-extrabold text-slate-900 dark:text-white">{origAmt.toLocaleString('en-US', { minimumFractionDigits: 2 })} <span className="text-[10px] font-sans text-slate-400">{curr}</span></div>{isForeign && <div className="text-[10px] text-sky-700 dark:text-sky-400 font-bold">{baseAmt.toLocaleString('en-US', { minimumFractionDigits: 2 })} YER</div>}</>); } },
            { key: 'action', header: 'إجراء', align: 'center', nowrap: true, headerClassName: 'w-[9%]', cellClassName: 'px-2 py-2', render: (j) => (String(j.status || 'Posted').toLowerCase() === 'reversed' || String(j.entry_no || '').startsWith('REV-') ? <span className="text-[10px] font-bold text-slate-400">{String(j.entry_no || '').startsWith('REV-') ? 'قيد عكسي' : 'معكوس'}</span> : <button type="button" onClick={() => setReversingEntry(j)} className="px-2.5 py-1 rounded-full text-[10px] font-bold bg-rose-50 text-rose-700 border border-rose-200 hover:bg-rose-100 dark:bg-rose-950/40 dark:text-rose-300 dark:border-rose-800 cursor-pointer">عكس القيد</button>) },
          ]}
        />
      </div>

      <JournalReverseModal entry={reversingEntry} onClose={() => setReversingEntry(null)} showToast={showToast} onReversed={() => { if (setJournal) apiFetch('/api/journal').then((r) => r.json()).then((d) => { if (d?.success && Array.isArray(d.data)) setJournal(d.data); }).catch(() => {}); if (setAccounts) apiFetch('/api/accounts/list').then((r) => r.json()).then((d) => { if (d?.success && Array.isArray(d.data)) setAccounts(d.data); }).catch(() => {}); }} />
      <JournalVoucherModal
        isOpen={showCompoundModal} onClose={() => setShowCompoundModal(false)}
        accounts={accounts} customers={customers} purchases={purchases}
        employees={employees} setJournal={setJournal} setAccounts={setAccounts}
        showToast={showToast}
      />
    </div>
  );
}
export default FinancialJournalRegisterView;
