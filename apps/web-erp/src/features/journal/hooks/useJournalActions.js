// useJournalActions.js — Journal entry mutations (simple, edit, delete, compound)

import { apiFetch } from '../../../services/api/apiClient.js';
import { useState, useEffect, useMemo } from 'react';
import { CurrencyService } from '../../../services/currencyService.js';
import { formatApiError } from '../../../services/api/apiCore.js';
import { buildEntryObject, buildUpdatedEntry, resolveAccLabel } from '../utils/journalUtils.js';
import { getLocalTodayIso } from '../../../config/constants.js';

function validateJournalUiFields(formData, accounts) {
  if (!formData?.debit || !formData?.credit) return { valid: false, error: 'الطرف المدين والدائن مطلوبان ⚠️' };
  if (String(formData.debit) === String(formData.credit)) return { valid: false, error: 'الطرف المدين والدائن يجب أن يكونا مختلفين ⚠️' };
  const amount = parseFloat(formData.amount) || 0;
  if (amount <= 0) return { valid: false, error: 'مبلغ القيد يجب أن يكون أكبر من الصفر ⚠️' };
  const debitAcc = (accounts || []).find((a) => String(a.code || a.acc_code || a.id) === String(formData.debit));
  const creditAcc = (accounts || []).find((a) => String(a.code || a.acc_code || a.id) === String(formData.credit));
  if (debitAcc && Number(debitAcc.is_group) === 1) return { valid: false, error: `لا يمكن الترحيل على حساب تجميعي (${debitAcc.name || debitAcc.code})` };
  if (creditAcc && Number(creditAcc.is_group) === 1) return { valid: false, error: `لا يمكن الترحيل على حساب تجميعي (${creditAcc.name || creditAcc.code})` };
  return { valid: true };
}

