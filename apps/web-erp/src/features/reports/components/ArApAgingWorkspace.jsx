import React, { useCallback, useEffect, useState } from 'react';
import AppModal from '../../../components/ui/AppModal.jsx';
import DataTable from '../../../components/ui/DataTable.jsx';
import KpiCard from '../../../components/ui/KpiCard.jsx';
import { getLocalTodayIso } from '../../../config/constants.js';
import { resolveRoleFlags } from '../../../config/rbac.js';
import {
  allocatePaymentInvoices, fetchAgingReport, fetchPaymentAllocations,
  formatFinNum, getActiveStoredUser, updatePartyCreditLimit,
} from '../../../services/api/fin1Api.js';

const INP = 'mt-1 w-full h-8 px-2.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs';

export function ArApAgingWorkspace({ dateRange = {}, vouchers = [], currentUser = null, showToast }) {
  const { isAdmin, isAccountant } = resolveRoleFlags(getActiveStoredUser(currentUser)?.role);
  const authorized = isAdmin || isAccountant;

  const [kind, setKind] = useState('AR');
  const [asOfDate, setAsOfDate] = useState(() => dateRange?.end || getLocalTodayIso());
  const [aging, setAging] = useState(null);
  const [allocs, setAllocs] = useState([]);
  const [busy, setBusy] = useState(false);
  const [editParty, setEditParty] = useState(null);
  const [creditForm, setCreditForm] = useState({ credit_limit: '', payment_terms_days: '0' });
  const [allocForm, setAllocForm] = useState({ payment_id: '', mode: 'fifo', invoice_id: '', allocated_amount: '', notes: '' });

  const loadAll = useCallback(async () => {
    if (!authorized) return;
    setBusy(true);
    try {
      const [agRes, alRes] = await Promise.all([
        fetchAgingReport(kind, asOfDate ? { as_of_date: asOfDate } : {}),
        fetchPaymentAllocations(),
      ]);
      setAging(agRes || null);
      setAllocs(Array.isArray(alRes) ? alRes : []);
    } catch (err) {
      if (showToast) showToast(err.message || 'تعذر تحميل بيانات أعمار الذمم', 'error');
    } finally { setBusy(false); }
  }, [authorized, kind, asOfDate, showToast]);

  useEffect(() => { loadAll(); }, [loadAll]);

  const openCreditModal = (row) => {
    setEditParty(row);
    setCreditForm({
      credit_limit: row.credit_limit != null ? String(row.credit_limit) : '',
      payment_terms_days: String(row.payment_terms_days || 0),
    });
  };

  const handleSaveCredit = async (e) => {
    e.preventDefault();
    if (!editParty) return;
    setBusy(true);
    try {
      await updatePartyCreditLimit(kind === 'AP' ? 'supplier' : 'customer', editParty.party_id, {
        credit_limit: creditForm.credit_limit === '' ? null : creditForm.credit_limit,
        payment_terms_days: Number(creditForm.payment_terms_days || 0),
      });
      if (showToast) showToast('تم تحديث حد الائتمان وشروط السداد بنجاح');
      setEditParty(null);
      await loadAll();
    } catch (err) {
      if (showToast) showToast(err.message || 'تعذر حفظ حد الائتمان', 'error');
    } finally { setBusy(false); }
  };

  const handleAllocate = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      const payload = { payment_id: allocForm.payment_id, mode: allocForm.mode, notes: allocForm.notes };
      if (allocForm.mode === 'manual') {
        payload.allocations = [{ invoice_id: allocForm.invoice_id, allocated_amount: Number(allocForm.allocated_amount || 0) }];
      }
      await allocatePaymentInvoices(payload);
      if (showToast) showToast('تم توزيع الدفعة على الفواتير بنجاح');
      setAllocForm((p) => ({ ...p, invoice_id: '', allocated_amount: '', notes: '' }));
      await loadAll();
    } catch (err) {
      if (showToast) showToast(err.message || 'تعذر توزيع الدفعة', 'error');
    } finally { setBusy(false); }
  };

  if (!authorized) {
    return <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-rose-200 text-center text-xs font-bold text-rose-600">وصول محصور بالإدارة والمحاسبة فقط.</div>;
  }

  const curr = aging?.currency || 'YER';
  const buckets = aging?.buckets || {};
  const agingCols = [
    { key: 'party_name', header: kind === 'AR' ? 'العميل' : 'المورد', render: (r) => <div><div className="font-bold">{r.party_name}</div><div className="font-mono text-[10px] text-slate-400">{r.party_id}</div></div> },
    { key: 'credit_limit', header: 'حد الائتمان', numeric: true, render: (r) => (r.credit_limit != null ? formatFinNum(r.credit_limit) : 'مفتوح') },
    { key: 'payment_terms_days', header: 'الشروط (يوم)', align: 'center', mono: true },
    { key: 'current', header: 'حالي', numeric: true, render: (r) => formatFinNum(r.current) },
    { key: '1_30', header: '1-30', numeric: true, render: (r) => formatFinNum(r['1_30']) },
    { key: '31_60', header: '31-60', numeric: true, render: (r) => formatFinNum(r['31_60']) },
    { key: '61_90', header: '61-90', numeric: true, render: (r) => formatFinNum(r['61_90']) },
    { key: '90_plus', header: '+90', numeric: true, render: (r) => formatFinNum(r['90_plus']) },
    { key: 'unallocated_credits', header: 'غير مخصص', numeric: true, render: (r) => formatFinNum(r.unallocated_credits) },
    { key: 'net_balance', header: 'الصافي', numeric: true, cellClassName: 'font-extrabold', render: (r) => `${formatFinNum(r.net_balance)} ${curr}` },
    {
      key: 'act', header: 'ائتمان',
      render: (r) => <button type="button" onClick={() => openCreditModal(r)} className="h-6 px-2.5 rounded-full text-[10px] font-bold border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 cursor-pointer">ضبط</button>,
    },
  ];
  const allocCols = [
    { key: 'payment_id', header: 'السند', mono: true },
    { key: 'invoice_type', header: 'النوع', mono: true },
    { key: 'invoice_id', header: 'الفاتورة / الطلب', mono: true },
    { key: 'allocated_amount', header: 'المبلغ المخصص', numeric: true, render: (r) => formatFinNum(r.allocated_amount) },
    { key: 'allocated_base_amount', header: `بالعملة الأساسية (${curr})`, numeric: true, render: (r) => formatFinNum(r.allocated_base_amount) },
    { key: 'notes', header: 'ملاحظات', render: (r) => r.notes || '' },
  ];

  return (
    <div className="space-y-3 animate-fadeIn" dir="rtl">
      <div className="bg-white dark:bg-[#111C38] border border-slate-200 dark:border-slate-800 rounded-2xl p-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-1.5">
          {[{ id: 'AR', label: 'أعمار ذمم العملاء (AR)' }, { id: 'AP', label: 'أعمار ذمم الموردين (AP)' }].map((t) => (
            <button key={t.id} type="button" onClick={() => setKind(t.id)} className={`h-8 px-3 rounded-full text-xs font-bold border cursor-pointer ${kind === t.id ? 'bg-rose-600 text-white border-rose-600' : 'bg-white dark:bg-slate-900 border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-200'}`}>{t.label}</button>
          ))}
        </div>
        <div className="flex items-center gap-2">
          <label className="text-[11px] font-bold text-slate-600 dark:text-slate-300">كما في تاريخ:</label>
          <input type="date" dir="ltr" value={asOfDate} onChange={(e) => setAsOfDate(e.target.value)} className="h-8 px-2.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs font-mono" />
          <button type="button" disabled={busy} onClick={loadAll} className="h-8 px-3 rounded-full text-[11px] font-bold border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 cursor-pointer">{busy ? 'تحميل...' : 'تحديث'}</button>
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5">
        <KpiCard label="صافي الذمم الفرعية" value={formatFinNum(aging?.net_subledger_balance || 0)} unit={curr} ltr />
        <KpiCard label={`رصيد الأستاذ (${aging?.gl_account_id || ''})`} value={formatFinNum(aging?.gl_balance || 0)} unit={curr} tone="sky" ltr />
        <KpiCard label="دفعات غير مخصصة" value={formatFinNum(aging?.unallocated_credits || 0)} unit={curr} tone="amber" ltr />
        <KpiCard label="مطابقة الأستاذ العام" value={aging?.is_reconciled !== false ? 'مطابق 0.00' : `فارق ${formatFinNum(aging?.gl_diff || 0)}`} tone={aging?.is_reconciled !== false ? 'emerald' : 'rose'} ltr />
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-5 gap-2 text-center text-[11px]">
        {[['حالي', buckets.Current], ['1-30 يوم', buckets['1-30']], ['31-60 يوم', buckets['31-60']], ['61-90 يوم', buckets['61-90']], ['+90 يوم', buckets['90+']]].map(([lbl, val]) => (
          <div key={lbl} className="bg-white dark:bg-[#111C38] border border-slate-200 dark:border-slate-800 rounded-xl p-2">
            <div className="text-slate-500 text-[10px] font-bold">{lbl}</div>
            <div dir="ltr" className="font-mono font-extrabold text-slate-900 dark:text-white mt-0.5">{formatFinNum(val || 0)}</div>
          </div>
        ))}
      </div>

      <div className="bg-white dark:bg-[#111C38] border border-slate-200 dark:border-slate-800 rounded-2xl p-3 overflow-x-auto">
        <DataTable columns={agingCols} rows={aging?.rows || []} rowKey="party_id" emptyMessage="لا توجد أرصدة ذمم مفتوحة حتى هذا التاريخ" />
      </div>

      <div className="bg-white dark:bg-[#111C38] border border-slate-200 dark:border-slate-800 rounded-2xl p-3 space-y-2.5">
        <div className="text-xs font-extrabold text-slate-900 dark:text-white">تخصيص سند قبض / صرف على الفواتير (FIFO أو يدوي)</div>
        <form onSubmit={handleAllocate} className="grid grid-cols-2 sm:grid-cols-6 gap-2 items-end text-[11px] font-bold">
          <label className="col-span-2">معرّف / رقم السند
            <input list="fin1-vouchers-list" value={allocForm.payment_id} onChange={(e) => setAllocForm({ ...allocForm, payment_id: e.target.value })} placeholder="PAY-... أو اختر سنداً" className={`${INP} font-mono`} required />
            <datalist id="fin1-vouchers-list">
              {(vouchers || []).slice(0, 100).map((v) => <option key={v.id || v.payment_no} value={v.id || v.payment_no}>{v.payment_no || v.id}  {v.party || v.party_name || ''}</option>)}
            </datalist>
          </label>
          <label>الأسلوب
            <select value={allocForm.mode} onChange={(e) => setAllocForm({ ...allocForm, mode: e.target.value })} className={INP}>
              <option value="fifo">تلقائي (الأقدم أولاً FIFO)</option>
              <option value="manual">يدوي لفاتورة محددة</option>
            </select>
          </label>
          {allocForm.mode === 'manual' && (
            <>
              <label>رقم الفاتورة / الطلب<input value={allocForm.invoice_id} onChange={(e) => setAllocForm({ ...allocForm, invoice_id: e.target.value })} className={`${INP} font-mono`} required /></label>
              <label>المبلغ<input type="number" step="0.01" min="0.01" value={allocForm.allocated_amount} onChange={(e) => setAllocForm({ ...allocForm, allocated_amount: e.target.value })} className={`${INP} font-mono`} required /></label>
            </>
          )}
          <label className={allocForm.mode === 'fifo' ? 'col-span-2' : ''}>ملاحظات<input value={allocForm.notes} onChange={(e) => setAllocForm({ ...allocForm, notes: e.target.value })} className={INP} /></label>
          <button type="submit" disabled={busy} className="h-8 px-3 rounded-lg text-xs font-bold bg-rose-600 hover:bg-rose-700 text-white cursor-pointer disabled:opacity-50">تنفيذ التخصيص</button>
        </form>
        <div className="overflow-x-auto">
          <DataTable columns={allocCols} rows={allocs} rowKey={(r, i) => r.id || `${r.payment_id}-${r.invoice_id}-${i}`} emptyMessage="لا توجد تخصيصات دفعات مسجلة بعد" />
        </div>
      </div>

      <AppModal isOpen={Boolean(editParty)} onClose={() => setEditParty(null)} variant="portal" size="md" hideHeader>
        <div className="px-5 py-3 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
          <h3 className="text-xs font-extrabold">ضبط حد الائتمان  {editParty?.party_name}</h3>
          <button type="button" onClick={() => setEditParty(null)} className="w-7 h-7 rounded-full border border-slate-200 dark:border-slate-700 text-xs cursor-pointer"></button>
        </div>
        <form onSubmit={handleSaveCredit} className="p-4 space-y-3 text-xs font-bold" dir="rtl">
          <label className="block">الحد الائتماني الأقصى ({curr})  اتركه فارغاً لحد مفتوح
            <input type="number" step="0.01" min="0" dir="ltr" value={creditForm.credit_limit} onChange={(e) => setCreditForm({ ...creditForm, credit_limit: e.target.value })} className={`${INP} font-mono`} />
          </label>
          <label className="block">مهلة السداد (بالأيام)
            <input type="number" min="0" dir="ltr" value={creditForm.payment_terms_days} onChange={(e) => setCreditForm({ ...creditForm, payment_terms_days: e.target.value })} className={`${INP} font-mono`} />
          </label>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setEditParty(null)} className="h-8 px-4 rounded-full border border-slate-200 dark:border-slate-700 cursor-pointer">إلغاء</button>
            <button type="submit" disabled={busy} className="h-8 px-5 rounded-full bg-rose-600 text-white cursor-pointer disabled:opacity-50">حفظ الإعدادات</button>
          </div>
        </form>
      </AppModal>
    </div>
  );
}

export default ArApAgingWorkspace;
