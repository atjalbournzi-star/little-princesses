import React, { useCallback, useEffect, useState } from 'react';
import { TreasuryAccountSelect } from '../../../components/shared/TreasuryAccountSelect.jsx';
import AppModal from '../../../components/ui/AppModal.jsx';
import DataTable from '../../../components/ui/DataTable.jsx';
import KpiCard from '../../../components/ui/KpiCard.jsx';
import { getLocalMonthIso, getLocalTodayIso } from '../../../config/constants.js';
import { resolveRoleFlags } from '../../../config/rbac.js';
import {
  fetchHrAccrualEntries, fetchHrProvisionBalances, fetchLockedPayslip,
  formatFinNum, getActiveStoredUser, runMonthlyHrAccrualsApi, settleHrBenefitsApi,
} from '../../../services/api/fin1Api.js';

const INP = 'mt-1 w-full h-8 px-2.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs';

export function HrAccrualsWorkspace({ payroll = [], currentUser = null, currencyDisplay = 'YER', showToast }) {
  const { isAdmin, isAccountant } = resolveRoleFlags(getActiveStoredUser(currentUser)?.role);
  const authorized = isAdmin || isAccountant;

  const [periodKey, setPeriodKey] = useState(() => getLocalMonthIso());
  const [balances, setBalances] = useState(null);
  const [entries, setEntries] = useState([]);
  const [payslipId, setPayslipId] = useState('');
  const [payslip, setPayslip] = useState(null);
  const [settleEmp, setSettleEmp] = useState(null);
  const [settleForm, setSettleForm] = useState({
    settlement_type: 'EOSB_FINAL', date: getLocalTodayIso(), cash_account_id: '',
    payment_method: 'Cash', leave_days: '', offset_advances: true, include_leave: true, deactivate_employee: true, notes: '',
  });
  const [busy, setBusy] = useState(false);

  const loadAll = useCallback(async () => {
    if (!authorized) return;
    setBusy(true);
    try {
      const [balRes, entRes] = await Promise.all([fetchHrProvisionBalances(), fetchHrAccrualEntries()]);
      setBalances(balRes || null);
      setEntries(Array.isArray(entRes) ? entRes : []);
    } catch (err) {
      if (showToast) showToast(err.message || 'تعذر جلب مخصصات الموظفين', 'error');
    } finally { setBusy(false); }
  }, [authorized, showToast]);

  useEffect(() => { loadAll(); }, [loadAll]);

  const handleRunAccruals = async () => {
    setBusy(true);
    try {
      const res = await runMonthlyHrAccrualsApi({ period_key: periodKey });
      if (showToast) showToast(`تم ترحيل مخصصات IAS 19 لشهر ${periodKey} بالقيد ${res?.entry_no || ''}`);
      await loadAll();
    } catch (err) {
      if (showToast) showToast(err.message || 'تعذر تشغيل استحقاق المخصصات', 'error');
    } finally { setBusy(false); }
  };

  const handleSettle = async (e) => {
    e.preventDefault();
    if (!settleEmp) return;
    setBusy(true);
    try {
      const payload = {
        employee_id: settleEmp.employee_id,
        settlement_type: settleForm.settlement_type,
        date: settleForm.date,
        cash_account_id: settleForm.cash_account_id || undefined,
        payment_method: settleForm.payment_method,
        offset_advances: settleForm.offset_advances,
        include_leave: settleForm.include_leave,
        deactivate_employee: settleForm.settlement_type === 'EOSB_FINAL' ? settleForm.deactivate_employee : false,
        notes: settleForm.notes,
        ...(settleForm.settlement_type === 'LEAVE_ENCASHMENT' && settleForm.leave_days ? { leave_days: Number(settleForm.leave_days) } : {}),
      };
      const res = await settleHrBenefitsApi(payload);
      if (showToast) showToast(`تمت التصفية بنجاح  القيد: ${res?.entry_no || ''} | صافي الصرف: ${formatFinNum(res?.net_cash_paid || 0)}`);
      setSettleEmp(null);
      await loadAll();
    } catch (err) {
      if (showToast) showToast(err.message || 'تعذر تنفيذ التصفية', 'error');
    } finally { setBusy(false); }
  };

  const handleVerifyPayslip = async (e) => {
    e.preventDefault();
    if (!payslipId.trim()) return;
    setBusy(true);
    try {
      const res = await fetchLockedPayslip(payslipId.trim());
      setPayslip(res || null);
      if (showToast) showToast(res?.integrity_valid ? 'قسيمة الراتب المقفلة سليمة ومتطابقة SHA-256' : 'تحذير: عدم تطابق بصمة قسيمة الراتب!', res?.integrity_valid ? 'success' : 'error');
    } catch (err) {
      setPayslip(null);
      if (showToast) showToast(err.message || 'تعذر العثور على قسيمة الراتب', 'error');
    } finally { setBusy(false); }
  };

  if (!authorized) {
    return <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-rose-200 text-center text-xs font-bold text-rose-600">وصول محصور بالإدارة والمحاسبة فقط.</div>;
  }

  const sum = balances?.summary || {};
  const balCols = [
    { key: 'name', header: 'الموظف', render: (r) => <div><div className="font-bold">{r.name}</div><div className="text-[10px] text-slate-400">{r.role}  {r.status}</div></div> },
    { key: 'salary', header: 'الراتب', numeric: true, render: (r) => `${formatFinNum(r.salary)} ${r.currency || currencyDisplay}` },
    { key: 'eosb_accrued_balance', header: 'مخصص نهاية الخدمة (205)', numeric: true, render: (r) => formatFinNum(r.eosb_accrued_balance) },
    { key: 'leave_accrued_days', header: 'أيام الإجازة', numeric: true, render: (r) => `${formatFinNum(r.leave_accrued_days)} يوم` },
    { key: 'leave_accrued_balance', header: 'مخصص الإجازات (206)', numeric: true, render: (r) => formatFinNum(r.leave_accrued_balance) },
    {
      key: 'act', header: 'تصفية',
      render: (r) => (
        <button type="button" onClick={() => { setSettleEmp(r); setSettleForm((p) => ({ ...p, leave_days: String(r.leave_accrued_days || '') })); }} className="h-6 px-2.5 rounded-full text-[10px] font-bold bg-rose-50 text-rose-700 border border-rose-200 cursor-pointer">
          تصفية مستحقات
        </button>
      ),
    },
  ];
  const entCols = [
    { key: 'period_key', header: 'الفترة', mono: true },
    { key: 'employee_name', header: 'الموظف' },
    { key: 'accrual_type', header: 'النوع', mono: true },
    { key: 'entry_kind', header: 'الحركة', mono: true },
    { key: 'days_delta', header: 'تغير الأيام', numeric: true, render: (r) => formatFinNum(r.days_delta) },
    { key: 'amount_base', header: 'المبلغ الأساسي', numeric: true, render: (r) => formatFinNum(r.amount_base) },
    { key: 'journal_entry_id', header: 'القيد', mono: true },
  ];

  return (
    <div className="space-y-3 animate-fadeIn" dir="rtl">
      <div className="bg-white dark:bg-[#111C38] border border-slate-200 dark:border-slate-800 rounded-2xl p-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2 text-xs font-bold">
          <span>فترة استحقاق IAS 19:</span>
          <input type="month" dir="ltr" value={periodKey} onChange={(e) => setPeriodKey(e.target.value)} className="h-8 px-2.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 font-mono text-xs" />
        </div>
        <div className="flex items-center gap-1.5">
          <button type="button" disabled={busy} onClick={handleRunAccruals} className="h-8 px-3.5 rounded-full text-[11px] font-bold bg-rose-600 text-white cursor-pointer disabled:opacity-50">ترحيل استحقاق الشهر ({periodKey})</button>
          <button type="button" disabled={busy} onClick={loadAll} className="h-8 px-3 rounded-full text-[11px] font-bold border border-slate-200 dark:border-slate-700 cursor-pointer">تحديث</button>
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5">
        <KpiCard label="إجمالي مخصص نهاية الخدمة" value={formatFinNum(sum.total_eosb_provision || 0)} unit={currencyDisplay} ltr />
        <KpiCard label="إجمالي مخصص الإجازات" value={formatFinNum(sum.total_leave_provision || 0)} unit={currencyDisplay} tone="sky" ltr />
        <KpiCard label="إجمالي المخصصات المتراكمة" value={formatFinNum(sum.total_combined_provision || 0)} unit={currencyDisplay} tone="amber" ltr />
        <KpiCard label="الموظفون المشمولون" value={String(sum.employee_count || 0)} tone="emerald" ltr />
      </div>

      <div className="bg-white dark:bg-[#111C38] border border-slate-200 dark:border-slate-800 rounded-2xl p-3 overflow-x-auto">
        <DataTable columns={balCols} rows={balances?.employees || []} rowKey="employee_id" emptyMessage="لا توجد أرصدة مخصصات مسجلة" />
      </div>

      <div className="bg-white dark:bg-[#111C38] border border-slate-200 dark:border-slate-800 rounded-2xl p-3 space-y-2.5">
        <form onSubmit={handleVerifyPayslip} className="flex flex-wrap items-end gap-2 text-[11px] font-bold">
          <label className="flex-1 min-w-[220px]">التحقق التشفيري من قسيمة راتب مقفلة (SHA-256 Payslip ID)
            <input list="hr-payslip-ids" value={payslipId} onChange={(e) => setPayslipId(e.target.value)} placeholder="أدخل معرّف بند المسير (item_id)..." className={`${INP} font-mono`} required />
            <datalist id="hr-payslip-ids">
              {(payroll || []).slice(0, 80).map((p) => <option key={p.id} value={p.id}>{p.empName || p.employee_name || p.id} ({p.month || ''})</option>)}
            </datalist>
          </label>
          <button type="submit" disabled={busy} className="h-8 px-4 rounded-lg text-xs font-bold bg-slate-800 dark:bg-slate-700 text-white cursor-pointer disabled:opacity-50">فحص القسيمة</button>
        </form>
        {payslip && (
          <div className={`p-3 rounded-xl border text-xs space-y-1 ${payslip.integrity_valid ? 'bg-emerald-50/70 dark:bg-emerald-950/30 border-emerald-200 dark:border-emerald-800' : 'bg-rose-50/70 dark:bg-rose-950/30 border-rose-200 dark:border-rose-800'}`}>
            <div className="font-extrabold">{payslip.employee_name}  شهر {payslip.month} | الصافي: <span className="font-mono">{payslip.snapshot?.net_payable}</span> | الحالة: {payslip.integrity_valid ? 'سليمة ومتطابقة 100%' : 'تحذير: عدم تطابق'}</div>
            <div dir="ltr" className="font-mono text-[10px] break-all text-slate-600 dark:text-slate-300">SHA-256: {payslip.payslip_hash}</div>
          </div>
        )}
      </div>

      <div className="bg-white dark:bg-[#111C38] border border-slate-200 dark:border-slate-800 rounded-2xl p-3 space-y-2 overflow-x-auto">
        <div className="text-xs font-extrabold">سجل قيود الاستحقاقات والتصفيات (IAS 19 Ledger)</div>
        <DataTable columns={entCols} rows={entries} rowKey="id" emptyMessage="لا توجد حركات مخصصات مرحّلة بعد" />
      </div>

      <AppModal isOpen={Boolean(settleEmp)} onClose={() => setSettleEmp(null)} variant="portal" size="md" hideHeader>
        <div className="px-5 py-3 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
          <h3 className="text-xs font-extrabold">تصفية مستحقات الموظف  {settleEmp?.name}</h3>
          <button type="button" onClick={() => setSettleEmp(null)} className="w-7 h-7 rounded-full border border-slate-200 dark:border-slate-700 text-xs cursor-pointer"></button>
        </div>
        <form onSubmit={handleSettle} className="p-4 space-y-3 text-xs font-bold" dir="rtl">
          <div className="grid grid-cols-2 gap-2">
            <label>نوع التصفية
              <select value={settleForm.settlement_type} onChange={(e) => setSettleForm({ ...settleForm, settlement_type: e.target.value })} className={INP}>
                <option value="EOSB_FINAL">تصفية نهائية (نهاية خدمة + إجازات)</option>
                <option value="LEAVE_ENCASHMENT">صرف بدل إجازة نقدي</option>
              </select>
            </label>
            <label>تاريخ التصفية<input type="date" dir="ltr" value={settleForm.date} onChange={(e) => setSettleForm({ ...settleForm, date: e.target.value })} className={`${INP} font-mono`} required /></label>
          </div>
          {settleForm.settlement_type === 'LEAVE_ENCASHMENT' && (
            <label className="block">عدد أيام الإجازة المطلوب صرفها (المتاح: {formatFinNum(settleEmp?.leave_accrued_days || 0)})
              <input type="number" step="0.01" min="0.01" dir="ltr" value={settleForm.leave_days} onChange={(e) => setSettleForm({ ...settleForm, leave_days: e.target.value })} className={`${INP} font-mono`} required />
            </label>
          )}
          <label className="block">الصندوق / الخزينة المنصرف منها
            <TreasuryAccountSelect value={settleForm.cash_account_id} onChange={(v) => setSettleForm({ ...settleForm, cash_account_id: v })} mode="all" currency={currencyDisplay || 'YER'} className={INP} />
          </label>
          <div className="flex flex-wrap gap-3 text-[11px]">
            <label className="flex items-center gap-1.5 cursor-pointer"><input type="checkbox" checked={settleForm.offset_advances} onChange={(e) => setSettleForm({ ...settleForm, offset_advances: e.target.checked })} /><span>مقاصة السلف القائمة (FIFO)</span></label>
            {settleForm.settlement_type === 'EOSB_FINAL' && (
              <label className="flex items-center gap-1.5 cursor-pointer"><input type="checkbox" checked={settleForm.deactivate_employee} onChange={(e) => setSettleForm({ ...settleForm, deactivate_employee: e.target.checked })} /><span>إنهاء خدمة الموظف</span></label>
            )}
          </div>
          <label className="block">ملاحظات<input value={settleForm.notes} onChange={(e) => setSettleForm({ ...settleForm, notes: e.target.value })} className={INP} /></label>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setSettleEmp(null)} className="h-8 px-4 rounded-full border border-slate-200 dark:border-slate-700 cursor-pointer">إلغاء</button>
            <button type="submit" disabled={busy} className="h-8 px-5 rounded-full bg-rose-600 text-white cursor-pointer disabled:opacity-50">تأكيد التصفية والترحيل</button>
          </div>
        </form>
      </AppModal>
    </div>
  );
}

export default HrAccrualsWorkspace;
