import React from 'react';

export function AdvancesView({
  advances = [], loadingAdvances = false, payrollMonth = '2026-10',
  setPayrollMonth, loadAdvances, onOpenNewAdvanceModal, onPrintVoucher, currencyDisplay = 'YER',
}) {
  const formatMonthLabel = (m) => {
    if (!m) return '';
    const [year, month] = m.split('-');
    const months = { '01':'يناير','02':'فبراير','03':'مارس','04':'أبريل','05':'مايو','06':'يونيو','07':'يوليو','08':'أغسطس','09':'سبتمبر','10':'أكتوبر','11':'نوفمبر','12':'ديسمبر' };
    return `${months[month] || month} ${year}`;
  };
  const formatTag = (code, prefix = 'ADV') => {
    if (!code) return '';
    const m = String(code).match(/(\d{4,})$/);
    return m ? `#${prefix}-${m[1].slice(-4)}` : (code.length > 8 ? `#${prefix}-${code.slice(-4)}` : `#${code}`);
  };
  const totalAdvancesAmount = advances.reduce((sum, a) => sum + (parseFloat(a.amount) || 0), 0);

  return (
    <div className="h-full min-h-0 flex flex-col gap-2.5 animate-fadeIn select-none text-right" dir="rtl">
      <div className="lp-crm-portal-card shrink-0 py-2 px-4 bg-white dark:bg-slate-900/90 border border-slate-200 dark:border-slate-800 rounded-[20px] flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2.5">
          <span className="lp-mini-medallion w-7 h-7 rounded-full flex items-center justify-center shrink-0">
            <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}><rect x="2" y="6" width="20" height="12" rx="2" /><circle cx="12" cy="12" r="2" /></svg>
          </span>
          <h3 className="text-xs font-extrabold text-slate-900 dark:text-white">السلف والعهد النقدية للعاملين</h3>
          <span className="lp-crm-kpi-chip text-[10px] font-bold bg-amber-50 dark:bg-amber-950/60 text-amber-700 dark:text-amber-400 border border-amber-200 dark:border-amber-800/40 px-2 py-0.2 rounded-full font-mono">{advances.length}</span>
        </div>

        <div className="flex items-center gap-1.5 flex-wrap">
          <div className="relative flex items-center">
            <span className="h-8 px-3 border border-slate-200 dark:border-slate-700 rounded-xl font-bold bg-white dark:bg-[#0F172A] text-slate-800 dark:text-white text-xs flex items-center gap-1.5 cursor-pointer">
              <svg className="w-3.5 h-3.5 text-slate-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}><path strokeLinecap="round" strokeLinejoin="round" d="M8 7V3m8 4V3m-9 8h10M5 21h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v12a2 2 0 002 2z" /></svg>
              <span>{formatMonthLabel(payrollMonth)}</span>
            </span>
            <input type="month" value={payrollMonth} onChange={(e) => setPayrollMonth && setPayrollMonth(e.target.value)} className="absolute inset-0 opacity-0 cursor-pointer w-full h-full" />
          </div>
          <button type="button" onClick={() => loadAdvances && loadAdvances(payrollMonth)} className="lp-crm-btn-secondary no-lift h-8 px-3 bg-white dark:bg-slate-800 text-slate-700 dark:text-slate-200 rounded-full border border-slate-200 dark:border-slate-700 text-[11px] font-bold cursor-pointer">تحديث</button>
          <button type="button" onClick={onOpenNewAdvanceModal} className="lp-brand-cta no-lift h-8 px-3.5 rounded-full text-[11px] font-bold flex items-center gap-1.5 cursor-pointer shadow-xs">
            <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2.4}><path strokeLinecap="round" strokeLinejoin="round" d="M12 4v16m8-8H4" /></svg>
            <span>صرف سلفة نقدية</span>
          </button>
        </div>
      </div>

      <div className="lp-crm-portal-card flex-1 min-h-0 flex flex-col bg-white dark:bg-[#111C38] rounded-[24px] border border-slate-200 dark:border-slate-800 shadow-xs overflow-hidden">
        {loadingAdvances ? (
          <div className="p-12 text-center text-slate-500 text-xs font-semibold">جاري تحميل كشف السلف...</div>
        ) : advances.length === 0 ? (
          <div className="p-10 text-center text-slate-500 dark:text-slate-400 my-auto">
            <p className="text-xs font-extrabold text-slate-800 dark:text-white">لا توجد سلف نقدية مسجلة لشهر {formatMonthLabel(payrollMonth)}</p>
            <p className="text-[11px] mt-1">اضغط على صرف سلفة نقدية لتسجيل سلفة وترحيل القيد المحاسبي فورياً.</p>
          </div>
        ) : (
          <div className="flex-1 min-h-0 flex flex-col overflow-hidden">
            <div className="flex-1 min-h-0 overflow-auto custom-scrollbar">
              <table className="w-full text-right text-xs border-collapse">
                <thead className="sticky top-0 z-10 bg-slate-50/90 dark:bg-slate-900/95 text-slate-700 dark:text-white/90 font-bold border-b border-slate-200 dark:border-slate-700">
                  <tr className="h-9">
                    <th className="py-2 px-3 text-[11px]">تاريخ الصرف</th>
                    <th className="py-2 px-3 text-[11px]">اسم الموظف</th>
                    <th className="py-2 px-3 text-[11px]">المبلغ المنصرف</th>
                    <th className="py-2 px-3 text-[11px]">الصندوق / الخزينة</th>
                    <th className="py-2 px-3 text-[11px]">رقم السند / القيد</th>
                    <th className="py-2 px-3 text-[11px]">البيان والملاحظات</th>
                    <th className="py-2 px-2 text-[11px] text-center">الحالة</th>
                    <th className="py-2 px-2 text-[11px] text-center">إجراءات</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200/70 dark:divide-slate-800/60 bg-white dark:bg-[#111C38] font-medium">
                  {advances.map((adv, idx) => {
                    const isSettled = adv.status === 'settled' || adv.status === 'تسوية' || adv.is_settled;
                    return (
                      <tr key={adv.id || idx} className="hover:bg-fuchsia-50/40 dark:hover:bg-slate-800/40 transition-colors">
                        <td className="py-2 px-3 font-mono text-slate-600 dark:text-slate-300">{adv.date ? adv.date.slice(0, 10) : '—'}</td>
                        <td className="py-2 px-3">
                          <span className="font-bold text-slate-900 dark:text-white block">{adv.employee_name}</span>
                          {adv.employee_id && <span className="text-[10px] text-slate-400 font-mono">{adv.employee_id}</span>}
                        </td>
                        <td className="py-2 px-3 font-extrabold font-mono text-rose-700 dark:text-rose-400 tabular-nums" dir="ltr">
                          {parseFloat(adv.amount || 0).toLocaleString('en-US')} <span className="text-[10px] font-sans text-slate-400">{adv.currency || currencyDisplay}</span>
                        </td>
                        <td className="py-2 px-3">
                          <span className="text-[11px] font-bold text-slate-800 dark:text-slate-200 block">{adv.account_name || adv.box_name || adv.account_id || 'الصندوق الرئيسي'}</span>
                          <span className="text-[10px] text-slate-400 font-mono">{adv.account_id || 'ACC-101'}</span>
                        </td>
                        <td className="py-2 px-3 font-mono text-[10.5px]">
                          <span className="font-bold block" style={{ color: 'var(--lp-ws-medallion-fg)' }}>{formatTag(adv.payment_no || adv.id, 'ADV')}</span>
                          <span className="text-cyan-700 dark:text-cyan-400">{formatTag(adv.entry_no || adv.jv_no, 'JV')}</span>
                        </td>
                        <td className="py-2 px-3 text-slate-700 dark:text-slate-300 max-w-xs truncate" title={adv.notes}>{adv.notes || 'سلفة تحت حساب الراتب'}</td>
                        <td className="py-2 px-2 text-center">
                          <span className={`text-[10px] px-2.5 py-0.5 rounded-full font-bold border inline-block whitespace-nowrap ${isSettled ? 'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-500/10 dark:text-emerald-400 dark:border-emerald-500/20' : 'bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-500/10 dark:text-amber-400 dark:border-amber-500/20'}`}>
                            {isSettled ? 'تمت التسوية' : 'جارية (بانتظار الخصم)'}
                          </span>
                        </td>
                        <td className="py-2 px-2 text-center">
                          <button type="button" onClick={() => onPrintVoucher && onPrintVoucher(adv)} className="lp-crm-btn-secondary no-lift h-7 px-3 text-[10.5px] font-bold rounded-full bg-white dark:bg-slate-800 text-slate-700 dark:text-white border border-slate-200 dark:border-slate-700 cursor-pointer">طباعة</button>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
            <div className="lp-crm-portal-footer sticky bottom-0 z-10 h-9 px-4 border-t border-slate-200 dark:border-slate-700 flex items-center justify-between text-xs font-extrabold shrink-0">
              <span className="text-slate-600 dark:text-slate-300">عدد السلف المسجلة: <span className="font-mono text-slate-900 dark:text-white">{advances.length} سلفة</span></span>
              <span className="text-slate-600 dark:text-slate-300">إجمالي سلف الشهر: <span dir="ltr" className="font-mono text-rose-700 dark:text-rose-400">{totalAdvancesAmount.toLocaleString('en-US')} {currencyDisplay}</span></span>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
export const AdvancesLoansLedger = AdvancesView;
export default AdvancesView;
