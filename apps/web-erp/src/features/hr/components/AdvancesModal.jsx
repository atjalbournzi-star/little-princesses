import { apiFetch } from '../../../services/api/apiClient.js';
import React from 'react';
import { TreasuryAccountSelect } from '../../../components/shared/TreasuryAccountSelect.jsx';

export function AdvancesModal({
  isOpen, onClose, onSubmitAdvance, employees = [],
  advanceEmp, setAdvanceEmp, advanceAmount, setAdvanceAmount,
  advanceBox, setAdvanceBox, advanceNotes, setAdvanceNotes, submittingAdvance, showToast
}) {
  const [loading, setLoading] = React.useState(false);
  if (!isOpen) return null;

  const inputCls = 'w-full h-9 px-3 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-[#0F172A] text-slate-900 dark:text-white text-xs font-medium placeholder:text-slate-400 outline-none transition';
  const labelCls = 'block text-[11px] font-bold text-slate-700 dark:text-slate-300 mb-1';

  const handleAdvanceSubmit = async (e) => {
    e.preventDefault();
    const amt = parseFloat(advanceAmount);
    if (!advanceEmp || !amt || amt <= 0) {
      showToast && showToast('يرجى تحديد الموظف وإدخال مبلغ سلفة صحيح', 'error');
      return;
    }
    setLoading(true);
    try {
      const empObj = employees.find((emp) => emp.id === advanceEmp || emp.name === advanceEmp);
      const selectedEmployeeId = empObj ? empObj.id : advanceEmp;
      const employeeName = empObj ? empObj.name : advanceEmp;
      const notes = advanceNotes || `سلفة نقدية للموظف ${employeeName}`;
      let ok = false;
      if (typeof onSubmitAdvance === 'function') {
        ok = await onSubmitAdvance(e);
      } else {
        const res = await apiFetch('/api/hr/employees/advance', {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ emp_id: selectedEmployeeId, emp_name: employeeName, amount: amt, currency: 'YER', account_id: advanceBox || 'ACC-101-1', notes })
        }).then((r) => r.json());
        if (res?.success) { ok = true; showToast && showToast(res.message || 'تم صرف السلفة وتقييدها بنجاح', 'success'); }
        else throw new Error(res?.error || 'فشل في حفظ السلفة');
      }
      if (ok !== false) {
        setAdvanceAmount && setAdvanceAmount('');
        setAdvanceNotes && setAdvanceNotes('');
        onClose && onClose();
      }
    } catch (error) {
      showToast && showToast(error.message || 'فشل في حفظ السلفة النقدية', 'error');
    } finally { setLoading(false); }
  };

  const isBusy = loading || submittingAdvance;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/50 dark:bg-slate-950/80 backdrop-blur-xs select-none" dir="rtl">
      <div className="lp-crm-portal-card w-full max-w-lg bg-white dark:bg-[#111C38] border border-slate-200 dark:border-slate-700 rounded-[24px] shadow-2xl overflow-hidden flex flex-col text-right animate-fadeIn">
        <div className="lp-crm-portal-header px-5 py-3.5 flex items-center justify-between border-b border-slate-200 dark:border-slate-800 shrink-0">
          <div className="flex items-center gap-2.5">
            <span className="lp-mini-medallion w-7 h-7 rounded-full flex items-center justify-center shrink-0">
              <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}><rect x="2" y="6" width="20" height="12" rx="2" /><circle cx="12" cy="12" r="2" /></svg>
            </span>
            <h3 className="font-extrabold text-sm text-slate-900 dark:text-white">صرف سلفة نقدية للعاملين</h3>
          </div>
          <button type="button" onClick={onClose} className="lp-crm-btn-secondary no-lift w-7 h-7 rounded-full border border-slate-200 dark:border-slate-700 flex items-center justify-center cursor-pointer text-xs">✕</button>
        </div>

        <form onSubmit={handleAdvanceSubmit} className="flex flex-col">
          <div className="p-5 space-y-3.5">
            <div>
              <label className={labelCls}>الموظف المستفيد <span className="text-rose-500">*</span></label>
              <select value={advanceEmp} onChange={(e) => setAdvanceEmp(e.target.value)} className={inputCls} required>
                <option value="">-- اختر الموظف --</option>
                {employees.filter((e) => e.status === 'نشط').map((emp) => (
                  <option key={emp.id} value={emp.id}>{emp.name} ({emp.role} • {emp.type || 'راتب شهري'})</option>
                ))}
              </select>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-12 gap-3">
              <div className="sm:col-span-4">
                <label className={labelCls}>مبلغ السلفة <span className="text-rose-500">*</span></label>
                <input type="number" min="1" step="any" value={advanceAmount} onChange={(e) => setAdvanceAmount(e.target.value)} required placeholder="0.00" dir="ltr" className={`${inputCls} font-mono font-bold text-emerald-700 dark:text-emerald-400`} />
              </div>
              <div className="sm:col-span-8">
                <label className={labelCls}>الخزينة المنصرف منها <span className="text-rose-500">*</span></label>
                <TreasuryAccountSelect value={advanceBox} onChange={setAdvanceBox} mode="all" currency="ALL" className={inputCls} required />
              </div>
            </div>
            <div>
              <label className={labelCls}>البيان وملاحظات السلفة</label>
              <input type="text" value={advanceNotes} onChange={(e) => setAdvanceNotes(e.target.value)} placeholder="مثال: سلفة نقدية تحت حساب الراتب..." className={inputCls} />
            </div>
            <div className="lp-crm-section-box bg-slate-50 dark:bg-slate-900/80 p-3 rounded-2xl border border-slate-200 dark:border-slate-800 text-[11px] space-y-1">
              <div className="flex justify-between"><span className="text-slate-500 dark:text-slate-400">الطرف المدين:</span><span className="font-bold text-slate-900 dark:text-white">حـ/ سلف وذمم العاملين (ACC-107)</span></div>
              <div className="flex justify-between"><span className="text-slate-500 dark:text-slate-400">الطرف الدائن:</span><span className="font-bold text-slate-900 dark:text-white font-mono">{advanceBox || 'الصندوق المختار'}</span></div>
              <div className="text-[10px] text-emerald-700 dark:text-emerald-400 font-semibold pt-1 border-t border-slate-200 dark:border-slate-800">تُخصم السلفة آلياً عند إصدار مسير رواتب الشهر المحدد.</div>
            </div>
          </div>

          <div className="lp-crm-portal-footer px-5 py-3 flex items-center justify-end gap-2 border-t border-slate-200 dark:border-slate-800">
            <button type="button" onClick={onClose} className="lp-crm-btn-secondary no-lift h-9 px-5 rounded-full border border-slate-200 dark:border-slate-700 font-bold text-xs cursor-pointer">إلغاء</button>
            <button type="submit" disabled={isBusy} className="lp-brand-cta no-lift h-9 px-5 rounded-full font-bold text-xs shadow-xs cursor-pointer disabled:opacity-50">
              {isBusy ? 'جاري ترحيل السند...' : 'صرف السلفة وإصدار السند'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
export const AdvanceModal = AdvancesModal;
export default AdvancesModal;
