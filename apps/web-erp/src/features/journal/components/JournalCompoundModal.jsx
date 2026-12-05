import React from 'react';
import DataTable from '../../../components/ui/DataTable.jsx';
import AppModal from '../../../components/ui/AppModal.jsx';
import { InputSanitizers } from '../../../utils/inputSanitizers.js';

// src/features/journal/components/JournalCompoundModal.jsx
// Dark-theme compound multi-leg journal entry modal

export function JournalCompoundModal({
  showCompoundModal, setShowCompoundModal,
  compoundForm, setCompoundForm,
  compoundLines, compoundTotals, compoundCurrCode,
  isSubmittingCompound,
  postingAccounts, customers, purchases, employees,
  handleAddCompoundLine, handleDuplicateCompoundLine,
  handleDeleteCompoundLine, handleCompoundLineChange,
  handleSubmitCompound
}) {
  if (!showCompoundModal) return null;
  const REF_TYPES_CMP = ["قيد مركب","تسوية شاملة","توزيع أرباح","رواتب مجمعة","مشتريات أقمشة متعددة","تسوية عهد ومصروفات"];
  const CURRENCIES = ["YER ﷼","SAR ﷼","USD $"];
  const darkIn = "w-full h-9 px-3 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-[#0F172A] text-slate-900 dark:text-white text-xs font-mono font-bold outline-none";

  return (
    <AppModal isOpen={showCompoundModal} onClose={() => setShowCompoundModal(false)} variant="portal" size="max-w-6xl" hideHeader backdropClassName="bg-black/60 animate-fadeIn overflow-y-auto" panelClassName="text-slate-900 dark:text-white dark:border-slate-700 my-6">
        {/* رأس النافذة */}
        <div className="lp-crm-portal-header px-5 py-3.5 border-b border-slate-200 dark:border-slate-800 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="lp-mini-medallion w-9 h-9 rounded-full flex items-center justify-center text-base font-bold">📑</div>
            <div>
              <h3 className="text-sm font-extrabold text-slate-900 dark:text-white flex items-center gap-2">
                <span>محرر قيد اليومية المركب</span>
                <span className="text-xs font-normal text-amber-400 bg-amber-400/10 px-2.5 py-0.5 rounded-full border border-amber-400/20">Multi-Leg</span>
              </h3>
              <p className="text-xs text-slate-500 dark:text-slate-400">إنشاء قيد محاسبي مركب من عدة أسطر مع التحقق الفوري من التوازن</p>
            </div>
          </div>
          <div className="flex items-center gap-3">
            <button type="button" onClick={handleAddCompoundLine} className="lp-crm-btn-secondary no-lift h-8 px-3.5 rounded-full text-xs font-bold border border-slate-200 dark:border-slate-700 transition flex items-center gap-1.5 cursor-pointer">
              <span className="text-base leading-none">+</span><span>إضافة سطر حساب</span>
            </button>
            <button type="button" onClick={() => setShowCompoundModal(false)} className="lp-crm-btn-secondary no-lift w-8 h-8 rounded-full border border-slate-200 dark:border-slate-700 flex items-center justify-center cursor-pointer text-xs">✕</button>
          </div>
        </div>

        {/* بيانات رأس القيد */}
        <div className="lp-crm-section-box p-4 bg-slate-50/70 dark:bg-[#0B132B]/70 border-b border-slate-200 dark:border-slate-800">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3.5">
            <div><label className="block text-[11px] font-bold text-slate-700 dark:text-slate-300 mb-1.5">رقم القيد</label><input type="text" value={compoundForm.entry_no} onChange={e => setCompoundForm({...compoundForm, entry_no: e.target.value})} className={darkIn} /></div>
            <div><label className="block text-[11px] font-bold text-slate-700 dark:text-slate-300 mb-1.5">تاريخ القيد</label><input type="date" lang="en-GB" dir="ltr" value={compoundForm.date} onChange={e => setCompoundForm({...compoundForm, date: e.target.value})} className={darkIn} /></div>
            <div><label className="block text-[11px] font-bold text-slate-700 dark:text-slate-300 mb-1.5">العملة</label><select value={compoundForm.currency} onChange={e => setCompoundForm({...compoundForm, currency: e.target.value})} className="w-full h-10 px-3 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-[#0F172A] text-slate-900 dark:text-white text-xs font-bold focus:border-[#00E5FF] outline-none">{CURRENCIES.map(c => <option key={c} value={c}>{c}</option>)}</select></div>
            <div><label className="block text-[11px] font-bold text-slate-700 dark:text-slate-300 mb-1.5">سعر الصرف</label><input type="number" step="any" min="0" inputMode="decimal" data-numeric="decimal" value={compoundForm.exchange_rate} onChange={e => setCompoundForm({...compoundForm, exchange_rate: InputSanitizers ? InputSanitizers.sanitizeDecimal(e.target.value) : e.target.value})} className="w-full h-10 px-3 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-[#0F172A] text-slate-900 dark:text-white text-xs font-mono font-bold text-amber-400 focus:border-[#00E5FF] outline-none" /></div>
            <div><label className="block text-[11px] font-bold text-slate-700 dark:text-slate-300 mb-1.5">نوع المرجع</label><select value={compoundForm.ref_type} onChange={e => setCompoundForm({...compoundForm, ref_type: e.target.value})} className="w-full h-10 px-3 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-[#0F172A] text-slate-900 dark:text-white text-xs focus:border-[#00E5FF] outline-none">{REF_TYPES_CMP.map(t => <option key={t} value={t}>{t}</option>)}</select></div>
            <div className="lg:col-span-5"><label className="block text-[11px] font-bold text-slate-700 dark:text-slate-300 mb-1.5">البيان العام</label><input type="text" placeholder="شرح عام وشامل للقيد المركب..." value={compoundForm.general_notes} onChange={e => setCompoundForm({...compoundForm, general_notes: e.target.value})} className="w-full h-10 px-3 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-[#0F172A] text-slate-900 dark:text-white text-xs focus:border-[#00E5FF] outline-none placeholder:text-gray-500" /></div>
          </div>
        </div>

        {/* جدول أسطر القيد */}
        <DataTable
          variant="financial"
          wrapperClassName="p-4 overflow-x-auto"
          tableClassName="text-xs"
          theadRowClassName="bg-slate-50 dark:bg-[#0F172A] text-slate-700 dark:text-slate-300 font-bold border-b border-slate-200 dark:border-slate-800"
          thClassName="px-3.5 py-3"
          tbodyClassName="divide-y divide-slate-200/70 dark:divide-slate-800 bg-white dark:bg-[#111C38]"
          columns={[
            { key: 'account', header: "<tr className=\"bg-slate-50 dark:bg-[#0F172A] text-slate-700 dark:text-slate-300 font-bold border-b border-slate-200 dark:border-slate-800\">\n                <th className=\"px-3.5 py-3 text-right w-[30%]\">رمز واسم الحساب", headerClassName: 'text-right w-[30%]' },
            { key: 'subparty', header: "ربط جهة فرعية", headerClassName: 'text-right w-[20%]' },
            { key: 'debit', header: "المدين", headerClassName: 'text-center w-[12%]' },
            { key: 'credit', header: "الدائن", headerClassName: 'text-center w-[12%]' },
            { key: 'notes', header: "شرح السطر", headerClassName: 'text-right w-[20%]' },
            { key: 'actions', header: "إجراء", headerClassName: 'text-center w-[6%]' },
          ]}
          rows={compoundLines}
          rowKey="id"
          renderRow={(line, idx) => (
            <tr key={line.id} className="hover:bg-fuchsia-50/30 dark:hover:bg-slate-800/40 transition-colors">
                  <td className="px-3.5 py-2.5">
                    <select value={line.account_code} onChange={e => handleCompoundLineChange(idx, 'account_code', e.target.value)} className="w-full h-9 px-2.5 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-[#0F172A] text-slate-900 dark:text-white text-xs font-semibold focus:border-[#00E5FF] outline-none">
                      <option value="">-- اختر حساب --</option>
                      {postingAccounts.map(a => { const code = a.code || a.acc_code || a.id; const rawName = a.name || a.account_name || a.acc_name || ''; const name = (rawName && !rawName.includes('???')) ? rawName : (a.name_en || code); return <option key={code} value={code}>{code} - {name}</option>; })}
                    </select>
                  </td>
                  <td className="px-3.5 py-2.5">
                    <div className="space-y-1.5">
                      <label className="flex items-center gap-1.5 text-[11px] text-slate-700 dark:text-slate-300 cursor-pointer"><input type="checkbox" checked={line.link_subparty} onChange={e => handleCompoundLineChange(idx, 'link_subparty', e.target.checked)} className="rounded accent-[#00E5FF]" /><span>ربط جهة فرعية</span></label>
                      {line.link_subparty && (
                        <div className="flex gap-1.5">
                          <select value={line.party_type} onChange={e => handleCompoundLineChange(idx, 'party_type', e.target.value)} className="w-1/3 h-8 px-1.5 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-[#0F172A] text-slate-900 dark:text-white text-[11px] outline-none">
                            <option value="customer">عميل 👗</option><option value="supplier">مورد 🧵</option><option value="employee">موظف ✂️</option>
                          </select>
                          <select value={line.party_id} onChange={e => handleCompoundLineChange(idx, 'party_id', e.target.value)} className="w-2/3 h-8 px-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-[#0F172A] text-slate-900 dark:text-white text-[11px] outline-none">
                            <option value="">-- اختر --</option>
                            {line.party_type === 'customer'  && (customers  || []).map(c   => <option key={c.id || c.name} value={c.name}>{c.name}</option>)}
                            {line.party_type === 'supplier'  && [...new Set((purchases || []).map(p => p.supplier || p.vendor_name).filter(Boolean))].map(s => <option key={s} value={s}>{s}</option>)}
                            {line.party_type === 'employee'  && (employees  || []).map(emp => <option key={emp.id || emp.name} value={emp.name}>{emp.name}</option>)}
                          </select>
                        </div>
                      )}
                    </div>
                  </td>
                  <td className="px-3.5 py-2.5"><input type="number" step="any" min="0" inputMode="decimal" data-numeric="decimal" placeholder="0.00" value={line.debit} onChange={e => handleCompoundLineChange(idx, 'debit', InputSanitizers ? InputSanitizers.sanitizeDecimal(e.target.value) : e.target.value)} className="w-full h-9 px-2.5 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-[#0F172A] text-sky-700 dark:text-sky-400 font-mono font-bold text-xs text-left focus:border-[#00E5FF] outline-none" /></td>
                  <td className="px-3.5 py-2.5"><input type="number" step="any" min="0" inputMode="decimal" data-numeric="decimal" placeholder="0.00" value={line.credit} onChange={e => handleCompoundLineChange(idx, 'credit', InputSanitizers ? InputSanitizers.sanitizeDecimal(e.target.value) : e.target.value)} className="w-full h-9 px-2.5 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-[#0F172A] text-amber-700 dark:text-amber-400 font-mono font-bold text-xs text-left focus:border-amber-400 outline-none" /></td>
                  <td className="px-3.5 py-2.5"><input type="text" placeholder="ملاحظات..." value={line.notes} onChange={e => handleCompoundLineChange(idx, 'notes', e.target.value)} className="w-full h-9 px-2.5 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-[#0F172A] text-slate-900 dark:text-white text-xs focus:border-[#00E5FF] outline-none placeholder:text-gray-500" /></td>
                  <td className="px-3.5 py-2.5 text-center">
                    <div className="flex items-center justify-center gap-1.5">
                      <button type="button" onClick={() => handleDuplicateCompoundLine(idx)} title="تكرار" className="w-7 h-7 rounded-lg bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-200 flex items-center justify-center text-xs font-bold cursor-pointer">+</button>
                      <button type="button" onClick={() => handleDeleteCompoundLine(idx)} title="حذف" className="w-7 h-7 rounded-lg bg-rose-500/10 hover:bg-rose-500/20 text-rose-400 flex items-center justify-center text-xs cursor-pointer">🗑️</button>
                    </div>
                  </td>
                </tr>
          )}
        />

        {/* شريط المجاميع والاعتماد */}
        <div className="lp-crm-portal-footer px-5 py-3 border-t border-slate-200 dark:border-slate-800 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-center gap-3 flex-wrap text-xs">
            <div><span className="text-slate-500 dark:text-slate-400 font-semibold">إجمالي المدين: </span><span className="font-mono font-bold text-sky-700 dark:text-sky-400 text-sm">{compoundTotals.totalDebit.toLocaleString('en-US',{minimumFractionDigits:2})} {compoundCurrCode}</span></div>
            <div><span className="text-slate-500 dark:text-slate-400 font-semibold">إجمالي الدائن: </span><span className="font-mono font-bold text-amber-400 text-sm">{compoundTotals.totalCredit.toLocaleString('en-US',{minimumFractionDigits:2})} {compoundCurrCode}</span></div>
            <div><span className="text-slate-500 dark:text-slate-400 font-semibold">الفرق: </span><span className={`font-mono font-bold text-sm px-2.5 py-0.5 rounded-full ${compoundTotals.isBalanced ? 'bg-emerald-500/20 text-emerald-400 border border-emerald-500/30' : 'bg-rose-500/20 text-rose-400 border border-rose-500/30'}`}>{compoundTotals.diff.toLocaleString('en-US',{minimumFractionDigits:2})} {compoundCurrCode} {compoundTotals.isBalanced ? '✓ متزن' : '⚠️ غير متزن'}</span></div>
          </div>
          <div className="flex items-center gap-3">
            <button type="button" onClick={() => setShowCompoundModal(false)} className="px-5 py-2.5 rounded-xl border lp-crm-btn-secondary no-lift rounded-full border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-200 font-bold text-xs transition cursor-pointer">إلغاء</button>
            <button type="button" onClick={handleSubmitCompound} disabled={!compoundTotals.isBalanced || isSubmittingCompound} className="px-6 py-2.5 rounded-xl font-bold text-xs text-white lp-brand-cta no-lift rounded-full transition flex items-center gap-2 cursor-pointer shadow-lg disabled:opacity-40 disabled:cursor-not-allowed">
              <span>✓</span><span>{isSubmittingCompound ? 'جاري الاعتماد...' : 'اعتماد القيد المركب وترحيله'}</span>
            </button>
          </div>
        </div>
    </AppModal>
  );
}

export default JournalCompoundModal;
