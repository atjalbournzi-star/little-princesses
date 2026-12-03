import React from 'react';
import { CurrencyService } from '../../../services/currencyService.js';

export function AccountStatementModal({
  selectedDetailAcc, setSelectedDetailAcc,
  showAuditModal, setShowAuditModal,
  auditLogs, activeTargetCurr, currDef, isBaseCurrency
}) {
  const rowCls = 'flex items-center justify-between border-b border-slate-200/70 dark:border-slate-800 pb-2 text-xs';
  return (
    <>
      {selectedDetailAcc && (
        <div className="fixed inset-0 bg-slate-900/50 dark:bg-slate-950/80 backdrop-blur-xs z-50 flex items-center justify-center p-4" dir="rtl">
          <div className="lp-crm-portal-card bg-white dark:bg-slate-900 rounded-[24px] max-w-lg w-full shadow-2xl border border-slate-200 dark:border-slate-800 overflow-hidden animate-fadeIn">
            <div className="lp-crm-portal-header px-5 py-3.5 border-b border-slate-200 dark:border-slate-800 flex justify-between items-center">
              <h3 className="text-sm font-extrabold text-slate-900 dark:text-slate-100 flex items-center gap-2">
                <span className="lp-mini-medallion w-7 h-7 rounded-full flex items-center justify-center shrink-0">
                  <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" /><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M2.458 12C3.732 7.943 7.523 5 12 5c4.478 0 8.268 2.943 9.542 7-1.274 4.057-5.064 7-9.542 7-4.477 0-8.268-2.943-9.542-7z" /></svg>
                </span>
                <span>تفاصيل الحساب المحاسبي</span>
              </h3>
              <button type="button" onClick={() => setSelectedDetailAcc(null)} className="lp-crm-btn-secondary no-lift w-7 h-7 rounded-full border border-slate-200 dark:border-slate-700 flex items-center justify-center text-xs cursor-pointer">✕</button>
            </div>
            <div className="p-5 space-y-2.5 text-slate-800 dark:text-slate-200">
              <div className={rowCls}><span className="text-slate-500 font-bold">كود الحساب</span><span className="font-mono font-extrabold" style={{ color: 'var(--lp-ws-medallion-fg)' }}>{selectedDetailAcc.code}</span></div>
              <div className={rowCls}><span className="text-slate-500 font-bold">اسم الحساب</span><span className="font-bold">{selectedDetailAcc.name}</span></div>
              <div className={rowCls}><span className="text-slate-500 font-bold">نوع الحساب</span><span>{selectedDetailAcc.account_type}</span></div>
              <div className={rowCls}><span className="text-slate-500 font-bold">الفئة</span><span>{selectedDetailAcc.is_group === 1 ? 'حساب تجميعي (Group)' : 'حساب حركة (Posting)'}</span></div>
              <div className={rowCls}><span className="text-slate-500 font-bold">الطبيعة المحاسبية</span><span>{selectedDetailAcc.nature === 'debit' ? 'مدين (Debit)' : 'دائن (Credit)'}</span></div>
              <div className={rowCls}>
                <span className="text-slate-500 font-bold">الرصيد بالعملة المختارة ({activeTargetCurr})</span>
                <span dir="ltr" className="font-bold font-mono text-emerald-700 dark:text-emerald-400">
                  {Number(isBaseCurrency ? (selectedDetailAcc.rollupBalance || selectedDetailAcc.balance || 0) : (CurrencyService ? CurrencyService.fromBase(selectedDetailAcc.rollupBalance || selectedDetailAcc.balance, activeTargetCurr) : (selectedDetailAcc.rollupBalance || selectedDetailAcc.balance || 0))).toLocaleString('en-US', { minimumFractionDigits: isBaseCurrency ? 0 : 2, maximumFractionDigits: 2 })} {currDef.display}
                </span>
              </div>
              <div className={rowCls}>
                <span className="text-slate-500 font-bold">الرصيد الأساسي (YER)</span>
                <span dir="ltr" className="font-bold font-mono">{Number(selectedDetailAcc.rollupBalance || selectedDetailAcc.balance || 0).toLocaleString('en-US')} YER</span>
              </div>
              {selectedDetailAcc.currency && selectedDetailAcc.currency !== 'YER' && (
                <div className="flex justify-between bg-amber-50/70 dark:bg-amber-950/30 px-3 py-2 rounded-xl border border-amber-200 dark:border-amber-800 text-xs">
                  <span className="text-amber-800 dark:text-amber-300 font-bold">الرصيد بعملة الحساب ({selectedDetailAcc.currency})</span>
                  <span dir="ltr" className="font-bold font-mono text-amber-700 dark:text-amber-300">
                    {Number(selectedDetailAcc.foreign_balance ?? (CurrencyService ? CurrencyService.fromBase(selectedDetailAcc.rollupBalance || selectedDetailAcc.balance, selectedDetailAcc.currency) : 0)).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })} {selectedDetailAcc.currency}
                  </span>
                </div>
              )}
              <div className="flex items-center justify-between text-xs pt-1"><span className="text-slate-500 font-bold">الحالة</span><span className="lp-crm-kpi-chip px-2.5 py-0.5 rounded-full font-bold border border-slate-200 dark:border-slate-700">{selectedDetailAcc.is_active === 1 ? 'نشط' : 'معطل'}</span></div>
            </div>
            <div className="lp-crm-portal-footer px-5 py-3 border-t border-slate-200 dark:border-slate-800 flex justify-end">
              <button type="button" onClick={() => setSelectedDetailAcc(null)} className="lp-brand-cta no-lift h-8 px-5 rounded-full font-bold text-xs cursor-pointer">إغلاق</button>
            </div>
          </div>
        </div>
      )}

      {showAuditModal && (
        <div className="fixed inset-0 bg-slate-900/50 dark:bg-slate-950/80 backdrop-blur-xs z-50 flex items-center justify-center p-4" dir="rtl">
          <div className="lp-crm-portal-card bg-white dark:bg-slate-900 rounded-[24px] max-w-3xl w-full shadow-2xl border border-slate-200 dark:border-slate-800 overflow-hidden flex flex-col max-h-[85vh] animate-fadeIn">
            <div className="lp-crm-portal-header px-5 py-3.5 border-b border-slate-200 dark:border-slate-800 flex justify-between items-center shrink-0">
              <h3 className="text-sm font-extrabold text-slate-900 dark:text-slate-100 flex items-center gap-2">
                <span className="lp-mini-medallion w-7 h-7 rounded-full flex items-center justify-center shrink-0">
                  <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" /></svg>
                </span>
                <span>سجل التعديلات المحاسبية (Audit Log)</span>
              </h3>
              <button type="button" onClick={() => setShowAuditModal(false)} className="lp-crm-btn-secondary no-lift w-7 h-7 rounded-full border border-slate-200 dark:border-slate-700 flex items-center justify-center text-xs cursor-pointer">✕</button>
            </div>
            <div className="p-5 flex-1 overflow-y-auto custom-scrollbar">
              {auditLogs.length === 0 ? (
                <p className="text-center text-slate-500 py-8 text-xs font-bold">لا توجد سجلات تعديلات سابقة.</p>
              ) : (
                <table className="w-full text-right text-xs">
                  <thead className="bg-slate-50 dark:bg-slate-800/80 border-b border-slate-200 dark:border-slate-700">
                    <tr><th className="p-2.5">التاريخ</th><th className="p-2.5">المستخدم</th><th className="p-2.5">كود الحساب</th><th className="p-2.5">الإجراء</th><th className="p-2.5">التفاصيل</th></tr>
                  </thead>
                  <tbody className="divide-y divide-slate-200/70 dark:divide-slate-800">
                    {auditLogs.map((log, idx) => (
                      <tr key={idx} className="hover:bg-fuchsia-50/30 dark:hover:bg-slate-800/40">
                        <td className="p-2.5 font-mono text-slate-500">{log.created_at}</td>
                        <td className="p-2.5 font-bold text-slate-800 dark:text-slate-100">{log.user_name || 'المستخدم'}</td>
                        <td className="p-2.5 font-mono font-bold" style={{ color: 'var(--lp-ws-medallion-fg)' }}>{log.account_code}</td>
                        <td className="p-2.5"><span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${log.action === 'create' ? 'bg-emerald-50 text-emerald-700' : log.action === 'update' ? 'bg-purple-50 text-purple-700' : 'bg-rose-50 text-rose-700'}`}>{log.action}</span></td>
                        <td className="p-2.5 truncate max-w-xs text-slate-500">{log.new_value || log.old_value}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>
            <div className="lp-crm-portal-footer px-5 py-3 border-t border-slate-200 dark:border-slate-800 flex justify-end shrink-0">
              <button type="button" onClick={() => setShowAuditModal(false)} className="lp-brand-cta no-lift h-8 px-5 rounded-full font-bold text-xs cursor-pointer">إغلاق</button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
export default AccountStatementModal;
