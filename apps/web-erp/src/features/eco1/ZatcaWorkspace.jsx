import React, { useCallback, useEffect, useState } from 'react';
import DataTable from '../../components/ui/DataTable.jsx';
import KpiCard from '../../components/ui/KpiCard.jsx';
import { resolveRoleFlags } from '../../config/rbac.js';
import {
  fetchZatcaGatewayLogs, fetchZatcaOnboardingStatus, fetchZatcaPhase2Invoices,
  getActiveStoredUser, issueZatcaPhase2, retryPendingZatca, verifyZatcaPhase2Chain,
} from '../../services/api/eco1Api.js';
import { ZatcaOnboardingPanel } from './ZatcaOnboardingPanel.jsx';

const SUB_TABS = [
  { id: 'invoices', label: 'فواتير المرحلة الثانية (UBL 2.1 / PIH)' },
  { id: 'onboarding', label: 'تهيئة الشهادات (CSR / CCSID / PCSID)' },
];
const INP = 'mt-1 w-full h-8 px-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs';

export function ZatcaWorkspace({ currentUser, showToast }) {
  const { isAdmin, isAccountant } = resolveRoleFlags(getActiveStoredUser(currentUser)?.role);
  const authorized = isAdmin || isAccountant;

  const [tab, setTab] = useState('invoices');
  const [env, setEnv] = useState('sandbox');
  const [busy, setBusy] = useState(false);
  const [statusData, setStatusData] = useState(null);
  const [logs, setLogs] = useState([]);
  const [invoices, setInvoices] = useState([]);
  const [chainCheck, setChainCheck] = useState(null);
  const [issueForm, setIssueForm] = useState({ doc_id: '', doc_type: '388', submission_mode: 'REPORTING', buyer_vat: '', defer_submission: false });

  const loadAll = useCallback(async () => {
    if (!authorized) return;
    setBusy(true);
    try {
      const [stRes, lgRes, invRes] = await Promise.all([
        fetchZatcaOnboardingStatus(env),
        fetchZatcaGatewayLogs(40),
        fetchZatcaPhase2Invoices({}),
      ]);
      setStatusData(stRes);
      setLogs(Array.isArray(lgRes) ? lgRes : (lgRes?.logs || []));
      setInvoices(Array.isArray(invRes) ? invRes : []);
    } catch (err) {
      if (showToast) showToast(err.message || 'تعذر تحميل بيانات ZATCA', 'error');
    } finally { setBusy(false); }
  }, [authorized, env, showToast]);

  useEffect(() => { loadAll(); }, [loadAll]);

  const handleIssue = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      const payload = {
        doc_id: issueForm.doc_id.trim(), doc_type: issueForm.doc_type,
        submission_mode: issueForm.submission_mode, tax_currency: 'SAR',
        defer_submission: Boolean(issueForm.defer_submission),
      };
      if (issueForm.submission_mode === 'CLEARANCE') payload.buyer = { vat_number: issueForm.buyer_vat.trim() };
      const res = await issueZatcaPhase2(payload);
      if (showToast) showToast(`تم توقيع وإصدار الفاتورة بنجاح (ICV #${res.icv})`);
      setIssueForm((p) => ({ ...p, doc_id: '' }));
      await loadAll();
    } catch (err) {
      if (showToast) showToast(err.message || 'تعذر إصدار فاتورة ZATCA', 'error');
    } finally { setBusy(false); }
  };

  const handleVerifyChain = async () => {
    setBusy(true);
    try {
      const res = await verifyZatcaPhase2Chain();
      setChainCheck(res);
      if (showToast) showToast(`سلسلة PIH/ICV سليمة بالكامل (${res.checked_count ?? 0} فاتورة)`);
    } catch (err) {
      setChainCheck({ valid: false, error: err.message });
      if (showToast) showToast(err.message || 'تعذر فحص السلسلة', 'error');
    } finally { setBusy(false); }
  };

  const handleRetry = async () => {
    setBusy(true);
    try {
      const res = await retryPendingZatca(20);
      if (showToast) showToast(`اكتملت إعادة الإرسال (تمت معالجة ${res?.processed ?? 0} فاتورة)`);
      await loadAll();
    } catch (err) {
      if (showToast) showToast(err.message || 'تعذر إعادة إرسال المعلقات', 'error');
    } finally { setBusy(false); }
  };

  if (!authorized) {
    return <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-rose-200 text-center text-xs font-bold text-rose-600">وصول محصور بالإدارة والمحاسبة فقط.</div>;
  }

  const pendingCnt = invoices.filter((i) => String(i.zatca_status || '').toUpperCase() === 'PENDING').length;
  const invCols = [
    { key: 'icv', header: 'ICV', numeric: true },
    { key: 'doc_no', header: 'رقم المستند', mono: true },
    { key: 'doc_type', header: 'النوع', mono: true },
    { key: 'submission_mode', header: 'الوضع', mono: true },
    { key: 'zatca_status', header: 'الحالة', mono: true },
    { key: 'invoice_hash', header: 'بصمة SHA-256', mono: true, render: (r) => (r.invoice_hash ? `${String(r.invoice_hash).slice(0, 18)}...` : '') },
    { key: 'created_at', header: 'التاريخ', mono: true },
  ];

  return (
    <div className="space-y-3" dir="rtl">
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
        <KpiCard label="إجمالي فواتير السلسلة (ICV)" value={String(invoices.length)} ltr />
        <KpiCard label="فواتير معلّقة للإرسال" value={String(pendingCnt)} tone={pendingCnt > 0 ? 'amber' : 'emerald'} ltr />
        <KpiCard label="سلامة السلسلة التشفيرية" value={chainCheck ? (chainCheck.valid ? 'سليمة 100%' : 'تعارض') : 'اضغط للفحص'} tone={chainCheck?.valid ? 'emerald' : 'sky'} />
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-2">
        <div className="flex flex-wrap items-center gap-1.5">
          {SUB_TABS.map((t) => (
            <button key={t.id} type="button" onClick={() => setTab(t.id)} className={`h-8 px-3.5 rounded-full text-[11px] font-bold border transition cursor-pointer ${tab === t.id ? 'bg-rose-50 text-rose-800 border-rose-200 dark:bg-pink-950/60 dark:text-pink-200 dark:border-pink-800' : 'border-transparent text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800'}`}>
              {t.label}
            </button>
          ))}
        </div>
        <div className="flex items-center gap-1.5">
          <button type="button" disabled={busy} onClick={handleVerifyChain} className="h-8 px-3 rounded-full text-[11px] font-bold bg-emerald-50 text-emerald-700 border border-emerald-200 cursor-pointer">فحص سلسلة PIH</button>
          <button type="button" disabled={busy} onClick={handleRetry} className="h-8 px-3 rounded-full text-[11px] font-bold bg-amber-50 text-amber-800 border border-amber-200 cursor-pointer">إعادة إرسال المعلقة</button>
          <button type="button" disabled={busy} onClick={loadAll} className="h-8 px-3 rounded-full text-[11px] font-bold border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 cursor-pointer">تحديث</button>
        </div>
      </div>

      {tab === 'invoices' ? (
        <div className="space-y-2.5">
          <form onSubmit={handleIssue} className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-3 space-y-2">
            <div className="text-xs font-extrabold text-slate-800 dark:text-slate-100">إصدار وتوقيع فاتورة ZATCA المرحلة الثانية (UBL 2.1 XML + QR TLV)</div>
            <div className="grid grid-cols-2 sm:grid-cols-6 gap-2 items-end text-[11px] font-bold">
              <label className="col-span-2">معرّف الطلب / الإشعار (order_id / note_id)<input value={issueForm.doc_id} onChange={(e) => setIssueForm({ ...issueForm, doc_id: e.target.value })} placeholder="ORD-..." className={`${INP} font-mono`} required /></label>
              <label>النوع<select value={issueForm.doc_type} onChange={(e) => setIssueForm({ ...issueForm, doc_type: e.target.value })} className={INP}><option value="388">388 فاتورة</option><option value="381">381 إشعار دائن</option><option value="383">383 إشعار مدين</option></select></label>
              <label>الوضع<select value={issueForm.submission_mode} onChange={(e) => setIssueForm({ ...issueForm, submission_mode: e.target.value })} className={INP}><option value="REPORTING">REPORTING (B2C)</option><option value="CLEARANCE">CLEARANCE (B2B)</option></select></label>
              {issueForm.submission_mode === 'CLEARANCE' ? (
                <label>ضريبي المشتري<input value={issueForm.buyer_vat} onChange={(e) => setIssueForm({ ...issueForm, buyer_vat: e.target.value })} className={`${INP} font-mono`} required /></label>
              ) : (
                <label className="flex items-center gap-1.5 h-8"><input type="checkbox" checked={issueForm.defer_submission} onChange={(e) => setIssueForm({ ...issueForm, defer_submission: e.target.checked })} /><span>توقيع محلي مؤجّل</span></label>
              )}
              <button type="submit" disabled={busy} className="h-8 px-3 rounded-lg text-xs font-bold bg-rose-600 hover:bg-rose-700 text-white cursor-pointer disabled:opacity-50">توقيع وإصدار</button>
            </div>
          </form>
          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl overflow-x-auto">
            <DataTable columns={invCols} rows={invoices} rowKey="id" emptyMessage="لا توجد فواتير ZATCA موقّعة في السلسلة بعد" />
          </div>
        </div>
      ) : (
        <ZatcaOnboardingPanel env={env} setEnv={setEnv} statusData={statusData} logs={logs} busy={busy} setBusy={setBusy} onReload={loadAll} showToast={showToast} />
      )}
    </div>
  );
}

export default ZatcaWorkspace;
