import React, { useState } from 'react';
import { JobRolesService, jobRolesAPI } from '../../../services/api/jobRolesApi.js';

export function AddRoleModal({ isOpen, onClose, onRoleAdded, showToast }) {
  const [roleName, setRoleName] = useState('');
  const [deptName, setDeptName] = useState('المعمل والإنتاج');
  const [isProduction, setIsProduction] = useState(true);
  const [isSaving, setIsSaving] = useState(false);

  if (!isOpen) return null;

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!roleName.trim()) return;
    setIsSaving(true);
    try {
      const api = JobRolesService || jobRolesAPI;
      const res = await api.addJobRole({ role_name: roleName.trim(), department: deptName.trim() || 'المعمل والإنتاج', is_production: Boolean(isProduction) });
      showToast && showToast(`تمت إضافة المسمى الوظيفي (${roleName}) بنجاح`, 'success');
      onRoleAdded && onRoleAdded(res);
      setRoleName('');
      onClose();
    } catch (err) {
      showToast && showToast(err.message || 'حدث خطأ أثناء حفظ المسمى الوظيفي', 'error');
    } finally { setIsSaving(false); }
  };

  const inputCls = 'w-full h-9 px-3 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-[#0F172A] text-slate-900 dark:text-white text-xs font-medium outline-none transition';
  const labelCls = 'block text-[11px] font-bold text-slate-700 dark:text-slate-300 mb-1';

  return (
    <div className="fixed inset-0 z-60 flex items-center justify-center p-4 bg-slate-900/50 dark:bg-slate-950/80 backdrop-blur-xs select-none" dir="rtl">
      <div className="lp-crm-portal-card w-full max-w-md bg-white dark:bg-[#111C38] border border-slate-200 dark:border-slate-700 rounded-[24px] shadow-2xl overflow-hidden text-right animate-fadeIn">
        <div className="lp-crm-portal-header px-5 py-3 flex items-center justify-between border-b border-slate-200 dark:border-slate-800">
          <div className="flex items-center gap-2">
            <span className="lp-mini-medallion w-6 h-6 rounded-full flex items-center justify-center shrink-0">
              <svg className="w-3 h-3" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2.2" d="M12 4v16m8-8H4" /></svg>
            </span>
            <h4 className="font-extrabold text-xs text-slate-900 dark:text-white">إضافة مسمى وظيفي أو تخصص إنتاجي</h4>
          </div>
          <button type="button" onClick={onClose} className="lp-crm-btn-secondary no-lift w-6.5 h-6.5 rounded-full border border-slate-200 dark:border-slate-700 flex items-center justify-center cursor-pointer text-xs">✕</button>
        </div>

        <form onSubmit={handleSubmit} className="p-4 space-y-3">
          <div>
            <label className={labelCls}>اسم المسمى الوظيفي <span className="text-rose-500">*</span></label>
            <input type="text" value={roleName} onChange={(e) => setRoleName(e.target.value)} placeholder="مثال: مصممة باترون، فني تطريز..." required className={inputCls} />
          </div>
          <div>
            <label className={labelCls}>القسم التابع له</label>
            <input type="text" value={deptName} onChange={(e) => setDeptName(e.target.value)} placeholder="مثال: المعمل والإنتاج، الإدارة..." className={inputCls} />
          </div>
          <div className="lp-crm-section-box p-2.5 rounded-2xl bg-slate-50 dark:bg-slate-900/80 border border-slate-200 dark:border-slate-800 space-y-1.5">
            <label className={labelCls + ' mb-0'}>تصنيف طبيعة العمل</label>
            <div className="grid grid-cols-2 gap-2 text-xs">
              <button type="button" onClick={() => setIsProduction(true)} className={`p-2 rounded-xl border text-right transition cursor-pointer flex flex-col gap-0.5 ${isProduction ? 'lp-brand-active bg-rose-50 text-rose-800 border-rose-300 dark:bg-pink-950/60 dark:border-pink-500 dark:text-pink-200' : 'bg-white dark:bg-slate-950/40 border-slate-200 dark:border-slate-800 text-slate-600 dark:text-slate-400'}`}>
                <span className="font-extrabold text-[11px]">تخصص إنتاجي</span>
                <span className="text-[9.5px] opacity-80">مرتبط بتسعيرة BOM</span>
              </button>
              <button type="button" onClick={() => setIsProduction(false)} className={`p-2 rounded-xl border text-right transition cursor-pointer flex flex-col gap-0.5 ${!isProduction ? 'lp-brand-active bg-rose-50 text-rose-800 border-rose-300 dark:bg-cyan-950/60 dark:border-cyan-500 dark:text-cyan-200' : 'bg-white dark:bg-slate-950/40 border-slate-200 dark:border-slate-800 text-slate-600 dark:text-slate-400'}`}>
                <span className="font-extrabold text-[11px]">وظيفة إدارية</span>
                <span className="text-[9.5px] opacity-80">وظيفة إشرافية ومساندة</span>
              </button>
            </div>
          </div>

          <div className="pt-2 flex items-center justify-end gap-2 border-t border-slate-200 dark:border-slate-800">
            <button type="button" onClick={onClose} className="lp-crm-btn-secondary no-lift h-8 px-4 rounded-full border border-slate-200 dark:border-slate-700 font-bold text-xs cursor-pointer">إلغاء</button>
            <button type="submit" disabled={isSaving || !roleName.trim()} className="lp-brand-cta no-lift h-8 px-5 rounded-full font-bold text-xs cursor-pointer disabled:opacity-50">{isSaving ? 'جارٍ الحفظ...' : 'إضافة وتفعيل'}</button>
          </div>
        </form>
      </div>
    </div>
  );
}
export default AddRoleModal;
