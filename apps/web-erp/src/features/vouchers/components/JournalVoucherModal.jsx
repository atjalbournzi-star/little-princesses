import { apiFetch } from '../../../services/api/apiClient.js';
import React, { useState, useEffect, useMemo } from 'react';
import DataTable from '../../../components/ui/DataTable.jsx';
import AppModal from '../../../components/ui/AppModal.jsx';
import { getLocalTodayIso } from '../../../config/constants.js';
import { getNextSequenceNumber, previewNextSequenceNumber } from '../../../services/api/apiCore.js';
import { CurrencyService } from '../../../services/currencyService.js';
import { useLocalDraft, DB_FIELD_MAX_LENGTHS } from '../../../hooks/useLocalDraft.js';

export function JournalVoucherModal({
  isOpen, onClose, accounts = [], customers = [], purchases = [],
  employees = [], setJournal, setAccounts, showToast
}) {
  const [form, setForm] = useState({
    entry_no: '',
    date: getLocalTodayIso(),
    currency: 'YER ', exchange_rate: '1.0', ref_type: 'قيد مركب', general_notes: ''
  });

  const debitAccDefault = useMemo(() => {
    const list = (accounts || []).filter((a) => !a.is_group);
    const found = list.find((a) => a.type === 'أصول' || a.nature === 'debit' || (a.name || '').includes('صندوق') || (a.name || '').includes('نقد'));
    return found ? String(found.code || found.acc_code) : (list[0] ? String(list[0].code || list[0].acc_code) : '');
  }, [accounts]);

  const creditAccDefault = useMemo(() => {
    const list = (accounts || []).filter((a) => !a.is_group);
    const found = list.find((a) => String(a.code || a.acc_code) !== debitAccDefault && (a.type === 'خصوم' || a.type === 'إيرادات' || a.nature === 'credit'));
    return found ? String(found.code || found.acc_code) : (list.find((a) => String(a.code || a.acc_code) !== debitAccDefault)?.code || '');
  }, [accounts, debitAccDefault]);

  const [lines, setLines] = useState([
    { id: 1, account_code: '', link_subparty: false, party_type: 'customer', party_id: '', debit: '', credit: '', notes: '' },
    { id: 2, account_code: '', link_subparty: false, party_type: 'supplier', party_id: '', debit: '', credit: '', notes: '' }
  ]);
  const lineCounter = React.useRef(3);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const { loadDraft, clearDraft } = useLocalDraft('journal_voucher_new', { form, lines }, { enabled: isOpen, isDirty: Boolean(form.general_notes || lines.some((l) => l.debit || l.credit)) });
  useEffect(() => {
    if (!isOpen) return;
    const d = loadDraft();
    if (d?.form && Array.isArray(d?.lines) && d.lines.length >= 2) {
      setForm((prev) => ({ ...prev, ...d.form, entry_no: prev.entry_no || d.form.entry_no || '' }));
      setLines(d.lines);
    }
  }, [isOpen, loadDraft]);

  useEffect(() => {
    if (!isOpen) return;
    const getSeq = previewNextSequenceNumber || getNextSequenceNumber;
    if (!form.entry_no && getSeq) getSeq('JV').then((seq) => { if (seq) setForm((prev) => ({ ...prev, entry_no: seq })); });
    if (accounts && accounts.length > 0) {
      setLines((prev) => prev.map((l, idx) => (!l.account_code ? { ...l, account_code: idx === 0 ? debitAccDefault : creditAccDefault } : l)));
    }
  }, [isOpen, accounts, debitAccDefault, creditAccDefault]);

  const currCode = CurrencyService ? CurrencyService.normalizeCode(form.currency) : 'YER';
  useEffect(() => {
    if (CurrencyService) setForm((prev) => ({ ...prev, exchange_rate: String(CurrencyService.getRate(currCode)) }));
  }, [form.currency, currCode]);

  const totals = useMemo(() => {
    let totalDebit = 0, totalCredit = 0;
    lines.forEach((l) => { totalDebit += parseFloat(l.debit) || 0; totalCredit += parseFloat(l.credit) || 0; });
    const diff = Math.abs(totalDebit - totalCredit);
    return { totalDebit, totalCredit, diff, isBalanced: diff < 0.01 && totalDebit > 0 };
  }, [lines]);

  const handleAddLine = () => setLines((prev) => [...prev, { id: lineCounter.current++, account_code: '', link_subparty: false, party_type: 'customer', party_id: '', debit: '', credit: '', notes: '' }]);
  const handleDuplicateLine = (idx) => { const next = [...lines]; next.splice(idx + 1, 0, { ...lines[idx], id: lineCounter.current++ }); setLines(next); };
  const handleDeleteLine = (idx) => (lines.length <= 2 ? showToast?.('يجب أن يحتوي القيد المركب على سطرين على الأقل', 'warning') : setLines((prev) => prev.filter((_, i) => i !== idx)));
  const handleLineChange = (idx, field, val) => setLines((prev) => prev.map((l, i) => (i === idx ? (field === 'debit' && val ? { ...l, debit: val, credit: '' } : (field === 'credit' && val ? { ...l, credit: val, debit: '' } : { ...l, [field]: val })) : l)));

  const handleSubmit = async (e) => {
    e?.preventDefault();
    if (totals.totalDebit <= 0 || Math.abs(totals.totalDebit - totals.totalCredit) >= 0.0001) return showToast?.('القيد غير متوازن! يجب أن يتساوى المدين مع الدائن', 'error');
    const activeLines = lines.filter((l) => (parseFloat(l.debit) || 0) > 0 || (parseFloat(l.credit) || 0) > 0);
    if (activeLines.length < 2) return showToast?.('يجب أن يحتوي القيد المركب على سطرين على الأقل', 'error');
    if (activeLines.some((l) => !l.account_code || (parseFloat(l.debit) || 0) < 0 || (parseFloat(l.credit) || 0) < 0)) return showToast?.('يرجى تحديد حساب صالح ومبلغ موجب لكل سطر', 'error');
    setIsSubmitting(true);
    try {
      const rate = parseFloat(form.exchange_rate) || 1.0;
      const payloadLines = activeLines.map((l) => {
        const dAmt = parseFloat(l.debit) || 0, cAmt = parseFloat(l.credit) || 0;
        const subPartyNote = l.party_id ? ` [الجهة: ${l.party_id}]` : '';
        return { account_id: l.account_code, account_code: l.account_code, debit: dAmt, credit: cAmt, debit_base: dAmt * rate, credit_base: cAmt * rate, line_description: `${form.general_notes ? form.general_notes + ' | ' : ''}${l.notes || (dAmt > 0 ? 'طرف مدين' : 'طرف دائن')}${subPartyNote}` };
      });
      const res = await apiFetch('/api/journal/create', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ date: form.date, currency: currCode, exchange_rate: rate, ref_type: form.ref_type || 'قيد مركب', description: form.general_notes || 'قيد يومية مركب متوازن', notes: form.general_notes || '', amount: totals.totalDebit, base_amount: totals.totalDebit * rate, lines: payloadLines })
      });
      const resData = await res.json().catch(() => ({}));
      if (!res.ok || resData.success === false) { showToast?.(resData.error || resData.message || 'تعذر ترحيل القيد المركب', 'error'); return; }
      const savedEntry = resData.data || {};
      if (setJournal && savedEntry.id) setJournal((prev) => [{ ...savedEntry, date: savedEntry.entry_date || form.date, lines: payloadLines }, ...(prev || []).filter((j) => j.id !== savedEntry.id)]);
      if (typeof setAccounts === 'function') apiFetch('/api/accounts/list').then((r) => r.json()).then((d) => { if (d?.success && Array.isArray(d.data)) setAccounts(d.data); }).catch(() => {});
      showToast?.(`تم ترحيل واعتماد القيد المركب (${savedEntry.entry_no || savedEntry.id || form.entry_no}) بنجاح`);
      clearDraft();
      onClose();
    } catch (err) { showToast?.(err?.message || 'حدث خطأ أثناء اعتماد القيد المركب', 'error'); }
    finally { setIsSubmitting(false); }
  };

  const suppliers = useMemo(() => [...new Set((purchases || []).map((p) => p.supplier || p.vendor_name).filter(Boolean))], [purchases]);
  if (!isOpen) return null;
  const inp = 'w-full h-8 px-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-[#0F172A] text-slate-900 dark:text-white text-xs outline-none';
  return (
    <AppModal isOpen={isOpen} onClose={onClose} portal zIndexClass="z-[9999]" variant="portal" size="4xl" hideHeader backdropClassName="animate-fadeIn" panelClassName="text-slate-900 dark:text-white dark:border-slate-700 max-h-[90vh] flex flex-col">
        <div className="lp-crm-portal-header px-5 py-3.5 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between shrink-0">
          <div className="flex items-center gap-2.5">
            <span className="lp-mini-medallion w-8 h-8 rounded-full flex items-center justify-center shrink-0">
              <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" /></svg>
            </span>
            <div>
              <h3 className="text-sm font-extrabold text-slate-900 dark:text-white">محرر قيد اليومية المركب</h3>
              <p className="text-[11px] text-slate-500 dark:text-slate-400">إنشاء قيد محاسبي مركب مع التحقق الفوري من التوازن</p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <button type="button" onClick={handleAddLine} className="lp-crm-btn-secondary no-lift h-8 px-3.5 rounded-full border border-slate-200 dark:border-slate-700 text-xs font-bold cursor-pointer">+ إضافة سطر</button>
            <button type="button" onClick={onClose} className="lp-crm-btn-secondary no-lift w-7 h-7 rounded-full border border-slate-200 dark:border-slate-700 flex items-center justify-center cursor-pointer text-xs">✕</button>
          </div>
        </div>

        <div className="p-3.5 bg-slate-50/70 dark:bg-[#0B132B]/70 border-b border-slate-200 dark:border-slate-800 grid grid-cols-2 sm:grid-cols-4 gap-2.5 text-xs shrink-0">
          <div><label className="block text-[11px] font-bold text-slate-600 dark:text-slate-300 mb-1">رقم القيد</label><input type="text" maxLength={DB_FIELD_MAX_LENGTHS.entry_no} value={form.entry_no} onChange={(e) => setForm({ ...form, entry_no: e.target.value })} className={`${inp} font-mono text-left`} dir="ltr" /></div>
          <div><label className="block text-[11px] font-bold text-slate-600 dark:text-slate-300 mb-1">تاريخ القيد</label><input type="date" value={form.date} onChange={(e) => setForm({ ...form, date: e.target.value })} className={`${inp} font-mono text-left`} dir="ltr" /></div>
          <div><label className="block text-[11px] font-bold text-slate-600 dark:text-slate-300 mb-1">العملة</label><select value={form.currency} onChange={(e) => setForm({ ...form, currency: e.target.value })} className={inp}>{['YER ', 'SAR ', 'USD $'].map((c) => <option key={c} value={c}>{c}</option>)}</select></div>
          <div><label className="block text-[11px] font-bold text-slate-600 dark:text-slate-300 mb-1">سعر الصرف</label><input type="number" step="any" value={form.exchange_rate} onChange={(e) => setForm({ ...form, exchange_rate: e.target.value })} className={`${inp} font-mono font-bold text-left`} dir="ltr" /></div>
        </div>

        <div className="p-4 overflow-y-auto overflow-x-auto flex-1 custom-scrollbar">
          <DataTable
            variant="financial"
            wrapperClassName="rounded-2xl border border-slate-200 dark:border-slate-800 overflow-hidden"
            tableClassName="text-xs"
            theadRowClassName="bg-slate-50 dark:bg-[#0F172A] text-slate-700 dark:text-slate-300 font-bold border-b border-slate-200 dark:border-slate-800"
            thClassName="p-2.5"
            tbodyClassName="divide-y divide-slate-200/70 dark:divide-slate-800 bg-white dark:bg-[#111C38]"
            columns={[
              { key: 'account', header: "الحساب في الدليل", headerClassName: 'w-[36%]' },
              { key: 'party', header: "الجهة الفرعية", headerClassName: 'w-[22%]' },
              { key: 'debit', header: "المدين", headerClassName: 'w-[15%] text-center' },
              { key: 'credit', header: "الدائن", headerClassName: 'w-[15%] text-center' },
              { key: 'actions', header: "إجراءات", headerClassName: 'w-[12%] text-center' },
            ]}
            rows={lines}
            rowKey="id"
            renderRow={(l, idx) => (
              <tr key={l.id} className="hover:bg-fuchsia-50/30 dark:hover:bg-slate-800/40">
                    <td className="p-2"><select value={l.account_code} onChange={(e) => handleLineChange(idx, 'account_code', e.target.value)} className={inp}><option value="">-- اختر حساباً --</option>{(accounts || []).filter((a) => !a.is_group).map((a) => <option key={a.code || a.id} value={a.code || a.acc_code}>{a.code || a.acc_code} - {a.name || a.account_name}</option>)}</select></td>
                    <td className="p-2"><select value={l.party_id} onChange={(e) => handleLineChange(idx, 'party_id', e.target.value)} className={inp}><option value="">-- اختياري --</option><optgroup label="عملاء">{(customers || []).map((c) => <option key={c.id || c.name} value={c.name}>{c.name}</option>)}</optgroup><optgroup label="موردون">{suppliers.map((s) => <option key={s} value={s}>{s}</option>)}</optgroup><optgroup label="موظفون">{(employees || []).map((emp) => <option key={emp.id || emp.name} value={emp.name}>{emp.name}</option>)}</optgroup></select></td>
                    <td className="p-2"><input type="number" step="any" placeholder="0" value={l.debit} onChange={(e) => handleLineChange(idx, 'debit', e.target.value)} dir="ltr" className={`${inp} text-sky-700 dark:text-sky-400 font-mono font-bold text-center`} /></td>
                    <td className="p-2"><input type="number" step="any" placeholder="0" value={l.credit} onChange={(e) => handleLineChange(idx, 'credit', e.target.value)} dir="ltr" className={`${inp} text-amber-700 dark:text-amber-400 font-mono font-bold text-center`} /></td>
                    <td className="p-2 text-center"><div className="flex items-center justify-center gap-1"><button type="button" onClick={() => handleDuplicateLine(idx)} title="تكرار" className="w-6 h-6 rounded-full bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 font-bold cursor-pointer">+</button><button type="button" onClick={() => handleDeleteLine(idx)} title="حذف" className="w-6 h-6 rounded-full bg-rose-50 dark:bg-rose-950/40 text-rose-600 dark:text-rose-400 font-bold cursor-pointer">✕</button></div></td>
                  </tr>
            )}
          />
        </div>

        <div className="lp-crm-portal-footer px-5 py-3 border-t border-slate-200 dark:border-slate-800 flex flex-col sm:flex-row items-center justify-between gap-3 text-xs shrink-0">
          <div className="flex gap-4 items-center flex-wrap">
            <span>المدين: <b className="text-sky-700 dark:text-sky-400 font-mono" dir="ltr">{totals.totalDebit.toLocaleString('en-US')} {currCode}</b></span>
            <span>الدائن: <b className="text-amber-700 dark:text-amber-400 font-mono" dir="ltr">{totals.totalCredit.toLocaleString('en-US')} {currCode}</b></span>
            <span className={`px-2.5 py-0.5 rounded-full font-bold border ${totals.isBalanced ? 'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-500/20 dark:text-emerald-400 dark:border-emerald-800' : 'bg-rose-50 text-rose-700 border-rose-200 dark:bg-rose-500/20 dark:text-rose-400 dark:border-rose-800'}`}>{totals.isBalanced ? 'متزن 100%' : `الفرق: ${totals.diff.toLocaleString('en-US')}`}</span>
          </div>
          <div className="flex gap-2">
            <button type="button" onClick={onClose} className="lp-crm-btn-secondary no-lift h-9 px-5 rounded-full border border-slate-200 dark:border-slate-700 font-bold cursor-pointer">إلغاء</button>
            <button type="button" onClick={handleSubmit} disabled={!totals.isBalanced || isSubmitting} className="lp-brand-cta no-lift h-9 px-6 rounded-full font-bold disabled:opacity-40 cursor-pointer">{isSubmitting ? 'جاري الاعتماد...' : 'اعتماد وترحيل القيد'}</button>
          </div>
        </div>
    </AppModal>
  );
}
export default JournalVoucherModal;
