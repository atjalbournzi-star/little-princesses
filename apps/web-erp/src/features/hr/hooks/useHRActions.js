import { apiFetch } from '../../../services/api/apiClient.js';
import React, { useMemo } from 'react';
import { formatApiError } from '../../../services/api/apiCore.js';
import { hrAPI } from '../../../services/api/systemApi.js';
import { CurrencyService } from '../../../services/currencyService.js';
// useHRActions.js - دوال إدارة الموظفين، صرف السلف، الرواتب، واعتماد المستحقات
export function useHRActions({
  employees, setEmployees, payroll, setPayroll, journal, setJournal,
  factory, payrollMonth, bonus, setBonus, deduction, currentPayroll,
  currencyDisplay, showToast, setAdvances, setAdvanceModalOpen,
  setActiveVoucherForPrint, loadTailorSummaries, loadCommissions, commissions, loadAccounts,
}) {
  const activeEmployees = useMemo(() => employees.filter(e => e.status === 'نشط'), [employees]);
  const calculateEmployeeCompletedTasks = (empName, empObj) => {
    if (empObj && empObj.active_tasks_count != null) return Number(empObj.active_tasks_count || 0);
    const emp = employees.find(e => e.name === empName || e.id === empName);
    if (emp && emp.active_tasks_count != null) return Number(emp.active_tasks_count || 0);
    if (!factory) return 0;
    return factory.filter(f => {
      const isAssigned = f.cutter_name === empName || f.tailor === empName || f.tailor_name === empName || f.embroiderer_name === empName || f.finisher_name === empName;
      if (!isAssigned) return false;
      const isDone = ['Completed', 'Delivered', 'مكتمل', 'تم التسليم', 'ملغي'].includes(f.status) || f.stage?.includes('جاهز') || f.stage?.includes('تسليم') || Number(f.progress || 0) >= 100;
      return !isDone;
    }).length;
  };

  const handleSaveEmployee = async (e, { id, empName, empRole, empType, empSalary, empPhone, empDate, empStatus, resetForm }) => {
    if (e) e.preventDefault();
    if (!empName) return showToast("يرجى إدخال اسم الموظف ⚠️", "error");
    if (!empSalary && empType === 'راتب شهري') return showToast("يرجى إدخال الراتب الأساسي ⚠️", "error");
    const numSal = parseFloat(empSalary) || 0;
    const empData = {
      name: empName, full_name: empName, role: empRole, type: empType, employment_type: empType,
      baseSalary: numSal, base_salary: numSal, phone: empPhone, hireDate: empDate, hire_date: empDate, status: empStatus || 'نشط'
    };
    if (id) empData.id = id;
    try {
      let res;
      if (hrAPI && typeof hrAPI.addEmployee === 'function') {
        res = await hrAPI.addEmployee(empData);
      } else if (typeof window.callGAS === 'function') {
        res = await Promise.resolve({ success: false });
      }
      if (res && res.success === false) throw new Error(res.error || res.message || 'تعذر حفظ بيانات الموظف');
      const saved = (res && res.data) ? res.data : res;
      const record = (saved && saved.id) ? { ...empData, ...saved } : empData;
      setEmployees(id ? employees.map(emp => emp.id === id ? { ...emp, ...record } : emp) : [record, ...employees]);
      showToast(id ? "تم تحديث بيانات الموظف بنجاح ✅" : "تم تسجيل الموظف بنجاح 👤");
      if (resetForm) resetForm();
    } catch (err) {
      showToast(formatApiError ? formatApiError(err) : "تعذر حفظ بيانات الموظف بالخادم ⚠️", "error");
    }
  };

  const toggleEmpStatus = async (id) => {
    const emp = employees.find(e => e.id === id);
    if (!emp) return;
    const updated = { ...emp, status: emp.status === 'نشط' ? 'موقوف' : 'نشط' };
    try {
      if (hrAPI?.addEmployee) await hrAPI.addEmployee(updated);
      else if (typeof window.callGAS === 'function') await Promise.resolve({ success: false });
      showToast("تم تحديث حالة الموظف 🔄");
    } catch (err) { showToast("تم التحديث محلياً ⚡"); }
    setEmployees(employees.map(e => e.id === id ? updated : e));
  };

  const deleteEmp = async (id) => {
    if (!confirm("هل أنت متأكد من حذف الموظف نهائياً؟ 🗑️")) return;
    try {
      if (hrAPI?.deleteEmployee) await hrAPI.deleteEmployee(id);
      else if (typeof window.callGAS === 'function') await Promise.resolve({ success: false });
      showToast("تم حذف الموظف 🗑️");
    } catch (err) { showToast("تم الحذف محلياً ⚡"); }
    setEmployees(employees.filter(e => e.id !== id));
  };

  const handleGeneratePayroll = async () => {
    if (activeEmployees.length === 0) return showToast("لا يوجد موظفين نشطين لإصدار رواتبهم ⚠️", "error");
    try {
      if (hrAPI?.calculatePayroll) {
        const calculated = await hrAPI.calculatePayroll(payrollMonth);
        if (calculated?.length > 0) {
          await apiFetch('/api/hr/payroll/batch', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ records: calculated, month: payrollMonth }) });
          const fresh = await hrAPI.getPayroll(payrollMonth);
          setPayroll([...fresh, ...payroll.filter(p => p.month !== payrollMonth)]);
          showToast(`تم احتساب وتحديث مسير رواتب شهر ${payrollMonth} بنجاح 📋`, "success");
          setBonus({}); return;
        }
      }
    } catch (err) { console.warn("Backend calculate payroll error:", err); }

    if (payroll.some(p => p.month === payrollMonth)) return showToast("تم إصدار مسير رواتب لهذا الشهر مسبقاً ⚠️", "error");

    const newRecords = activeEmployees.map((emp, index) => {
      let p = emp.baseSalary || 0, piecesCount = 0, piecesStatement = "";
      if (emp.type === 'بالقطعة' && factory) {
        const tailorTasks = factory.filter(f => (f.tailor === emp.name || f.tailor_name === emp.name || f.cutter_name === emp.name || f.embroiderer_name === emp.name || f.finisher_name === emp.name) && (f.stage === 'تشطيب' || f.stage?.includes('جاهز') || f.stage?.includes('تسليم') || f.stage === 'مكتمل' || (f.progress && Number(f.progress) >= 80)) && (!payrollMonth || f.due_date?.startsWith(payrollMonth)));
        piecesCount = tailorTasks.length;
        p = piecesCount * (emp.baseSalary || 0);
        piecesStatement = tailorTasks.map(t => `- طلب #${t.order_no} / ${t.product || 'بدون اسم'} | الإنجاز: ${t.due_date}`).join('\n');
      }
      const b = bonus[emp.id] ? parseFloat(bonus[emp.id]) : 0;
      const d = deduction[emp.id] ? parseFloat(deduction[emp.id]) : 0;
      return { id: `DRAFT-${emp.id || index}-${payrollMonth}`, month: payrollMonth, empName: emp.name, type: emp.type || 'راتب شهري', baseValue: emp.baseSalary, piecesCount, totalDue: p, deductions: d, bonus: b, netSalary: p + b - d, status: 'معلق', piecesStatement };
    });

    try {
      await Promise.resolve({ success: false });
      setPayroll([...newRecords, ...payroll]);
      showToast("تم توليد مسير الرواتب بنجاح 📋");
      setBonus({});
    } catch (err) {
      setPayroll([...newRecords, ...payroll]);
      showToast("تم حفظ المسير محلياً ⚡");
    }
  };

  const handleSubmitAdvance = async ({ empId, empName, amount, accountId, notes }) => {
    const safeCurr = CurrencyService ? CurrencyService.normalizeCode(currencyDisplay) : (String(currencyDisplay).includes('SAR') ? 'SAR' : (String(currencyDisplay).includes('USD') ? 'USD' : 'YER'));
    const payload = { emp_id: empId, emp_name: empName, amount, currency: safeCurr, account_id: accountId, month: payrollMonth, notes: notes || `سلفة نقدية للموظف ${empName}` };
    const res = await hrAPI.addAdvance(payload);
    if (res?.success) {
      showToast(res.message || "تم صرف السلفة وتقييدها باليومية بنجاح ✅", "success");
      if (hrAPI.getAdvances) {
        const freshAdv = await hrAPI.getAdvances(payrollMonth);
        setAdvances(freshAdv || []);
      }
      if (typeof loadAccounts === 'function') loadAccounts();
      const targetRec = currentPayroll?.records?.find(r => r.empId === empId || r.name === empName);
      if (targetRec) {
        const newDeduction = (targetRec.deduction || 0) + amount;
        const newNet = (targetRec.netSalary || 0) - amount;
        setPayroll(payroll.map(p => (p.id === targetRec.id || p.employee_id === empId) ? { ...p, deductions: newDeduction, netSalary: newNet } : p));
      }
      if (res.voucher) {
        setActiveVoucherForPrint({ voucher_no: res.voucher.voucher_no, date: res.voucher.date, employee_name: res.voucher.employee_name, payment_method: 'نقدي (كاش)', account_id: res.voucher.account_id, pieces_count: 0, entry_no: res.voucher.entry_no, net_amount: res.voucher.amount, currency: res.voucher.currency, title: 'سند صرف سلفة نقدية (Advance Payment Voucher)', created_by: 'أمين الصندوق' });
      }
      return true;
    }
    showToast(res?.error || "فشل تسجيل السلفة ⚠️", "error");
    return false;
  };

  const handlePaySalary = async (record, accountId) => {
    if (!currentPayroll) return;
    const b = bonus[record.empId] ? parseFloat(bonus[record.empId]) : 0;
    const finalBonus = record.bonus + b, finalNet = record.netSalary + b;
    if (finalNet <= 0) {
      showToast("لا يمكن صرف راتب لموظف بصافي مستحق صفر أو أقل ⚠️", "error");
      return;
    }
    try {
      if (hrAPI?.postPayroll) {
        const updatedRecord = { ...record, bonus: finalBonus, netSalary: finalNet, status: 'تم الصرف ✅' };
        const res = await hrAPI.postPayroll({ month: currentPayroll.month, account_id: accountId || undefined, records: [updatedRecord] });
        setPayroll(payroll.map(p => p.id === record.id ? { ...p, status: 'تم الصرف ✅', bonus: finalBonus, netSalary: finalNet } : p));
        const newBonus = { ...bonus }; delete newBonus[record.empId]; setBonus(newBonus);
        showToast(res.message || "تم تسليم الراتب وإنشاء القيد المحاسبي المركب 💸", "success");
        if (res.processed_records?.[0]) {
          const proc = res.processed_records[0];
          setActiveVoucherForPrint({ voucher_no: proc.payment_no, date: proc.date, employee_name: proc.emp_name, payment_method: 'نقدي (كاش)', account_id: proc.account_id || accountId || 'ACC-101-1', pieces_count: record.piecesCount || 0, entry_no: proc.entry_no, net_amount: proc.net, currency: proc.currency || 'YER', title: `سند صرف راتب ومستحقات شهر ${currentPayroll.month}`, created_by: 'المحاسب المالي' });
        }
      } else {
        const res = await apiFetch('/api/hr/payroll/post', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ month: currentPayroll.month, account_id: accountId || undefined, records: [{ ...record, bonus: finalBonus, netSalary: finalNet }] }) }).then(r => r.json());
        if (res?.success) {
          setPayroll(payroll.map(p => p.id === record.id ? { ...p, status: 'تم الصرف ✅', bonus: finalBonus, netSalary: finalNet } : p));
          const newBonus = { ...bonus }; delete newBonus[record.empId]; setBonus(newBonus);
          showToast(res.message || "تم تسليم الراتب بنجاح 💸", "success");
        }
      }
    } catch (e) { showToast(e.message || "حدث خطأ أثناء صرف الراتب", "error"); }
  };

  const handleConsolidatedPayrollPay = async (pendingRecords, accountId) => {
    if (!currentPayroll || !pendingRecords || pendingRecords.length === 0) return false;
    try {
      const recordsToPay = pendingRecords.map(r => {
        const b = bonus[r.empId] ? parseFloat(bonus[r.empId]) : 0;
        return { ...r, bonus: (r.bonus || 0) + b, netSalary: (r.netSalary || 0) + b };
      }).filter(r => (Number(r.netSalary) || 0) > 0);
      if (recordsToPay.length === 0) {
        showToast("لا توجد سجلات برصيد صافي موجب للصرف ⚠️", "error");
        return false;
      }
      const res = await apiFetch('/api/hr/payroll/disburse-bulk', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ month: currentPayroll.month, account_id: accountId || undefined, records: recordsToPay })
      }).then(r => r.json());
      if (res?.success) {
        showToast(res.message || "تم اعتماد وصرف المسير المجمع بنجاح 💸", "success");
        const paidIds = new Set(recordsToPay.map(r => r.id || r.empId));
        setPayroll(payroll.map(p => (paidIds.has(p.id) || paidIds.has(p.employee_id)) ? { ...p, status: 'تم الصرف ✅' } : p));
        setBonus({});
        if (loadTailorSummaries) loadTailorSummaries();
        if (loadCommissions) loadCommissions();
        return true;
      }
      showToast(res?.message || res?.error || "فشل الصرف المجمع", "error");
    } catch (e) { showToast(e.message || "حدث خطأ أثناء الصرف المجمع", "error"); }
    return false;
  };

  const handleSubmitPayout = async (payload) => {
    try {
      const res = await apiFetch('/api/hr/tailor-payout', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) }).then(r => r.json());
      if (res?.success) {
        showToast(res.message || "تم إصدار سند الصرف وترحيله بنجاح ✅", "success");
        loadTailorSummaries?.(); loadCommissions?.();
        if (res.voucher) setActiveVoucherForPrint(res.voucher);
        return true;
      }
      showToast(res?.message || res?.error || "فشل إصدار السند", "error");
    } catch (e) { showToast(e.message || "فشل إصدار السند", "error"); }
    return false;
  };

  return { activeEmployees, calculateEmployeeCompletedTasks, handleSaveEmployee, toggleEmpStatus, deleteEmp, handleGeneratePayroll, handleSubmitAdvance, handlePaySalary, handleConsolidatedPayrollPay, handleSubmitPayout };
}

export default useHRActions;
