import { apiFetch } from '../../../services/api/apiClient.js';
import React, { useState, useCallback } from 'react';
import { getLocalTodayIso } from '../../../config/constants.js';
import { expenseAccountUtils } from '../utils/expenseAccountUtils.js';
import { POS } from '../../orders/components/POS.jsx';
import { expenseAPI } from '../../../services/api/accountingApi.js';
import { formatApiError } from '../../../services/api/apiCore.js';
import { CurrencyService } from '../../../services/currencyService.js';

export function derivePaymentMethod(acc) {
  const s = String(acc || '').toLowerCase();
  if (s.includes('101') || s.includes('صندوق') || s.includes('كاش') || s.includes('نقد')) return 'نقد (كاش)';
  if (s.includes('103') || s.includes('111') || s.includes('112') || s.includes('بنك') || s.includes('كريمي') || s.includes('حوالة')) return 'حوالة بنكية';
  if (s.includes('pos') || s.includes('شبكة')) return 'شبكة POS';
  if (s.includes('شيك')) return 'بنك / شيك';
  return 'نقد (كاش)';
}

export function useExpenseActions({ accounts = [], setAccounts, setExpenses, setVouchers, setJournal, showToast, onExpenseSaved }) {
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [approvingId, setApprovingId] = useState(null);
  const [showQuickAddCat, setShowQuickAddCat] = useState(false);
  const [newCatName, setNewCatName] = useState('');
  const [newCatCode, setNewCatCode] = useState('');
  const [printVoucher, setPrintVoucher] = useState(null);

  const [formData, setFormData] = useState({
    exp_category: '', cost_center: '', cost_center_id: '',
    beneficiary: '', reference_no: '', subtotal_amount: '', discount_amount: '', tax_amount: '', net_amount: '', amount: '',
    currency: CurrencyService.BASE_CURRENCY, pay_method: 'نقد (كاش)', source_acc: '',
    date: getLocalTodayIso(),
    notes: '', attachment_url: '', attachment_name: '', status: 'posted'
  });

  const handleQuickAddCategory = async (e) => {
    if (e) e.preventDefault();
    if (!newCatName.trim()) return showToast('يرجى كتابة اسم بند المصروف ⚠️', 'error');
    const utils = expenseAccountUtils;
    const newAcc = utils && utils.buildNewCategoryAccount
      ? utils.buildNewCategoryAccount(newCatName, newCatCode, accounts)
      : { code: '608', account_code: '608', name: newCatName.trim(), account_name: newCatName.trim(), account_type: 'مصروفات', current_balance: 0.0 };
    const fullLabel = `${newAcc.code} - ${newAcc.name}`;
    try {
      const resp = await apiFetch('/api/accounts/save', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(newAcc) });
      const resData = await resp.json().catch(() => ({}));
      if (!resp.ok || resData?.success === false) {
        throw new Error(resp.extractedError || resData?.error || resData?.message || 'تعذر حفظ بند المصروف في الخادم');
      }
      if (typeof setAccounts === 'function') setAccounts(prev => [...(prev || []), resData?.data || newAcc]);
      setFormData(prev => ({ ...prev, exp_category: fullLabel }));
      setShowQuickAddCat(false); setNewCatName(''); setNewCatCode('');
      showToast(`تمت إضافة بند المصروف (${fullLabel}) بنجاح`, 'success');
    } catch (err) {
      showToast(formatApiError ? formatApiError(err) : (err?.message || 'تعذر حفظ بند المصروف، يرجى إعادة المحاولة'), 'error');
    }
  };

  const handleSubmit = async (e, forcedStatus = null) => {
    if (e && e.preventDefault) e.preventDefault();
    if (isSubmitting) return false;
    const subtotal = parseFloat(formData.subtotal_amount || formData.amount || 0);
    const discount = parseFloat(formData.discount_amount || 0);
    const tax = parseFloat(formData.tax_amount || 0);
    const net = Math.max(0, subtotal - discount + tax);
    const finalAmount = net > 0 ? net : subtotal;
    if (finalAmount <= 0) { showToast('يرجى إدخال مبلغ صحيح أكبر من الصفر ⚠️', 'error'); return false; }

    const targetStatus = forcedStatus || formData.status || 'posted';
    setIsSubmitting(true);
    const utils = expenseAccountUtils;
    const subData = { ...formData, subtotal_amount: subtotal, discount_amount: discount, tax_amount: tax, net_amount: finalAmount, amount: finalAmount, status: targetStatus, pay_method: formData.pay_method || derivePaymentMethod(formData.source_acc) };
    const payloads = utils && utils.prepareExpensePayloads ? utils.prepareExpensePayloads(subData, accounts) : { newE: { id: `EXP-${Date.now()}`, expense_no: `EXP-${Date.now()}`, amount: finalAmount, status: targetStatus }, newVoucher: {}, newJEntry: {}, sourceCode: '', expCode: '', baseAmount: finalAmount };
    const { newE, newVoucher, newJEntry, sourceCode, expCode, baseAmount } = payloads;
    newE.subtotal_amount = subtotal; newE.discount_amount = discount; newE.tax_amount = tax; newE.net_amount = finalAmount; newE.status = targetStatus;
    subData.id = newE.id; subData.expense_no = newE.expense_no;

    try {
      let resData = null;
      if (expenseAPI && expenseAPI.createExpense) {
        resData = await expenseAPI.createExpense(subData);
      } else {
        const res = await apiFetch('/api/finance/expenses', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(subData) });
        resData = await res.json().catch(() => ({}));
        if (!res.ok) throw new Error(res.extractedError || resData?.error || resData?.message || `خطأ (${res.status})`);
      }
      if (resData && resData.success === false) {
        throw new Error(resData.error || resData.message || 'تعذر حفظ المصروف');
      }
      const savedExp = (resData && (resData.data || resData.expense)) || {};
      const officialExpNo = savedExp.expense_no || newE.expense_no;
      const officialExp = { ...newE, ...savedExp, expense_no: officialExpNo, id: savedExp.id || officialExpNo };
      if (setExpenses) setExpenses(prev => [officialExp, ...(prev || []).filter(item => item.id !== newE.id && item.expense_no !== newE.expense_no && item.expense_no !== officialExpNo)]);
      if (targetStatus === 'posted') {
        if (setVouchers && newVoucher.v_no) setVouchers(prev => [{ ...newVoucher, v_no: officialExpNo, voucher_no: officialExpNo }, ...(prev || [])]);
        if (setJournal && newJEntry.entry_no) setJournal(prev => [{ ...newJEntry, ref_id: officialExpNo, entry_no: `AUTO-VCH-${officialExpNo}` }, ...(prev || [])]);
        if (typeof setAccounts === 'function' && utils && utils.updateAccountsForExpense) {
          setAccounts(prev => utils.updateAccountsForExpense(prev, sourceCode, expCode, baseAmount));
        }
      }
      showToast(targetStatus === 'draft' ? `تم حفظ المصروف (${officialExpNo}) كمسودة بنجاح 📝` : `تم حفظ المصروف (${officialExpNo}) وترحيل السند المالي والقيد اليومي بنجاح 💸`, 'success');
      setFormData(prev => ({ ...prev, amount: '', subtotal_amount: '', discount_amount: '', tax_amount: '', net_amount: '', beneficiary: '', reference_no: '', notes: '', attachment_url: '', attachment_name: '', date: getLocalTodayIso() }));
      if (typeof onExpenseSaved === 'function') onExpenseSaved();
      return true;
    } catch (err) {
      const msg = formatApiError ? formatApiError(err) : 'تعذّر الاتصال بالخادم حالياً، بياناتك ما زالت محفوظة في النموذج — يرجى إعادة المحاولة';
      showToast(msg, 'error');
      return false;
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleApproveExpense = async (eItem) => {
    const targetId = eItem.id || eItem.expense_no;
    if (approvingId) return;
    setApprovingId(targetId);
    const utils = expenseAccountUtils;
    const built = utils && utils.buildVoucherAndJournalFromExistingExpense ? utils.buildVoucherAndJournalFromExistingExpense(eItem, accounts) : null;
    try {
      let sRes = null;
      if (expenseAPI && expenseAPI.approveExpense) {
        sRes = await expenseAPI.approveExpense({ id: targetId, ...eItem });
      } else {
        const res = await apiFetch('/api/finance/expenses/approve', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id: targetId, ...eItem }) });
        sRes = await res.json().catch(() => ({}));
        if (!res.ok) throw new Error(res.extractedError || sRes?.error || sRes?.message || `خطأ (${res.status})`);
      }
      if (sRes && sRes.success === false) {
        throw new Error(sRes.error || sRes.message || 'تعذر اعتماد المصروف');
      }
      const finalV = (sRes && sRes.voucher) ? sRes.voucher : (built ? built.voucher : null);
      const finalJ = (sRes && sRes.journal_entry) ? sRes.journal_entry : (built ? built.journal : null);

      if (setExpenses) setExpenses(prev => (prev || []).map(e => (e.id === targetId || e.expense_no === targetId) ? { ...e, status: 'posted', approved_at: new Date().toISOString() } : e));
      if (setVouchers && finalV) setVouchers(prev => [finalV, ...(prev || []).filter(v => v.v_no !== finalV.v_no && v.id !== finalV.id)]);
      if (setJournal && finalJ) setJournal(prev => [finalJ, ...(prev || []).filter(j => j.entry_no !== finalJ.entry_no && j.id !== finalJ.id)]);
      if (typeof setAccounts === 'function' && utils && built) {
        setAccounts(prev => utils.updateAccountsForExpense(prev, built.sourceCode, built.expCode, built.baseAmount));
      }
      if (typeof window.loadAccounts === 'function') window.loadAccounts();

      showToast('تم اعتماد المصروف وترحيله إلى السندات وشجرة الحسابات والدفاتر بنجاح 💸', 'success');
      if (typeof onExpenseSaved === 'function') onExpenseSaved();
    } catch (err) {
      const msg = formatApiError ? formatApiError(err) : 'تعذّر اعتماد المصروف، يرجى إعادة المحاولة';
      showToast(msg, 'error');
    } finally {
      setApprovingId(null);
    }
  };

  const handleDeleteExpense = async (eItem) => {
    if (!window.confirm('هل أنت متأكد من حذف هذا المصروف والسند المالي والقيد اليومي المرتبط به؟')) return;
    const targetId = eItem.id || eItem.expense_no;
    if (setExpenses) setExpenses(prev => (prev || []).filter(e => e.id !== eItem.id && e.expense_no !== eItem.expense_no));
    if (setVouchers) setVouchers(prev => (prev || []).filter(v => v.v_no !== `PV-${eItem.expense_no}` && v.v_no !== eItem.expense_no && v.id !== eItem.id));
    if (setJournal) setJournal(prev => (prev || []).filter(j => j.entry_no !== `JV-${eItem.expense_no}` && j.ref_id !== eItem.expense_no && j.id !== eItem.id));
    try {
      if (expenseAPI && expenseAPI.deleteExpense) {
        await expenseAPI.deleteExpense(targetId);
      } else {
        await apiFetch('/api/finance/expenses/delete', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ id: targetId, expense_no: eItem.expense_no })
        });
      }
      showToast('تم حذف المصروف وإلغاء أثره المالي بنجاح 🗑️');
    } catch {
      showToast('تعذر حذف المصروف من الخادم ⚠️', 'error');
    }
  };

  const handlePrintExpense = useCallback((item) => {
    setPrintVoucher({
      v_no: item.expense_no || `EXP-${item.id}`,
      party: item.beneficiary || item.recipient || item.exp_category || item.category || 'بند مصروف تشغيلي',
      v_type: 'سند صرف مصروف',
      amount: parseFloat(item.net_amount || item.amount || 0),
      currency: item.currency || 'YER ﷼',
      date: item.date || item.expense_date || getLocalTodayIso(),
      notes: item.notes ? `${item.exp_category || ''} - ${item.notes}` : (item.exp_category || 'مصروف تشغيلي معتمد')
    });
  }, []);

  return {
    formData, setFormData, isSubmitting, approvingId, showQuickAddCat, setShowQuickAddCat,
    newCatName, setNewCatName, newCatCode, setNewCatCode, handleQuickAddCategory,
    handleSubmit, handleApproveExpense, handleDeleteExpense, printVoucher,
    setPrintVoucher, handlePrintExpense, derivePaymentMethod
  };
}

window.approveExpense = async (rec) => {
  if (expenseAPI && expenseAPI.approveExpense) return await expenseAPI.approveExpense(rec);
  return { success: true };
};

export default useExpenseActions;
