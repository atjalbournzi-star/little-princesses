import React from 'react';

export function EmployeeTable({
  employees = [], currencyDisplay = 'YER',
  calculateEmployeeCompletedTasks, toggleEmpStatus, deleteEmp, onEditEmployee, jobRoles = []
}) {
  const prodRolesSet = React.useMemo(() => {
    const set = new Set();
    (jobRoles || []).forEach((r) => { if (r && r.is_production && r.role_name) set.add(r.role_name); });
    return set;
  }, [jobRoles]);

  const isProductionRole = (role) => {
    if (!role) return false;
    return prodRolesSet.size > 0 ? prodRolesSet.has(role) : ['خياط', 'قصاص', 'تشطيب', 'تطريز', 'تغليف'].includes(role);
  };

  if (employees.length === 0) {
    return (
      <div className="lp-crm-portal-card bg-white dark:bg-[#111C38] border border-slate-200 dark:border-slate-800 rounded-[24px] p-10 text-center text-slate-500 dark:text-slate-400 select-none">
        <p className="text-xs font-bold text-slate-800 dark:text-white">لا يوجد موظفون يطابقون معايير البحث والفلترة</p>
        <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-1">تأكد من شروط الفلتر أو أضف موظفاً جديداً.</p>
      </div>
    );
  }

  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-2.5">
      {employees.map((emp) => {
        const isActive = emp.status === 'نشط';
        const activeTasks = emp.active_tasks_count != null ? emp.active_tasks_count : (calculateEmployeeCompletedTasks ? calculateEmployeeCompletedTasks(emp.name, emp) : 0);
        return (
          <div key={emp.id} className="lp-crm-portal-card p-3.5 rounded-[20px] bg-white dark:bg-[#111C38] border border-slate-200 dark:border-slate-800/90 shadow-xs transition relative overflow-hidden flex flex-col justify-between">
            <div className={`absolute top-0 right-0 w-1 h-full ${isActive ? 'bg-emerald-500' : 'bg-rose-500'}`} />
            <div>
              <div className="mb-2 flex items-center justify-between gap-1.5">
                <div className="flex items-center gap-1.5 min-w-0 flex-wrap">
                  <h4 className="font-extrabold text-slate-900 dark:text-white text-xs truncate">{emp.name}</h4>
                  <span className="lp-crm-kpi-chip text-[10px] font-bold bg-rose-50 text-rose-700 border-rose-200 dark:bg-pink-950/60 dark:text-pink-300 dark:border-pink-800/40 px-2 py-0.2 rounded-full border shrink-0">{emp.role}</span>
                  <span className={`text-[9.5px] font-bold px-2 py-0.2 rounded-full border shrink-0 ${isActive ? 'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-300 dark:border-emerald-800/40' : 'bg-rose-50 text-rose-700 border-rose-200 dark:bg-rose-950/60 dark:text-rose-300 dark:border-rose-800/40'}`}>
                    {emp.status}
                  </span>
                </div>
                {isProductionRole(emp.role) && (
                  <div className="lp-crm-kpi-chip text-center bg-slate-50 dark:bg-slate-900/80 px-2 py-0.5 rounded-full border border-slate-200 dark:border-slate-800 shrink-0" title="أوامر التشغيل النشطة">
                    <span className="text-[11px] font-extrabold font-mono" style={{ color: 'var(--lp-ws-medallion-fg)' }}>{activeTasks}</span>
                    <span className="text-[9px] text-slate-500 dark:text-slate-300 mr-1 font-semibold">مهمة</span>
                  </div>
                )}
              </div>

              <div className="grid grid-cols-2 gap-1.5 my-2.5 text-[10.5px]">
                <div className="lp-crm-section-box bg-slate-50 dark:bg-[#0B132B]/70 border border-slate-200/80 dark:border-slate-800/80 rounded-xl p-2 flex flex-col">
                  <span className="text-[9.5px] text-slate-500 dark:text-slate-400 mb-0.5">الهاتف</span>
                  <span dir="ltr" className="text-slate-900 dark:text-white font-mono font-bold truncate text-right">{emp.phone || '—'}</span>
                </div>
                <div className="lp-crm-section-box bg-slate-50 dark:bg-[#0B132B]/70 border border-slate-200/80 dark:border-slate-800/80 rounded-xl p-2 flex flex-col">
                  <span className="text-[9.5px] text-slate-500 dark:text-slate-400 mb-0.5">نظام الدفع</span>
                  <span className="truncate">
                    <span className={`inline-block px-2 py-0.2 rounded-full text-[9.5px] font-bold border ${emp.type === 'بالقطعة' ? 'bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-950/60 dark:text-amber-300 dark:border-amber-800/40' : 'bg-cyan-50 text-cyan-700 border-cyan-200 dark:bg-cyan-950/60 dark:text-cyan-300 dark:border-cyan-800/40'}`}>
                      {emp.type || 'راتب شهري'}
                    </span>
                  </span>
                </div>
                <div className="lp-crm-section-box bg-slate-50 dark:bg-[#0B132B]/70 border border-slate-200/80 dark:border-slate-800/80 rounded-xl p-2 flex flex-col">
                  <span className="text-[9.5px] text-slate-500 dark:text-slate-400 mb-0.5">{emp.type === 'بالقطعة' ? 'نظام الأجر' : 'الراتب الأساسي'}</span>
                  <span className="text-slate-900 dark:text-white font-mono font-bold text-[10.5px] tabular-nums truncate">
                    {emp.type === 'بالقطعة' && !(emp.baseSalary || emp.base_salary) ? (
                      <span className="font-sans text-[10px]" style={{ color: 'var(--lp-ws-medallion-fg)' }}>تسعيرة BOM</span>
                    ) : (
                      <>{(emp.baseSalary || emp.base_salary || 0).toLocaleString('en-US')} <span className="text-[9px] text-slate-400 font-sans">{currencyDisplay}</span></>
                    )}
                  </span>
                </div>
                <div className="lp-crm-section-box bg-slate-50 dark:bg-[#0B132B]/70 border border-slate-200/80 dark:border-slate-800/80 rounded-xl p-2 flex flex-col">
                  <span className="text-[9.5px] text-slate-500 dark:text-slate-400 mb-0.5">تاريخ التعيين</span>
                  <span className="text-slate-900 dark:text-white font-mono font-bold text-[10px] truncate">{emp.hireDate || emp.hire_date || '—'}</span>
                </div>
              </div>
            </div>

            <div className="flex items-center gap-1.5 pt-2.5 border-t border-slate-200/70 dark:border-slate-800/80">
              {onEditEmployee && (
                <button type="button" onClick={() => onEditEmployee(emp)} className="lp-crm-btn-secondary no-lift h-7 px-2.5 flex-1 bg-white dark:bg-slate-800/90 border border-slate-200 dark:border-slate-700 rounded-full text-[10.5px] font-bold text-slate-700 dark:text-white transition cursor-pointer flex items-center justify-center gap-1">
                  <svg className="w-3 h-3" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M15.232 5.232l3.536 3.536m-2.036-5.036a2.5 2.5 0 113.536 3.536L6.5 21.036H3v-3.572L16.732 3.732z" /></svg>
                  <span>تعديل</span>
                </button>
              )}
              <button type="button" onClick={() => toggleEmpStatus(emp.id)} className={`no-lift h-7 px-2.5 flex-1 border rounded-full text-[10.5px] font-bold transition cursor-pointer flex items-center justify-center ${isActive ? 'lp-crm-btn-secondary bg-white dark:bg-slate-800/90 border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-200' : 'bg-emerald-50 hover:bg-emerald-100 dark:bg-emerald-950/50 border-emerald-200 dark:border-emerald-800/50 text-emerald-700 dark:text-emerald-300'}`}>
                {isActive ? 'إيقاف مؤقت' : 'تنشيط'}
              </button>
              <button type="button" onClick={() => deleteEmp(emp.id)} title="حذف الموظف نهائياً" className="w-7 h-7 shrink-0 rounded-full flex items-center justify-center bg-rose-50 hover:bg-rose-100 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800/40 text-rose-600 dark:text-rose-400 transition cursor-pointer">
                <svg className="w-3 h-3" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" /></svg>
              </button>
            </div>
          </div>
        );
      })}
    </div>
  );
}
export const EmployeeList = EmployeeTable;
export default EmployeeTable;
