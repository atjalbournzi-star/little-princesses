import React from 'react';
import { TreasuryAccountSelect } from '../../../components/shared/TreasuryAccountSelect.jsx';

// AdvancesModal.jsx - نافذة إدارة وتسجيل السلف وتفاصيل أقساطها المقتطعة
export function AdvancesModal({
  isOpen, onClose, onSubmitAdvance, employees = [],
  advanceEmp, setAdvanceEmp, advanceAmount, setAdvanceAmount,
  advanceBox, setAdvanceBox, advanceNotes, setAdvanceNotes, submittingAdvance, onSuccess, showToast
}) {
  const [loading, setLoading] = React.useState(false);
  if (!isOpen) return null;

  const inputCls = "w-full h-8 px-2.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-[#0F172A] text-slate-900 dark:text-white text-xs font-medium placeholder:text-slate-400 dark:placeholder:text-slate-500 focus:border-pink-500 outline-none transition";
  const labelCls = "block text-[11px] font-bold text-slate-700 dark:text-slate-300 mb-0.5";

  const handleAdvanceSubmit = async (e) => {
    e.preventDefault();
    const amt = parseFloat(advanceAmount);
    if (!advanceEmp || !amt || amt <= 0) {
      if (typeof showToast === 'function') showToast('يرجى تحديد الموظف وإدخال مبلغ سلفة صحيح ⚠️', 'error');
      return;
    }
    setLoading(true);
    try {
      const empObj = employees.find(emp => emp.id === advanceEmp || emp.name === advanceEmp);
      const selectedEmployeeId = empObj ? empObj.id : advanceEmp;
      const employeeName = empObj ? empObj.name : advanceEmp;
      const notes = advanceNotes || `سلفة نقدية للموظف ${employeeName}`;
      
      let ok = false;
      if (typeof onSubmitAdvance === 'function') {
        ok = await onSubmitAdvance(e);
      } else {
        const res = await fetch('/api/hr/employees/advance', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            emp_id: selectedEmployeeId, emp_name: employeeName, amount: amt,
            currency: 'YER', account_id: advanceBox || 'ACC-101-1', notes: notes
          })
        }).then(r => r.json());
        if (res?.success) {
          ok = true;
          if (typeof showToast === 'function') showToast(res.message || 'تم صرف السلفة وتقييدها بنجاح ✅', 'success');
        } else {
          throw new Error(res?.error || 'فشل في حفظ السلفة');
        }
      }

      if (ok !== false) {
        if (typeof setAdvanceAmount === 'function') setAdvanceAmount('');
        if (typeof setAdvanceNotes === 'function') setAdvanceNotes('');
        if (typeof onClose === 'function') onClose();
      }
    } catch (error) {
      if (typeof showToast === 'function') showToast(error.message || 'فشل في حفظ السلفة النقدية ⚠️', 'error');
    } finally {
      setLoading(false);
    }
  };

  const isBusy = loading || submittingAdvance;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-3 lp-ws-modal-backdrop backdrop-blur-sm select-none" dir="rtl">
      <div className="w-full max-w-lg lp-ws-modal-card rounded-2xl overflow-hidden p-0 flex flex-col select-none text-right animate-scaleUp">
        {/* ترويسة داكنة مدمجة */}
        <div className="lp-ws-modal-header h-10 px-4 flex items-center justify-between shrink-0">
          <div className="flex items-center gap-2">
            <svg className="w-3.5 h-3.5 text-emerald-400 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              <rect x="2" y="6" width="20" height="12" rx="2" /><circle cx="12" cy="12" r="2" /><path d="M6 12h.01M18 12h.01" />
            </svg>
            <h3 className="font-extrabold text-xs">صرف سلفة نقدية للعاملين (Cash Advance)</h3>
          </div>
          <button type="button" onClick={onClose} className="no-lift w-6 h-6 rounded-lg lp-radial-pill-btn flex items-center justify-center transition cursor-pointer">
            <svg className="w-3 h-3" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2.5}><path strokeLinecap="round" strokeLinejoin="round" d="M6 18L18 6M6 6l12 12" /></svg>
          </button>
        </div>

        {/* نموذج تسجيل السلفة المدمج */}
        <form onSubmit={handleAdvanceSubmit} className="p-3 space-y-2 text-right">
          <div>
            <label className={labelCls}>الموظف المستفيد <span className="text-rose-400 font-bold">*</span></label>
            <select value={advanceEmp} onChange={(e) => setAdvanceEmp(e.target.value)} className={inputCls} required>
              <option value="">-- اختر الموظف --</option>
              {employees.filter((e) => e.status === "نشط").map((emp) => (
                <option key={emp.id} value={emp.id}>{emp.name} ({emp.role} • {emp.type || "راتب شهري"})</option>
              ))}
            </select>
          </div>

          <div className="grid grid-cols-2 gap-2">
            <div>
              <label className={labelCls}>مبلغ السلفة <span className="text-rose-400 font-bold">*</span></label>
              <input type="number" min="1" step="any" value={advanceAmount} onChange={(e) => setAdvanceAmount(e.target.value)} required placeholder="0.00" className={`${inputCls} font-mono font-bold text-emerald-400`} />
            </div>
            <div>
              <label className={labelCls}>الخزينة المنصرف منها <span className="text-rose-400 font-bold">*</span></label>
              <TreasuryAccountSelect value={advanceBox} onChange={setAdvanceBox} mode="all" currency="ALL" className={inputCls} required />
            </div>
          </div>

          <div>
            <label className={labelCls}>البيان وملاحظات السلفة</label>
            <input type="text" value={advanceNotes} onChange={(e) => setAdvanceNotes(e.target.value)} placeholder="مثال: سلفة نقدية تحت حساب الراتب..." className={inputCls} />
          </div>

          {/* بوكس الأثر المحاسبي الأنيق */}
          <div className="bg-slate-50 dark:bg-slate-900/80 p-2.5 rounded-xl border border-slate-200 dark:border-slate-800 text-[10.5px] space-y-1">
            <div className="flex justify-between">
              <span className="text-slate-500 dark:text-slate-400">الأثر المحاسبي:</span>
              <span className="font-bold text-slate-900 dark:text-white">من حـ/ سلف وذمم العاملين (ACC-107)</span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-500 dark:text-slate-400">إلى حـ/:</span>
              <span className="font-bold text-slate-900 dark:text-white">الصندوق المنصرف منه ({advanceBox})</span>
            </div>
            <div className="text-[9.5px] text-emerald-700 dark:text-emerald-400 font-semibold pt-1 border-t border-slate-200 dark:border-slate-800 flex items-center gap-1">
              <span>✓</span><span>تُخصم السلفة آلياً عند إصدار مسير رواتب الشهر المحدد.</span>
            </div>
          </div>

          {/* شريط الأزرار السفلي */}
          <div className="pt-2 flex items-center justify-end gap-2 border-t border-slate-200 dark:border-slate-800">
            <button type="button" onClick={onClose} className="h-6.5 px-3 bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 border border-slate-300 dark:border-slate-700 text-slate-700 dark:text-slate-300 dark:hover:text-white font-bold text-xs rounded-md transition cursor-pointer">
              إلغاء
            </button>
            <button type="submit" disabled={isBusy} className="h-6.5 px-3.5 bg-emerald-600 hover:bg-emerald-700 text-white font-bold text-xs rounded-md shadow-xs transition flex items-center justify-center gap-1.5 cursor-pointer disabled:opacity-50">
              <svg className="w-3.5 h-3.5 text-white shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                <rect x="2" y="6" width="20" height="12" rx="2" /><circle cx="12" cy="12" r="2" /><path d="M6 12h.01M18 12h.01" />
              </svg>
              <span>{isBusy ? "جاري ترحيل السند..." : "صرف السلفة وإصدار السند"}</span>
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

export const AdvanceModal = AdvancesModal;

export default AdvancesModal;
