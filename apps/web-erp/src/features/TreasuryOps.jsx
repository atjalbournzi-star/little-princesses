import React, { useState, useEffect, useCallback, useMemo } from 'react';
import { chequesAPI, bankReconAPI } from '../services/api/treasuryOpsApi.js';
import { API } from '../services/api.js';
import { ChequesPanel } from './treasury/components/ChequesPanel.jsx';
import { BankReconPanel } from './treasury/components/BankReconPanel.jsx';
import { CHEQUE_STATUS, BANK_RECON_STATUS } from '../utils/chequeHelper.js';

export function TreasuryOps({ accounts = [], setAccounts, setJournal, customers = [], showToast }) {
  const [subTab, setSubTab] = useState('cheques');
  const [cheques, setCheques] = useState([]);
  const [recons, setRecons] = useState([]);
  const [loading, setLoading] = useState(true);

  const bankAccounts = useMemo(() => (accounts || []).filter((a) => {
    const code = String(a.code || a.account_code || '');
    return !a.is_group && (code.startsWith('102') || String(a.account_category || '').toLowerCase().includes('bank'));
  }), [accounts]);

  const loadAll = useCallback(async (syncAccounting = false) => {
    setLoading(true);
    try {
      const [cRows, rRows] = await Promise.all([chequesAPI.list(), bankReconAPI.list()]);
      setCheques(cRows);
      setRecons(rRows);
      if (syncAccounting) {
        const [accRes, jRows] = await Promise.all([
          API.accounting.syncChart().catch(() => null),
          API.accounting.journal.getJournalEntries().catch(() => null),
        ]);
        if (accRes?.success && Array.isArray(accRes.data) && setAccounts) setAccounts(accRes.data);
        if (Array.isArray(jRows) && setJournal) setJournal(jRows);
      }
    } catch (err) {
      showToast && showToast(err.message || 'تعذر تحميل بيانات الشيكات والتسوية البنكية', 'error');
    } finally {
      setLoading(false);
    }
  }, [setAccounts, setJournal, showToast]);

  useEffect(() => { loadAll(false); }, [loadAll]);

  const stats = useMemo(() => {
    const onHand = cheques.filter((c) => c.status === CHEQUE_STATUS.RECEIVED).reduce((s, c) => s + Number(c.base_amount || 0), 0);
    const underColl = cheques.filter((c) => c.status === CHEQUE_STATUS.DEPOSITED).reduce((s, c) => s + Number(c.base_amount || 0), 0);
    const clearedCnt = cheques.filter((c) => c.status === CHEQUE_STATUS.CLEARED).length;
    const bouncedCnt = cheques.filter((c) => c.status === CHEQUE_STATUS.BOUNCED).length;
    const reconCnt = recons.filter((r) => r.status === BANK_RECON_STATUS.RECONCILED).length;
    return { onHand, underColl, clearedCnt, bouncedCnt, reconCnt };
  }, [cheques, recons]);

  const cardCls = 'lp-crm-kpi-card rounded-[20px] border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#111C38] px-4 py-3 flex items-center justify-between gap-2';

  return (
    <div className="space-y-3 animate-fadeIn text-right select-none" dir="rtl">
      <div className="lp-crm-portal-card rounded-[22px] border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#111C38] px-4 py-3 flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-sm font-extrabold text-slate-900 dark:text-white">حافظة الشيكات والتسوية البنكية (Treasury Operations)</h2>
          <p className="text-[11px] text-slate-500 dark:text-slate-400">دورة الشيكات (103.01 / 103.02) ومطابقة كشوف الحسابات البنكية والعمولات (509) وفق معايير IFRS</p>
        </div>
        <div className="flex items-center gap-1.5">
          {[['cheques', `حافظة الشيكات (${cheques.length})`], ['bank_recon', `التسوية البنكية (${recons.length})`]].map(([k, txt]) => (
            <button key={k} type="button" onClick={() => setSubTab(k)} className={`h-8 px-3.5 rounded-full text-xs font-bold border cursor-pointer transition ${subTab === k ? 'bg-rose-50 text-rose-800 border-rose-200 dark:bg-pink-600 dark:text-white dark:border-pink-500' : 'border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300'}`}>{txt}</button>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5">
        <div className={cardCls}><span className="text-xs font-bold text-slate-600 dark:text-slate-300">شيكات بالخزينة (103.01)</span><span dir="ltr" className="font-mono font-extrabold text-sky-600 dark:text-sky-400">{stats.onHand.toLocaleString('en-US')}</span></div>
        <div className={cardCls}><span className="text-xs font-bold text-slate-600 dark:text-slate-300">برسم التحصيل (103.02)</span><span dir="ltr" className="font-mono font-extrabold text-amber-600 dark:text-amber-400">{stats.underColl.toLocaleString('en-US')}</span></div>
        <div className={cardCls}><span className="text-xs font-bold text-slate-600 dark:text-slate-300">الشيكات المحصّلة</span><span dir="ltr" className="font-mono font-extrabold text-emerald-600 dark:text-emerald-400">{stats.clearedCnt}</span></div>
        <div className={cardCls}><span className="text-xs font-bold text-slate-600 dark:text-slate-300">تسويات بنكية معتمدة</span><span dir="ltr" className="font-mono font-extrabold text-pink-600 dark:text-pink-400">{stats.reconCnt}</span></div>
      </div>

      {loading ? (
        <div className="p-10 text-center text-xs font-bold text-slate-400">جاري تحميل بيانات الشيكات والتسويات البنكية...</div>
      ) : subTab === 'cheques' ? (
        <ChequesPanel cheques={cheques} customers={customers} bankAccounts={bankAccounts} onRefresh={() => loadAll(true)} showToast={showToast} />
      ) : (
        <BankReconPanel reconciliations={recons} bankAccounts={bankAccounts} onRefresh={() => loadAll(true)} showToast={showToast} />
      )}
    </div>
  );
}

export default TreasuryOps;