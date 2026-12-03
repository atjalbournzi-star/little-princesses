import React, { useState, useMemo } from 'react';
import { PayrollFilterBar } from './PayrollFilterBar.jsx';

export function PayrollView({
  payrollMonth, setPayrollMonth, currentPayroll, bonus, setBonus, currencyDisplay,
  handleGeneratePayroll, handleAddAdvance, handlePaySalary, handleConsolidatedPayrollPay, onOpenPiecesModal
}) {
  const [filterType, setFilterType] = useState('all');
  const [filterRole, setFilterRole] = useState('all');
  const [filterStatus, setFilterStatus] = useState('all');
  const [isSubmittingBulk, setIsSubmittingBulk] = useState(false);
  const [isGenerating, setIsGenerating] = useState(false);
  const [payingEmpId, setPayingEmpId] = useState(null);
  const [payrollAccountId, setPayrollAccountId] = useState('');

  const onGenerateClick = async () => {
    if (isGenerating || !handleGeneratePayroll) return;
    setIsGenerating(true);
    try { await handleGeneratePayroll(); } finally { setIsGenerating(false); }
  };

  const onPayEmpClick = async (r) => {
    const key = r.id || r.empId;
    if (payingEmpId || !handlePaySalary) return;
    setPayingEmpId(key);
    try { await handlePaySalary(r, payrollAccountId); } finally { setPayingEmpId(null); }
  };

  const distinctRoles = useMemo(() => (!currentPayroll?.records ? [] : Array.from(new Set(currentPayroll.records.map((r) => r.role).filter(Boolean)))), [currentPayroll]);
  const filteredRecords = useMemo(() => {
    if (!currentPayroll?.records) return [];
    return currentPayroll.records.filter((r) => {
      const matchType = filterType === 'all' || r.type === filterType || (filterType === 'piece_rate' && r.type === 'بالقطعة') || (filterType === 'monthly_salary' && r.type === 'راتب شهري');
      const matchRole = filterRole === 'all' || r.role === filterRole;
      const matchStatus = filterStatus === 'all' ? true : filterStatus === 'تم الصرف' ? r.status?.includes('تم الصرف') : !r.status?.includes('تم الصرف');
      return matchType && matchRole && matchStatus;
    });
  }, [currentPayroll, filterType, filterRole, filterStatus]);
  const pendingRecords = useMemo(() => filteredRecords.filter((r) => !r.status?.includes('تم الصرف')), [filteredRecords]);

  const onDisburseBulk = async () => {
    if (!handleConsolidatedPayrollPay || pendingRecords.length === 0) return;
    setIsSubmittingBulk(true);
    try { await handleConsolidatedPayrollPay(pendingRecords, payrollAccountId); } finally { setIsSubmittingBulk(false); }
  };

  return (
    <div className="lp-crm-portal-card h-full min-h-0 flex flex-col bg-white dark:bg-[#111C38] rounded-[24px] border border-slate-200 dark:border-slate-800 shadow-xs overflow-hidden select-none">
      <div className="lp-crm-portal-header shrink-0 flex flex-wrap items-center justify-between gap-2 px-4 py-2.5 border-b border-slate-200 dark:border-slate-800">
        <div className="flex items-center gap-2.5">
          <span className="lp-mini-medallion w-7 h-7 rounded-full flex items-center justify-center shrink-0">
            <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M8 7V3m8 4V3m-9 8h10M5 21h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v12a2 2 0 002 2z" /></svg>
          </span>
          <label className="font-extrabold text-xs text-slate-900 dark:text-white">شهر مسير الرواتب:</label>
          <input type="month" lang="en-GB" dir="ltr" value={payrollMonth} onChange={(e) => setPayrollMonth(e.target.value)} className="h-8 px-2.5 border border-slate-200 dark:border-slate-700 rounded-xl font-bold bg-white dark:bg-[#0F172A] text-slate-900 dark:text-white text-xs outline-none cursor-pointer" />
        </div>
        <button type="button" onClick={onGenerateClick} disabled={isGenerating} className="lp-brand-cta no-lift h-8 px-4 font-bold text-xs rounded-full shadow-xs transition flex items-center gap-1.5 cursor-pointer disabled:opacity-50">
          <span>{isGenerating ? 'جاري الاحتساب...' : `احتساب وإصدار المسير (${payrollMonth})`}</span>
        </button>
      </div>

      {!currentPayroll ? (
        <div className="text-center p-12 text-slate-500 dark:text-slate-400 my-auto">
          <h3 className="text-xs font-extrabold text-slate-800 dark:text-white">لم يتم إصدار مسير رواتب لهذا الشهر بعد</h3>
          <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-1">اضغط على الزر أعلاه لتوليد الرواتب واحتساب مستحقات الورشة تلقائياً.</p>
        </div>
      ) : (
        <div className="flex-1 min-h-0 flex flex-col gap-2.5 p-3.5 animate-fadeIn">
          <PayrollFilterBar
            filterType={filterType} setFilterType={setFilterType} filterRole={filterRole} setFilterRole={setFilterRole}
            filterStatus={filterStatus} setFilterStatus={setFilterStatus} roles={distinctRoles} pendingCount={pendingRecords.length}
            isSubmitting={isSubmittingBulk} onDisburseBulk={onDisburseBulk} payrollAccountId={payrollAccountId} setPayrollAccountId={setPayrollAccountId} currencyDisplay={currencyDisplay}
          />
          <div className="shrink-0 flex items-center justify-between text-xs px-1">
            <div className="flex items-center gap-2">
              <h3 className="font-extrabold text-xs text-slate-900 dark:text-white">كشف رواتب شهر <span className="font-mono" style={{ color: 'var(--lp-ws-medallion-fg)' }}>{currentPayroll.month}</span></h3>
              <span className={`text-[10px] px-2.5 py-0.5 rounded-full font-bold border ${currentPayroll.status === 'مكتمل' ? 'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-300 dark:border-emerald-800/40' : 'bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-950/60 dark:text-amber-300 dark:border-amber-800/40'}`}>
                الحالة: {currentPayroll.status}
              </span>
            </div>
            <span className="text-[11px] text-slate-500 dark:text-slate-400 font-semibold">عرض {filteredRecords.length} من أصل {currentPayroll.records?.length || 0} موظف</span>
          </div>

          <div className="flex-1 min-h-0 overflow-auto custom-scrollbar rounded-2xl border border-slate-200/80 dark:border-slate-800 flex flex-col justify-between">
            <table className="w-full text-right text-xs border-collapse">
              <thead className="sticky top-0 z-10 bg-slate-50/90 dark:bg-slate-900/95 text-slate-700 dark:text-white font-bold border-b border-slate-200 dark:border-slate-800">
                <tr className="h-9">
                  <th className="py-2 px-3 text-[11px]">اسم الموظف</th>
                  <th className="py-2 px-2 text-[11px]">الوظيفة</th>
                  <th className="py-2 px-2 text-[11px]">القطع المنجزة</th>
                  <th className="py-2 px-2 text-[11px]">إجمالي الاستحقاق</th>
                  <th className="py-2 px-2 text-[11px] text-rose-600 dark:text-rose-400">سلف وخصميات</th>
                  <th className="py-2 px-2 text-[11px] text-cyan-700 dark:text-cyan-400">مكافآت إضافية</th>
                  <th className="py-2 px-2 text-[11px] text-emerald-700 dark:text-emerald-400">الصافي المستحق</th>
                  <th className="py-2 px-2 text-[11px] text-center">إجراءات الصرف</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200/70 dark:divide-slate-800/60 bg-white dark:bg-[#111C38] font-medium">
                {filteredRecords.length === 0 ? (
                  <tr><td colSpan="8" className="p-8 text-center text-slate-500 font-bold text-xs">لا توجد سجلات رواتب تطابق معايير الفلترة</td></tr>
                ) : filteredRecords.map((r) => {
                  const isPaid = r.status?.includes('تم الصرف');
                  const bVal = bonus[r.empId] ? parseFloat(bonus[r.empId]) : 0;
                  const netVal = (r.netSalary || 0) + bVal;
                  const rowKey = r.id || r.empId;
                  const canPay = netVal > 0 && !payingEmpId;
                  return (
                    <tr key={r.empId} className="hover:bg-fuchsia-50/40 dark:hover:bg-slate-800/40 transition-colors">
                      <td className="py-2 px-3 font-bold text-slate-900 dark:text-white">{r.name}</td>
                      <td className="py-2 px-2 text-[11px] text-slate-600 dark:text-slate-300">{r.role} • {r.type}</td>
                      <td className="py-2 px-2">
                        {r.type === 'بالقطعة' ? (
                          <button type="button" onClick={() => onOpenPiecesModal && onOpenPiecesModal(r)} className="lp-crm-kpi-chip h-6 px-2.5 bg-rose-50 text-rose-700 border-rose-200 dark:bg-pink-950/60 dark:text-pink-300 dark:border-pink-800/40 font-bold text-[10.5px] rounded-full border cursor-pointer font-mono">
                            {r.piecesCount} قطعة
                          </button>
                        ) : <span className="text-slate-400">—</span>}
                      </td>
                      <td className="py-2 px-2">
                        <span dir="ltr" className="font-bold text-slate-900 dark:text-white font-mono tabular-nums block">{(r.type === 'بالقطعة' ? r.pieceWages : r.baseSalary).toLocaleString('en-US')} <span className="text-[9.5px] text-slate-400 font-sans">{currencyDisplay}</span></span>
                        {r.piecesStatement && <div className="text-[9.5px] text-slate-500 dark:text-pink-300 font-mono truncate max-w-[190px]" title={r.piecesStatement}>{r.piecesStatement.split('\n').join(' • ')}</div>}
                      </td>
                      <td className="py-2 px-2">
                        <div className="flex items-center gap-1.5">
                          <span dir="ltr" className="text-rose-600 dark:text-rose-400 font-bold font-mono tabular-nums">{r.deduction > 0 ? `-${r.deduction.toLocaleString('en-US')}` : '0'}</span>
                          {!isPaid && <button type="button" onClick={() => handleAddAdvance(r)} className="h-5.5 px-2 bg-rose-50 hover:bg-rose-100 dark:bg-rose-950/40 text-rose-700 dark:text-rose-300 rounded-full text-[10px] font-bold border border-rose-200 dark:border-rose-800/40 cursor-pointer">سلفة</button>}
                        </div>
                      </td>
                      <td className="py-2 px-2">
                        {!isPaid ? (
                          <input type="number" placeholder="0" className="w-16 h-6 px-1.5 border border-slate-200 dark:border-slate-700 rounded-lg bg-white dark:bg-[#0F172A] text-cyan-700 dark:text-cyan-300 outline-none text-center font-bold font-mono tabular-nums" value={bonus[r.empId] || ''} onChange={(e) => setBonus({ ...bonus, [r.empId]: e.target.value })} />
                        ) : <span dir="ltr" className="text-cyan-700 dark:text-cyan-300 font-bold font-mono tabular-nums">{r.bonus > 0 ? `+${r.bonus.toLocaleString('en-US')}` : '0'}</span>}
                      </td>
                      <td className="py-2 px-2 font-extrabold font-mono tabular-nums text-emerald-700 dark:text-emerald-400" dir="ltr">
                        {r.netSalary.toLocaleString('en-US')} <span className="text-[9.5px] text-slate-400 font-sans">{currencyDisplay}</span>
                      </td>
                      <td className="py-2 px-2 text-center">
                        {!isPaid ? (
                          <button type="button" disabled={!canPay} onClick={() => canPay && onPayEmpClick(r)} className={`h-6.5 px-3 rounded-full text-[10.5px] font-bold mx-auto transition ${canPay ? 'lp-brand-cta no-lift cursor-pointer' : 'bg-slate-200 dark:bg-slate-700 text-slate-400 cursor-not-allowed opacity-60'}`}>
                            {payingEmpId === rowKey ? 'جاري الصرف...' : 'صرف الراتب'}
                          </button>
                        ) : (
                          <span className="text-emerald-700 dark:text-emerald-400 bg-emerald-50 dark:bg-emerald-950/60 px-2.5 py-0.5 rounded-full text-[10px] font-bold border border-emerald-200 dark:border-emerald-800/40">تم الصرف</span>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
            <div className="lp-crm-portal-footer sticky bottom-0 z-10 h-9 px-4 border-t border-slate-200 dark:border-slate-700 flex items-center justify-between text-xs font-extrabold shrink-0">
              <span className="text-slate-700 dark:text-white">إجمالي الرواتب الصافية (المحددة):</span>
              <span dir="ltr" className="text-emerald-700 dark:text-emerald-400 font-mono tabular-nums">{filteredRecords.reduce((sum, r) => sum + r.netSalary, 0).toLocaleString('en-US')} {currencyDisplay}</span>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
export const PayrollTable = PayrollView;
export default PayrollView;
