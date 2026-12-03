import React, { useState, useEffect, useMemo } from 'react';
import { AddRoleModal } from './AddRoleModal.jsx';
import { JobRolesService } from '../../../services/api/jobRolesApi.js';

export function EmployeeModal({
  isOpen, onClose, onSave, editingEmployee = null, currencyDisplay = 'YER',
  jobRoles = [], onAddNewRole = null, showToast = null
}) {
  const [empName, setEmpName] = useState('');
  const [empRole, setEmpRole] = useState('خياط');
  const [empType, setEmpType] = useState('راتب شهري');
  const [empSalary, setEmpSalary] = useState('');
  const [empPhone, setEmpPhone] = useState('');
  const [empDate, setEmpDate] = useState(new Date().toISOString().split('T')[0]);
  const [empStatus, setEmpStatus] = useState('نشط');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [showAddRoleModal, setShowAddRoleModal] = useState(false);
  const [localRoles, setLocalRoles] = useState([]);

  useEffect(() => {
    if (jobRoles && jobRoles.length > 0) setLocalRoles(jobRoles);
    else if (JobRolesService?.getJobRoles) JobRolesService.getJobRoles().then((r) => { if (r?.length) setLocalRoles(r); });
  }, [jobRoles, isOpen]);

  const activeRoles = useMemo(() => {
    const list = localRoles.length > 0 ? localRoles : (jobRoles.length > 0 ? jobRoles : []);
    if (empRole && !list.some((r) => r.role_name === empRole)) {
      return [...list, { role_name: empRole, display_name: empRole, is_production: false }];
    }
    return list;
  }, [localRoles, jobRoles, empRole]);

  useEffect(() => {
    setIsSubmitting(false);
    if (editingEmployee) {
      setEmpName(editingEmployee.name || '');
      setEmpRole(editingEmployee.role || 'خياط');
      setEmpType(editingEmployee.type || 'راتب شهري');
      setEmpSalary(editingEmployee.baseSalary || editingEmployee.base_salary || '');
      setEmpPhone(editingEmployee.phone || '');
      setEmpDate(editingEmployee.hireDate || editingEmployee.hire_date || new Date().toISOString().split('T')[0]);
      setEmpStatus(editingEmployee.status || 'نشط');
    } else {
      setEmpName('');
      setEmpRole(activeRoles[0]?.role_name || 'خياط');
      setEmpType('راتب شهري');
      setEmpSalary('');
      setEmpPhone('');
      setEmpDate(new Date().toISOString().split('T')[0]);
      setEmpStatus('نشط');
    }
  }, [editingEmployee, isOpen]);

  if (!isOpen) return null;

  const inputCls = 'w-full h-9 px-3 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-[#0F172A] text-slate-900 dark:text-white text-xs font-medium outline-none transition';
  const labelCls = 'block text-[11px] font-bold text-slate-700 dark:text-slate-300 mb-1';

  const handleRoleAdded = (newRole) => {
    setLocalRoles((prev) => [...prev.filter((r) => r.role_name !== newRole.role_name), newRole]);
    setEmpRole(newRole.role_name);
    onAddNewRole && onAddNewRole(newRole);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (isSubmitting) return;
    setIsSubmitting(true);
    try {
      await onSave(e, {
        id: editingEmployee ? editingEmployee.id : null,
        empName, empRole, empType,
        empSalary: empType === 'بالقطعة' ? (empSalary || 0) : empSalary,
        empPhone, empDate, empStatus, resetForm: onClose
      });
    } finally { setIsSubmitting(false); }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/50 dark:bg-slate-950/80 backdrop-blur-xs select-none" dir="rtl">
      <div className="lp-crm-portal-card w-full max-w-xl bg-white dark:bg-[#111C38] border border-slate-200 dark:border-slate-700 rounded-[24px] shadow-2xl overflow-hidden flex flex-col max-h-[90vh] text-right animate-fadeIn">
        <div className="lp-crm-portal-header px-5 py-3.5 flex items-center justify-between border-b border-slate-200 dark:border-slate-800 shrink-0">
          <div className="flex items-center gap-2.5">
            <span className="lp-mini-medallion w-7 h-7 rounded-full flex items-center justify-center shrink-0">
              <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z" /></svg>
            </span>
            <h3 className="font-extrabold text-sm text-slate-900 dark:text-white">{editingEmployee ? 'تعديل بيانات الموظف والعقد' : 'إضافة موظف أو فني جديد'}</h3>
          </div>
          <button type="button" onClick={onClose} className="lp-crm-btn-secondary no-lift w-7 h-7 rounded-full border border-slate-200 dark:border-slate-700 flex items-center justify-center text-xs cursor-pointer">✕</button>
        </div>

        <form onSubmit={handleSubmit} className="flex flex-col flex-1 min-h-0">
          <div className="p-5 space-y-3.5 overflow-y-auto custom-scrollbar flex-1">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className={labelCls}>الاسم الرباعي <span className="text-rose-500">*</span></label>
                <input type="text" value={empName} onChange={(e) => setEmpName(e.target.value)} required className={inputCls} />
              </div>
              <div>
                <label className={labelCls}>رقم الهاتف</label>
                <input type="tel" value={empPhone} onChange={(e) => setEmpPhone(e.target.value)} className={`${inputCls} font-mono`} dir="ltr" />
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className={labelCls}>نظام الدفع</label>
                <select value={empType} onChange={(e) => setEmpType(e.target.value)} className={`${inputCls} cursor-pointer`}>
                  <option value="راتب شهري">راتب شهري ثابت</option>
                  <option value="بالقطعة">أجر بالقطعة / بالإنتاج (BOM)</option>
                </select>
              </div>
              <div>
                <div className="flex items-center justify-between mb-1">
                  <label className={labelCls + ' mb-0'}>المسمى والتخصص الفني</label>
                  <button type="button" onClick={() => setShowAddRoleModal(true)} className="lp-crm-btn-secondary no-lift px-2 py-0.2 rounded-full border border-slate-200 dark:border-slate-700 text-[10px] font-bold cursor-pointer">+ مسمى جديد</button>
                </div>
                <select value={empRole} onChange={(e) => setEmpRole(e.target.value)} className={`${inputCls} cursor-pointer`}>
                  {activeRoles.map((r) => (
                    <option key={r.role_code || r.role_key || r.role_name} value={r.role_name}>
                      {r.display_name || r.role_name} ({r.is_production ? 'إنتاجي' : 'إداري'})
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className={labelCls}>{empType === 'راتب شهري' ? `الراتب الأساسي (${currencyDisplay}) *` : 'نظام الاستحقاق المالي'}</label>
                {empType === 'راتب شهري' ? (
                  <input type="number" min="0" step="any" value={empSalary} onChange={(e) => setEmpSalary(e.target.value)} required className={`${inputCls} font-mono font-bold`} dir="ltr" />
                ) : (
                  <div className="lp-crm-section-box w-full h-9 px-3 rounded-xl border border-slate-200 dark:border-pink-500/40 bg-rose-50/50 dark:bg-pink-950/20 text-[11px] font-bold flex items-center justify-between" style={{ color: 'var(--lp-ws-medallion-fg)' }}>
                    <span>تسعيرة BOM من الموديل</span>
                    <span className="text-[10px] opacity-80">تلقائي</span>
                  </div>
                )}
              </div>
              <div>
                <label className={labelCls}>تاريخ التعيين</label>
                <input type="date" lang="en-GB" dir="ltr" value={empDate} onChange={(e) => setEmpDate(e.target.value)} className={inputCls} />
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className={labelCls}>حالة الموظف</label>
                <select value={empStatus} onChange={(e) => setEmpStatus(e.target.value)} className={inputCls}>
                  <option value="نشط">نشط</option>
                  <option value="موقوف">موقوف مؤقتاً</option>
                </select>
              </div>
              <div className="flex items-end">
                <div className="lp-crm-section-box w-full h-9 px-3 rounded-xl bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800 flex items-center justify-between text-xs">
                  <span className="text-slate-500 dark:text-slate-400 font-semibold">عملة العقد:</span>
                  <span className="font-mono font-extrabold" style={{ color: 'var(--lp-ws-medallion-fg)' }}>{currencyDisplay}</span>
                </div>
              </div>
            </div>
          </div>

          <div className="lp-crm-portal-footer px-5 py-3 flex items-center justify-end gap-2 border-t border-slate-200 dark:border-slate-800 shrink-0">
            <button type="button" onClick={onClose} className="lp-crm-btn-secondary no-lift h-9 px-5 rounded-full border border-slate-200 dark:border-slate-700 font-bold text-xs cursor-pointer">إلغاء</button>
            <button type="submit" disabled={isSubmitting} className="lp-brand-cta no-lift h-9 px-6 rounded-full font-bold text-xs shadow-xs cursor-pointer disabled:opacity-60">
              {isSubmitting ? 'جارٍ الحفظ...' : (editingEmployee ? 'تحديث البيانات' : 'حفظ الموظف')}
            </button>
          </div>
        </form>
      </div>

      <AddRoleModal isOpen={showAddRoleModal} onClose={() => setShowAddRoleModal(false)} onRoleAdded={handleRoleAdded} showToast={showToast} />
    </div>
  );
}
export default EmployeeModal;
