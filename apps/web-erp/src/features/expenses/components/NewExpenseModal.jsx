import { apiFetch } from '../../../services/api/apiClient.js';
import React, { useState, useEffect, useMemo } from 'react';
import { ExpenseReceiptUpload } from './ExpenseReceiptUpload.jsx';
import { derivePaymentMethod } from '../hooks/useExpenseActions.js';
import { CurrencyService } from '../../../services/currencyService.js';

export function NewExpenseModal({
  isOpen = false, onClose, formData = {}, setFormData, accounts = [], onSubmit,
  isSubmitting = false, showQuickAddCat = false, setShowQuickAddCat,
  newCatName = '', setNewCatName, newCatCode = '', setNewCatCode, onQuickAddCategory
}) {
  const [costCenters, setCostCenters] = useState([
    { id: 'CC-01', code: 'CC-01', name: 'مشغل التفصيل والخياطة' },
    { id: 'CC-02', code: 'CC-02', name: 'صالة العرض والمبيعات' },
    { id: 'CC-03', code: 'CC-03', name: 'الإدارة العامة' }
  ]);

  useEffect(() => {
    if (!isOpen) return;
    apiFetch('/api/cost-centers').then((r) => r.json()).then((d) => {
      const list = d?.data || d || [];
      if (Array.isArray(list) && list.length > 0) setCostCenters(list);
    }).catch(() => {});
  }, [isOpen]);

  const expAccounts = useMemo(() => {
    const list = (accounts || []).filter((a) => {
      const c = String(a.code || a.account_code || '').trim(), t = String(a.account_type || a.type || '').toLowerCase();
      return (c.startsWith('5') || t.includes('expense') || t.includes('مصروف')) && (a.is_leaf === true || a.is_group === false || a.is_group === 0) && a.is_active !== false && a.is_active !== 0 && c !== '5';
    });
    return list.length > 0 ? list : [{ code: '501', name: 'أجور الخياطين' }, { code: '502', name: 'إيجار الورشة' }, { code: '503', name: 'كهرباء وصيانة' }, { code: '505', name: 'تسويق ونثريات' }];
  }, [accounts]);

  const paymentAccounts = useMemo(() => {
    const list = (accounts || []).filter((a) => {
      const c = String(a.code || a.account_code || '').trim(), n = String(a.name || a.account_name || '');
      return (c.startsWith('101') || c.startsWith('102') || c.startsWith('103') || c.startsWith('111') || n.includes('صندوق') || n.includes('بنك') || n.includes('محفظ')) && a.is_group !== true && a.is_group !== 1 && a.is_active !== false && a.is_active !== 0;
    });
    return list.length > 0 ? list : [{ code: '101.1', name: 'صندوق الريال اليمني (YER)' }, { code: '101.2', name: 'صندوق الريال السعودي (SAR)' }, { code: '102.01', name: 'بنك الكريمي (YER)' }];
  }, [accounts]);

  if (!isOpen) return null;
  const deriveMethod = derivePaymentMethod || ((acc) => {
    const s = String(acc || '').toLowerCase();
    if (s.includes('محفظ')) return 'محفظة إلكترونية';
    if (s.includes('102') || s.includes('103') || s.includes('بنك') || s.includes('حوالة') || s.includes('كريمي')) return 'حوالة بنكية';
    if (s.includes('pos') || s.includes('شبك')) return 'شبكة POS';
    return 'نقد (كاش)';
  });

  const subtotal = parseFloat(formData.subtotal_amount || formData.amount || 0);
  const discount = parseFloat(formData.discount_amount || 0);
  const tax = parseFloat(formData.tax_amount || 0);
  const netTotal = Math.max(0, subtotal - discount + tax);

  const inCls = 'w-full h-9 text-xs px-3 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 text-slate-900 dark:text-white font-medium placeholder:text-slate-400 outline-none transition';
  const lbCls = 'text-[11px] font-bold text-slate-700 dark:text-slate-300 block mb-1';

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/50 dark:bg-slate-950/80 backdrop-blur-xs select-none" dir="rtl">
      <div className="lp-crm-portal-card w-full max-w-2xl bg-white dark:bg-[#111C38] border border-slate-200 dark:border-slate-700 rounded-[24px] shadow-2xl overflow-hidden flex flex-col max-h-[90vh] text-right animate-fadeIn">
        <div className="lp-crm-portal-header px-5 py-3.5 flex items-center justify-between border-b border-slate-200 dark:border-slate-800 shrink-0">
          <div className="flex items-center gap-2.5">
            <span className="lp-mini-medallion w-7 h-7 rounded-full flex items-center justify-center shrink-0">
              <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M9 14l6-6m-5.5.5h.01m4.99 5h.01M19 21V5a2 2 0 00-2-2H7a2 2 0 00-2 2v16l3.5-2 3.5 2 3.5-2 3.5 2z" /></svg>
            </span>
            <h3 className="text-sm font-extrabold text-slate-900 dark:text-white">تسجيل مصروف تشغيلي جديد</h3>
          </div>
          <button type="button" onClick={onClose} className="lp-crm-btn-secondary no-lift w-7 h-7 flex items-center justify-center rounded-full border border-slate-200 dark:border-slate-700 text-xs font-bold cursor-pointer">✕</button>
        </div>

        <form onSubmit={(e) => onSubmit(e, 'posted')} className="flex flex-col flex-1 min-h-0">
          <div className="p-5 space-y-3.5 overflow-y-auto custom-scrollbar flex-1">
            <div>
              <div className="flex items-center justify-between mb-1">
                <label className={lbCls + ' mb-0'}>بند المصروف <span className="text-rose-500">*</span></label>
                <button type="button" onClick={() => setShowQuickAddCat && setShowQuickAddCat(true)} className="lp-crm-btn-secondary no-lift text-[10px] font-bold px-2.5 py-0.5 rounded-full border border-slate-200 dark:border-slate-700 cursor-pointer">+ بند جديد</button>
              </div>
              <select className={inCls} value={formData.exp_category} onChange={(e) => setFormData({ ...formData, exp_category: e.target.value })}>
                {expAccounts.map((a) => <option key={a.code || a.id} value={`${a.code || a.id} - ${a.name || ''}`}>{`${a.code || a.id} - ${a.name || ''}`}</option>)}
              </select>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <div>
                <label className={lbCls}>مركز التكلفة <span className="text-rose-500">*</span></label>
                <select className={inCls} value={formData.cost_center || 'مشغل التفصيل والخياطة'} onChange={(e) => {
                  const ccObj = costCenters.find((c) => c.name === e.target.value);
                  setFormData({ ...formData, cost_center: e.target.value, cost_center_id: ccObj?.id || 'CC-01' });
                }}>
                  {costCenters.map((cc) => <option key={cc.id || cc.code} value={cc.name}>{cc.name}</option>)}
                </select>
              </div>
              <div>
                <label className={lbCls}>المستفيد / الصارف</label>
                <input type="text" className={inCls} value={formData.beneficiary || ''} onChange={(e) => setFormData({ ...formData, beneficiary: e.target.value, recipient: e.target.value })} />
              </div>
              <div>
                <label className={lbCls}>رقم الفاتورة / المرجع</label>
                <input type="text" className={inCls + ' font-mono'} value={formData.reference_no || ''} onChange={(e) => setFormData({ ...formData, reference_no: e.target.value })} />
              </div>
            </div>

            <div className="lp-crm-section-box p-3 bg-slate-50 dark:bg-[#0B132B] rounded-2xl border border-slate-200 dark:border-slate-700/80 space-y-2.5">
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
                <div>
                  <label className={lbCls}>المبلغ الإجمالي <span className="text-rose-500">*</span></label>
                  <input type="number" step="0.01" required className={inCls + ' font-mono font-bold text-center'} placeholder="0.00" value={formData.subtotal_amount || formData.amount} onChange={(e) => setFormData({ ...formData, subtotal_amount: e.target.value, amount: e.target.value })} />
                </div>
                <div>
                  <label className={lbCls}>الخصم</label>
                  <input type="number" step="0.01" className={inCls + ' font-mono text-center'} placeholder="0.00" value={formData.discount_amount || ''} onChange={(e) => setFormData({ ...formData, discount_amount: e.target.value })} />
                </div>
                <div>
                  <label className={lbCls}>الضريبة</label>
                  <input type="number" step="0.01" className={inCls + ' font-mono text-center'} placeholder="0.00" value={formData.tax_amount || ''} onChange={(e) => setFormData({ ...formData, tax_amount: e.target.value })} />
                </div>
                <div>
                  <label className={lbCls}>العملة</label>
                  <select className={inCls} value={formData.currency || CurrencyService.BASE_CURRENCY} onChange={(e) => setFormData({ ...formData, currency: e.target.value })}>
                    {CurrencyService.getSupportedCurrencies().map((c) => <option key={c.code} value={c.code}>{`${c.name} (${c.code})`}</option>)}
                  </select>
                </div>
              </div>
              <div className="h-8 px-3 rounded-xl bg-white dark:bg-slate-950/80 border border-slate-200 dark:border-slate-800 flex items-center justify-between text-xs font-mono font-extrabold text-emerald-700 dark:text-emerald-400">
                <span className="text-slate-500 dark:text-slate-400 text-[11px] font-sans font-bold">الصافي الفعلي للدفع:</span>
                <span dir="ltr" className="tabular-nums">{netTotal.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })} {formData.currency || CurrencyService.BASE_CURRENCY}</span>
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <div>
                <label className={lbCls}>حساب الدفع / الخزينة <span className="text-rose-500">*</span></label>
                <select className={inCls} value={formData.source_acc} onChange={(e) => {
                  const accVal = e.target.value;
                  setFormData({ ...formData, source_acc: accVal, pay_method: deriveMethod(accVal) });
                }}>
                  {paymentAccounts.map((a) => <option key={a.code || a.id} value={`${a.code || a.id} - ${a.name || ''}`}>{`${a.code || a.id} - ${a.name || ''}`}</option>)}
                </select>
              </div>
              <div>
                <label className={lbCls}>طريقة الدفع (آلي)</label>
                <input type="text" readOnly className={inCls + ' bg-slate-50 dark:bg-slate-900/60 cursor-default font-bold'} style={{ color: 'var(--lp-ws-medallion-fg)' }} value={formData.pay_method || deriveMethod(formData.source_acc)} />
              </div>
              <div>
                <label className={lbCls}>التاريخ</label>
                <input type="date" lang="en-GB" dir="ltr" className={inCls} value={formData.date} onChange={(e) => setFormData({ ...formData, date: e.target.value })} />
              </div>
            </div>

            <div>
              <label className={lbCls}>البيان / الشرح التفصيلي للمصروف</label>
              <div className="flex items-center gap-2">
                <input type="text" className={inCls} placeholder="بيان سند الصرف..." value={formData.notes || ''} onChange={(e) => setFormData({ ...formData, notes: e.target.value })} />
                <ExpenseReceiptUpload
                  attachmentUrl={formData.attachment_url} attachmentName={formData.attachment_name}
                  onAttachmentChange={(url, name, path) => setFormData({ ...formData, attachment_url: url, attachment_name: name, storage_path: path })}
                  onClear={() => setFormData({ ...formData, attachment_url: '', attachment_name: '', storage_path: '' })}
                />
              </div>
            </div>
          </div>

          <div className="lp-crm-portal-footer px-5 py-3 shrink-0 flex items-center justify-between gap-2 border-t border-slate-200 dark:border-slate-800">
            <button type="button" onClick={onClose} className="lp-crm-btn-secondary no-lift h-9 px-4 text-xs font-bold rounded-full border border-slate-200 dark:border-slate-700 cursor-pointer">إلغاء</button>
            <div className="flex items-center gap-2">
              <button type="button" disabled={isSubmitting} onClick={(e) => onSubmit(e, 'draft')} className="lp-crm-btn-secondary no-lift h-9 px-4 text-xs font-bold rounded-full border border-slate-200 dark:border-slate-700 cursor-pointer disabled:opacity-50">حفظ كمسودة</button>
              <button type="submit" disabled={isSubmitting} className="lp-brand-cta no-lift h-9 px-5 text-xs font-bold rounded-full shadow-xs cursor-pointer disabled:opacity-50">{isSubmitting ? 'جاري الحفظ...' : 'اعتماد وترحيل مالي'}</button>
            </div>
          </div>
        </form>

        {showQuickAddCat && (
          <div className="fixed inset-0 z-60 flex items-center justify-center p-4 bg-slate-900/50 dark:bg-slate-950/80 backdrop-blur-xs">
            <div className="lp-crm-portal-card bg-white dark:bg-[#111C38] rounded-[20px] max-w-sm w-full p-4 shadow-2xl border border-slate-200 dark:border-slate-700 space-y-3 text-right">
              <h4 className="text-xs font-extrabold text-slate-900 dark:text-white border-b border-slate-200 dark:border-slate-700 pb-2">إضافة بند مصروف للشجرة (حساب 5)</h4>
              <div>
                <label className={lbCls}>اسم البند <span className="text-rose-500">*</span></label>
                <input type="text" required value={newCatName} onChange={(e) => setNewCatName(e.target.value)} className={inCls} autoFocus />
              </div>
              <div>
                <label className={lbCls}>كود الحساب (اختياري)</label>
                <input type="text" value={newCatCode} onChange={(e) => setNewCatCode(e.target.value)} className={inCls + ' font-mono text-left'} dir="ltr" />
              </div>
              <div className="flex items-center justify-end gap-2 pt-2 border-t border-slate-200 dark:border-slate-700">
                <button type="button" onClick={() => setShowQuickAddCat(false)} className="lp-crm-btn-secondary no-lift h-8 px-4 text-xs font-bold rounded-full border border-slate-200 dark:border-slate-700 cursor-pointer">إلغاء</button>
                <button type="button" onClick={onQuickAddCategory} className="lp-brand-cta no-lift h-8 px-4 text-xs font-bold rounded-full cursor-pointer">حفظ البند</button>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
export const ExpenseModal = NewExpenseModal;
export default NewExpenseModal;