export function useJournalActions({ journal, setJournal, accounts, vouchers, setVouchers, showToast }) {
  const TODAY_STR_ISO = getLocalTodayIso();
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [formData, setFormData] = useState({
    entry_no: '', debit: '', credit: '', amount: '',
    currency: 'YER ﷼', exchange_rate: '', date: TODAY_STR_ISO, notes: '', ref_type: 'قيد يدوي',
  });

  const [showCompoundModal, setShowCompoundModal] = useState(false);
  const [isSubmittingCompound, setIsSubmittingCompound] = useState(false);
  const [compoundForm, setCompoundForm] = useState({
    entry_no: '', date: TODAY_STR_ISO, currency: 'YER ﷼', exchange_rate: '1.0', ref_type: 'قيد مركب', ref_id: '', general_notes: '',
  });
  const defaultLine = () => ({ id: Date.now() + Math.random(), account_code: '', link_subparty: false, party_type: 'customer', party_id: '', debit: '', credit: '', notes: '' });
  const [compoundLines, setCompoundLines] = useState([defaultLine(), defaultLine()]);

  const [editingEntry, setEditingEntry] = useState(null);
  const [isSubmittingEdit, setIsSubmittingEdit] = useState(false);
  const [isDeletingId, setIsDeletingId] = useState(null);
  const [editFormData, setEditFormData] = useState({
    id: null, entry_no: '', debit: '', credit: '', amount: '',
    currency: 'YER ﷼', exchange_rate: '1.0', date: TODAY_STR_ISO, notes: '', ref_type: 'قيد يدوي', ref_id: '',
  });

  const currencyCode = CurrencyService.normalizeCode(formData.currency);
  const compoundCurrCode = CurrencyService.normalizeCode(compoundForm.currency);
  const isBaseCurrency = currencyCode === 'YER';

  useEffect(() => { setFormData((p) => ({ ...p, exchange_rate: String(CurrencyService.getRate(currencyCode)) })); }, [formData.currency, currencyCode]);
  useEffect(() => { setCompoundForm((p) => ({ ...p, exchange_rate: String(CurrencyService.getRate(compoundCurrCode)) })); }, [compoundForm.currency, compoundCurrCode]);

  const compoundTotals = useMemo(() => {
    const totalDebit = compoundLines.reduce((s, r) => s + (parseFloat(r.debit) || 0), 0);
    const totalCredit = compoundLines.reduce((s, r) => s + (parseFloat(r.credit) || 0), 0);
    const diff = Math.abs(totalDebit - totalCredit);
    return { totalDebit, totalCredit, diff, isBalanced: diff < 0.01 && totalDebit > 0 };
  }, [compoundLines]);

  const handleAddCompoundLine = () => setCompoundLines((p) => [...p, defaultLine()]);
  const handleDuplicateCompoundLine = (idx) => {
    const next = [...compoundLines];
    next.splice(idx + 1, 0, { ...compoundLines[idx], id: Date.now() + Math.random() });
    setCompoundLines(next);
  };
  const handleDeleteCompoundLine = (idx) => {
    if (compoundLines.length <= 2) return showToast('يجب أن يحتوي القيد المركب على سطرين على الأقل ⚠️', 'warning');
    setCompoundLines((p) => p.filter((_, i) => i !== idx));
  };
  const handleCompoundLineChange = (idx, field, val) => setCompoundLines((p) => {
    const copy = [...p];
    const row = { ...copy[idx], [field]: val };
    if (field === 'debit' && val && parseFloat(val) > 0) row.credit = '';
    if (field === 'credit' && val && parseFloat(val) > 0) row.debit = '';
    copy[idx] = row;
    return copy;
  });

  const handleOpenCompoundModal = () => {
    setCompoundForm({ entry_no: `JV-CMP-${Date.now().toString().slice(-5)}`, date: TODAY_STR_ISO, currency: 'YER ﷼', exchange_rate: '1.0', ref_type: 'قيد مركب', ref_id: '', general_notes: '' });
    setCompoundLines([defaultLine(), defaultLine()]);
    setShowCompoundModal(true);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (isSubmitting) return;
    const validation = validateJournalUiFields(formData, accounts);
    if (!validation.valid) return showToast(validation.error, 'error');
    const newJ = buildEntryObject(formData, currencyCode, accounts);
    setIsSubmitting(true);
    try {
      const res = await apiFetch('/api/journal/create', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(newJ) });
      const apiData = await res.json().catch(() => ({}));
      if (!res.ok || apiData?.success === false) throw new Error(res.extractedError || apiData?.error || apiData?.message || `فشل حفظ القيد (${res.status})`);
      const savedJ = apiData?.data || apiData?.entry || {};
      const officialNo = savedJ.entry_no || newJ.entry_no;
      const officialJ = { ...newJ, ...savedJ, entry_no: officialNo, id: savedJ.id || officialNo };
      if (setJournal) setJournal((p) => [officialJ, ...(p || []).filter((j) => j.id !== newJ.id && j.entry_no !== newJ.entry_no && j.entry_no !== officialNo)]);
      showToast(`تم حفظ القيد المحاسبي (${officialNo}) بنجاح 📑`, 'success');
      setFormData({ entry_no: '', debit: '', credit: '', amount: '', currency: 'YER ﷼', exchange_rate: '1.0', date: TODAY_STR_ISO, notes: '', ref_type: 'قيد يدوي' });
    } catch (err) {
      showToast(formatApiError(err), 'error');
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleOpenEdit = (entry) => {
    if (!entry) return;
    const dCode = entry.debit_code || String(entry.debit || '').split(' - ')[0].trim();
    const cCode = entry.credit_code || String(entry.credit || '').split(' - ')[0].trim();
    const curr = CurrencyService.normalizeCode(entry.currency || 'YER');
    setEditingEntry(entry);
    setEditFormData({
      id: entry.id, entry_no: entry.entry_no || `JV-${entry.id}`, debit: dCode, credit: cCode,
      amount: String(entry.amount || ''), currency: curr === 'USD' ? 'USD $' : (curr === 'SAR' ? 'SAR ﷼' : 'YER ﷼'),
      exchange_rate: String(entry.exchange_rate || 1), date: (entry.date || entry.entry_date || TODAY_STR_ISO).split('T')[0],
      notes: entry.notes || entry.statement || '', ref_type: entry.ref_type || 'قيد يدوي', ref_id: entry.ref_id || '',
    });
  };

  const handleSaveEdit = async (e) => {
    e.preventDefault();
    const validation = validateJournalUiFields(editFormData, accounts);
    if (!validation.valid) return showToast(validation.error, 'error');
    setIsSubmittingEdit(true);
    try {
      const updatedJ = buildUpdatedEntry(editingEntry, editFormData, accounts);
      const res = await apiFetch('/api/journal/save', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(updatedJ) });
      const apiData = await res.json().catch(() => ({}));
      if (!res.ok || apiData?.success === false) throw new Error(res.extractedError || apiData?.error || 'فشل تعديل القيد');
      if (setJournal) setJournal((p) => (p || []).map((j) => (j.id === editingEntry.id || j.entry_no === editingEntry.entry_no ? updatedJ : j)));
      if (setVouchers && editFormData.ref_id) setVouchers((p) => (p || []).map((v) => (v.voucher_no === editFormData.ref_id || v.id === editFormData.ref_id ? { ...v, amount: updatedJ.amount, currency: updatedJ.currency, exchange_rate: updatedJ.exchange_rate, base_amount: updatedJ.base_amount, notes: editFormData.notes, date: editFormData.date } : v)));
      showToast('✅ تم تعديل القيد وتحديث الأستاذ بنجاح ✏️');
      setEditingEntry(null);
    } catch (err) {
      showToast(formatApiError(err), 'error');
    } finally {
      setIsSubmittingEdit(false);
    }
  };

  const handleDeleteEntry = async (entry) => {
    if (!entry || !window.confirm(`⚠️ هل أنت متأكد من إلغاء/عكس القيد رقم (${entry.entry_no || entry.id})؟`)) return;
    setIsDeletingId(entry.id);
    try {
      const res = await apiFetch('/api/journal/delete', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id: entry.id, entry_no: entry.entry_no, ref_id: entry.ref_id }) });
      const apiData = await res.json().catch(() => ({}));
      if (!res.ok || apiData?.success === false) throw new Error(res.extractedError || apiData?.error || 'فشل حذف القيد');
      if (setJournal) setJournal((p) => (p || []).filter((j) => j.id !== entry.id && j.entry_no !== entry.entry_no));
      const refNo = entry.ref_id || entry.entry_no;
      if (setVouchers && refNo) setVouchers((p) => (p || []).filter((v) => v.voucher_no !== refNo && v.id !== refNo && v.id !== entry.id));
      showToast('✅ تم تحديث حالة القيد والأستاذ بنجاح 🗑️');
    } catch (err) {
      showToast(formatApiError(err), 'error');
    } finally {
      setIsDeletingId(null);
    }
  };

  const handleSubmitCompound = async (e) => {
    if (e) e.preventDefault();
    if (!compoundTotals.isBalanced) return showToast('⚠️ القيد غير متزن! يجب أن يتساوى المدين مع الدائن تماماً.', 'error');
    if (compoundLines.find((r) => !r.account_code || ((parseFloat(r.debit) || 0) === 0 && (parseFloat(r.credit) || 0) === 0))) {
      return showToast('⚠️ يرجى التأكد من اختيار الحساب والمبلغ لجميع الأسطر.', 'error');
    }
    setIsSubmittingCompound(true);
    try {
      const entryNo = compoundForm.entry_no || `JV-CMP-${Date.now().toString().slice(-6)}`;
      const cRate = parseFloat(compoundForm.exchange_rate) || 1.0;
      const txId = `TX-CMP-${Date.now()}`;
      const debitLines = compoundLines.filter((r) => (parseFloat(r.debit) || 0) > 0);
      const creditLines = compoundLines.filter((r) => (parseFloat(r.credit) || 0) > 0);
      const generatedEntries = [];
      debitLines.forEach((d) => {
        const dAmt = parseFloat(d.debit) || 0, dLabel = resolveAccLabel(d.account_code, accounts);
        creditLines.forEach((c) => {
          const portion = (dAmt * (parseFloat(c.credit) || 0)) / compoundTotals.totalDebit;
          const cLabel = resolveAccLabel(c.account_code, accounts);
          const baseObj = CurrencyService.toBase(portion, compoundCurrCode, cRate);
          const combinedNotes = [compoundForm.general_notes, d.notes ? `(مدين: ${d.notes})` : '', c.notes ? `(دائن: ${c.notes})` : ''].filter(Boolean).join(' | ');
          generatedEntries.push({ id: Date.now() + Math.random(), transaction_id: txId, entry_no: entryNo, debit: dLabel, credit: cLabel, debit_account_id: dLabel, credit_account_id: cLabel, debit_code: d.account_code, credit_code: c.account_code, amount: portion, currency: compoundCurrCode, exchange_rate: cRate, base_amount: baseObj.base_amount, ref_type: compoundForm.ref_type || 'قيد مركب', ref_id: compoundForm.ref_id || '', date: compoundForm.date || TODAY_STR_ISO, notes: combinedNotes || 'قيد يومية مركب متعدد الأطراف', statement: combinedNotes || 'قيد يومية مركب متعدد الأطراف', status: 'posted' });
        });
      });
      const savedEntries = [];
      for (const entry of generatedEntries) {
        const res = await apiFetch('/api/journal/create', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(entry) });
        const d = await res.json().catch(() => ({}));
        if (!res.ok || d?.success === false) throw new Error(res.extractedError || d?.error || d?.message || 'فشل حفظ أحد سطور القيد المركب');
        savedEntries.push({ ...entry, ...(d.data || d.entry || {}) });
      }
      if (setJournal) setJournal((p) => [...savedEntries, ...(p || [])]);
      showToast(`تم اعتماد القيد المركب (${entryNo}) بنجاح 📑✨`);
      setShowCompoundModal(false);
    } catch (err) {
      showToast(formatApiError(err), 'error');
    } finally {
      setIsSubmittingCompound(false);
    }
  };

  return {
    formData, setFormData, currencyCode, isBaseCurrency, isSubmitting,
    showCompoundModal, setShowCompoundModal, compoundForm, setCompoundForm,
    compoundLines, setCompoundLines, compoundTotals, compoundCurrCode, isSubmittingCompound,
    editingEntry, setEditingEntry, editFormData, setEditFormData, isSubmittingEdit, isDeletingId,
    handleSubmit, handleOpenEdit, handleSaveEdit, handleDeleteEntry,
    handleOpenCompoundModal, handleAddCompoundLine, handleDuplicateCompoundLine,
    handleDeleteCompoundLine, handleCompoundLineChange, handleSubmitCompound,
  };
}

export default useJournalActions;
