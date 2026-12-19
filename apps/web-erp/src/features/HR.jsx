import React, { useState, useMemo } from 'react';
import { AdvancesModal as _ext_AdvancesModal } from './hr/components/AdvancesModal.jsx';
import { AdvancesView as _ext_AdvancesView } from './hr/components/AdvancesView.jsx';
import { CommissionsView as _ext_CommissionsView } from './hr/components/CommissionsView.jsx';
import { EmployeeModal as _ext_EmployeeModal } from './hr/components/EmployeeModal.jsx';
import { EmployeeTable as _ext_EmployeeTable } from './hr/components/EmployeeTable.jsx';
import { HRFilterBar as _ext_HRFilterBar } from './hr/components/HRFilterBar.jsx';
import { HRHeader as _ext_HRHeader } from './hr/components/HRHeader.jsx';
import { PayoutModal as _ext_PayoutModal } from './hr/components/PayoutModal.jsx';
import { PayoutVoucher as _ext_PayoutVoucher } from './hr/components/PayoutVoucher.jsx';
import { PayrollView as _ext_PayrollView } from './hr/components/PayrollView.jsx';
import { PieceRateDetailsModal, PiecesModal as _ext_PiecesModal } from './hr/components/PieceRateDetailsModal.jsx';
import { useHRActions } from './hr/hooks/useHRActions.js';
import { useHRData } from './hr/hooks/useHRData.js';
import { CurrencyService } from '../services/currencyService.js';
import { getLocalTodayIso, getLocalMonthIso } from '../config/constants.js';
import { HrAccrualsWorkspace } from './hr/components/HrAccrualsWorkspace.jsx';
// HR.jsx - المنسق والمجمع الرئيسي لإدارة الموارد البشرية والرواتب
export function HR({
  employees = [], setEmployees, payroll = [], setPayroll,
  accounts = [], journal = [], setJournal, factory = [], showToast, currency,
  jobRoles = [], setJobRoles = null, currentUser = null
}) {
  const [activeTab, setActiveTab] = useState('employees');
  const [payrollMonth, setPayrollMonth] = useState(() => getLocalMonthIso());
  const [bonus, setBonus] = useState({});
  const [deduction, setDeduction] = useState({});
  // فلاتر ونوافذ الموظفين والسلف ومستحقات الصرف
  const [searchQuery, setSearchQuery] = useState(''), [roleFilter, setRoleFilter] = useState('all'), [statusFilter, setStatusFilter] = useState('all');
  const [employeeModalOpen, setEmployeeModalOpen] = useState(false), [editingEmployee, setEditingEmployee] = useState(null);
  const [advanceModalOpen, setAdvanceModalOpen] = useState(false), [advanceEmp, setAdvanceEmp] = useState(''), [advanceAmount, setAdvanceAmount] = useState(''), [advanceBox, setAdvanceBox] = useState(''), [advanceNotes, setAdvanceNotes] = useState(''), [submittingAdvance, setSubmittingAdvance] = useState(false);
  const [selectedTailorForPayout, setSelectedTailorForPayout] = useState(null), [payoutCashAccount, setPayoutCashAccount] = useState(''), [payoutMethod, setPayoutMethod] = useState('نقدي / كاش'), [payoutDeductions, setPayoutDeductions] = useState(0), [payoutNotes, setPayoutNotes] = useState(''), [submittingPayout, setSubmittingPayout] = useState(false), [activeVoucherForPrint, setActiveVoucherForPrint] = useState(null);
  const activeCurrDef = CurrencyService.getActiveCurrencyDef(currency);
  const currencyDisplay = currency?.symbol || activeCurrDef.symbol || activeCurrDef.code;
  // استدعاء الخطافات والمكونات بأمان تام من window
  const useData = useHRData || (typeof useHRData !== 'undefined' ? useHRData : () => ({}));
  const useActions = useHRActions || (typeof useHRActions !== 'undefined' ? useHRActions : () => ({}));
  const HRHeader = _ext_HRHeader || (typeof HRHeader !== 'undefined' ? HRHeader : () => null);
  const HRFilterBar = _ext_HRFilterBar || (typeof HRFilterBar !== 'undefined' ? HRFilterBar : () => null);
  const EmployeeTable = _ext_EmployeeTable || (typeof EmployeeTable !== 'undefined' ? EmployeeTable : () => null);
  const CommissionsView = _ext_CommissionsView || (typeof CommissionsView !== 'undefined' ? CommissionsView : () => null);
  const AdvancesView = _ext_AdvancesView || (typeof AdvancesView !== 'undefined' ? AdvancesView : () => null);
  const PayrollView = _ext_PayrollView || (typeof PayrollView !== 'undefined' ? PayrollView : () => null);
  const EmployeeModal = _ext_EmployeeModal || (typeof EmployeeModal !== 'undefined' ? EmployeeModal : () => null);
  const AdvancesModal = _ext_AdvancesModal || (typeof AdvancesModal !== 'undefined' ? AdvancesModal : () => null);
  const PiecesModal = _ext_PiecesModal || PieceRateDetailsModal || (typeof PiecesModal !== 'undefined' ? PiecesModal : () => null);
  const PayoutModal = _ext_PayoutModal || (typeof PayoutModal !== 'undefined' ? PayoutModal : () => null);
  const PayoutVoucher = _ext_PayoutVoucher || (typeof PayoutVoucher !== 'undefined' ? PayoutVoucher : () => null);
  const hrData = useData({ activeTab, payrollMonth });
  const { commissions = [], tailorSummaries = [], selectedTailorForPieces = null, setSelectedTailorForPieces = () => {},
    tailorPieces = [], loadingPieces = false, advances = [], setAdvances = () => {}, loadingAdvances = false, loadCommissions = () => {},
    loadTailorSummaries = () => {}, loadAdvances = () => {}, handleOpenPiecesModal = () => {}, handleLiquidatePieces = () => {} } = hrData || {};
  const currentPayroll = useMemo(() => {
    const recordsForMonth = payroll.filter(p => p.month === payrollMonth);
    if (recordsForMonth.length === 0) return null;
    const mapped = recordsForMonth.map(r => {
      const emp = employees.find(e => e.name === r.empName) || {};
      const tSum = (tailorSummaries || []).find(t => t.employee_name === r.empName || t.employee_id === (r.empId || r.employee_id));
      const isPaid = Boolean(r.status && r.status.includes('تم الصرف'));
      const lCnt = (!isPaid && tSum && tSum.unpaid_pieces_count !== undefined) ? tSum.unpaid_pieces_count : (r.piecesCount || 0);
      const lPiece = (!isPaid && tSum && tSum.unpaid_total_amount !== undefined) ? Number(tSum.unpaid_total_amount) : Number(r.pieceWages ?? (r.type === 'بالقطعة' ? (r.totalDue || 0) : 0));
      const lBase = r.type === 'بالقطعة' ? lPiece : Number(r.baseValue || 0);
      const lExtraBon = Number(r.extraBonus ?? r.extra_bonus ?? (r.type === 'بالقطعة' ? (r.bonus || 0) : 0));
      const lGross = r.type === 'بالقطعة' ? lPiece : (lBase + lPiece);
      const lNet = isPaid ? Number(r.netSalary || 0) : Math.max(0, (lGross + lExtraBon) - Number(r.deductions || 0));
      return {
        id: r.id, empId: r.empId || r.employee_id || r.id, name: r.empName, role: emp.role || 'غير محدد',
        type: r.type, baseSalary: lBase, piecesCount: lCnt, totalDue: lGross, pieceWages: lPiece, extraBonus: lExtraBon, bonus: lExtraBon, deduction: r.deductions,
        netSalary: lNet, status: r.status, piecesStatement: r.piecesStatement || ""
      };
    });
    return { month: payrollMonth, status: mapped.every(r => r.status.includes('تم الصرف')) ? 'مكتمل' : 'قيد الصرف', records: mapped };
  }, [payroll, payrollMonth, employees, tailorSummaries]);
  const hrActions = useActions({
    employees, setEmployees, payroll, setPayroll, journal, setJournal, factory,
    payrollMonth, bonus, setBonus, deduction, currentPayroll, currencyDisplay, showToast,
    setAdvances, setAdvanceModalOpen, setActiveVoucherForPrint, loadTailorSummaries, loadCommissions, commissions
  });
  const { calculateEmployeeCompletedTasks, handleSaveEmployee, toggleEmpStatus, deleteEmp,
    handleGeneratePayroll, handleSubmitAdvance, handlePaySalary, handleConsolidatedPayrollPay, handleSubmitPayout } = hrActions || {};
  const filteredEmployees = useMemo(() => employees.filter(emp => {
    const matchSearch = !searchQuery || emp.name?.toLowerCase().includes(searchQuery.toLowerCase()) || emp.phone?.includes(searchQuery);
    const matchRole = roleFilter === 'all' || emp.role === roleFilter;
    const matchStatus = statusFilter === 'all' || emp.status === statusFilter;
    return matchSearch && matchRole && matchStatus;
  }), [employees, searchQuery, roleFilter, statusFilter]);
  const onAdvanceSubmit = async (e) => {
    if (e) e.preventDefault();
    const amt = parseFloat(advanceAmount);
    if (!amt || amt <= 0) return showToast("يرجى إدخال مبلغ صحيح للسلفة ⚠️", "error");
    if (!advanceEmp) return showToast("يرجى اختيار الموظف ⚠️", "error");
    setSubmittingAdvance(true);
    try {
      const empObj = employees.find(emp => emp.id === advanceEmp || emp.name === advanceEmp);
      const ok = await handleSubmitAdvance({ empId: empObj ? empObj.id : advanceEmp, empName: empObj ? empObj.name : advanceEmp, amount: amt, accountId: advanceBox, notes: advanceNotes });
      if (ok) { setAdvanceModalOpen(false); setAdvanceAmount(''); setAdvanceNotes(''); }
      return ok;
    } finally { setSubmittingAdvance(false); }
  };
  const onPayoutSubmit = async (e) => {
    if (e) e.preventDefault();
    if (!selectedTailorForPayout) return;
    setSubmittingPayout(true);
    try {
      const ok = await handleSubmitPayout({
        employee_name: selectedTailorForPayout.employee_name, employee_id: selectedTailorForPayout.employee_id,
        account_id: payoutCashAccount, payment_method: payoutMethod === 'نقدي / كاش' ? 'Cash' : 'Bank Transfer',
        deductions: parseFloat(payoutDeductions) || 0, notes: payoutNotes, created_by: 'المحاسب العام 🧾'
      });
      if (ok) setSelectedTailorForPayout(null);
    } finally { setSubmittingPayout(false); }
  };
  return (
    <div className="h-[calc(100vh-4.6rem)] max-h-[calc(100vh-4.6rem)] overflow-hidden flex flex-col gap-2.5 bg-transparent dark:bg-[#0B132B] select-none text-right" dir="rtl">
      <HRHeader
        activeTab={activeTab} setActiveTab={setActiveTab} employees={employees}
        payroll={payroll} currentPayroll={currentPayroll} advances={advances}
        commissions={commissions} tailorSummaries={tailorSummaries} currencyDisplay={currencyDisplay}
      />
      <div className="flex-1 min-h-0 overflow-y-auto custom-scrollbar pr-1 pb-14">
        {activeTab === 'employees' && (
          <div className="space-y-2.5">
            <HRFilterBar
              searchQuery={searchQuery} setSearchQuery={setSearchQuery} roleFilter={roleFilter}
              setRoleFilter={setRoleFilter} statusFilter={statusFilter} setStatusFilter={setStatusFilter}
              onOpenAddModal={() => { setEditingEmployee(null); setEmployeeModalOpen(true); }} totalEmployees={employees.length}
              jobRoles={jobRoles} employees={employees}
            />
            <EmployeeTable
              employees={filteredEmployees} currencyDisplay={currencyDisplay}
              calculateEmployeeCompletedTasks={calculateEmployeeCompletedTasks} toggleEmpStatus={toggleEmpStatus}
              deleteEmp={deleteEmp} onEditEmployee={(emp) => { setEditingEmployee(emp); setEmployeeModalOpen(true); }}
              jobRoles={jobRoles}
            />
          </div>
        )}
        {activeTab === 'commissions' && (
          <CommissionsView
            commissions={commissions} tailorSummaries={tailorSummaries} loadCommissions={loadCommissions}
            loadTailorSummaries={loadTailorSummaries} onOpenPiecesModal={(t) => handleOpenPiecesModal(t, showToast)}
            onOpenPayoutModal={(t) => { setSelectedTailorForPayout(t); setPayoutCashAccount(''); setPayoutMethod('نقدي / كاش'); setPayoutDeductions(0); setPayoutNotes(''); }}
            currencyDisplay={currencyDisplay}
          />
        )}
        {activeTab === 'advances' && (
          <AdvancesView
            advances={advances} loadingAdvances={loadingAdvances} payrollMonth={payrollMonth}
            setPayrollMonth={setPayrollMonth} loadAdvances={loadAdvances}
            onOpenNewAdvanceModal={() => { setAdvanceEmp(''); setAdvanceAmount(''); setAdvanceBox(''); setAdvanceNotes(''); setAdvanceModalOpen(true); }}
            onPrintVoucher={(adv) => setActiveVoucherForPrint({
              voucher_no: adv.payment_no || `PAY-ADV-${adv.id}`, date: adv.date ? adv.date.slice(0, 10) : getLocalTodayIso(),
              employee_name: adv.employee_name, payment_method: 'نقدي (كاش)', account_id: adv.account_id || 'ACC-101-1', pieces_count: 0,
              entry_no: adv.entry_no || 'قيد مرحل', net_amount: parseFloat(adv.amount || 0), currency: adv.currency || currencyDisplay,
              title: 'سند صرف سلفة نقدية (Advance Payment Voucher)', notes: adv.notes || `سلفة نقدية للموظف ${adv.employee_name}`, created_by: 'أمين الصندوق'
            })}
            currencyDisplay={currencyDisplay}
          />
        )}
        {activeTab === 'payroll' && (
          <PayrollView
            payrollMonth={payrollMonth} setPayrollMonth={setPayrollMonth} currentPayroll={currentPayroll}
            bonus={bonus} setBonus={setBonus} currencyDisplay={currencyDisplay}
            handleGeneratePayroll={handleGeneratePayroll}
            handleAddAdvance={(rec) => {
              setAdvanceEmp(rec.empId || rec.name); setAdvanceAmount(''); setAdvanceBox('');
              setAdvanceNotes(`سلفة نقدية للموظف ${rec.name} - شهر ${payrollMonth}`); setAdvanceModalOpen(true);
            }}
            handlePaySalary={handlePaySalary}
            handleConsolidatedPayrollPay={handleConsolidatedPayrollPay}
            onOpenPiecesModal={(rec) => handleOpenPiecesModal({
              employee_name: rec.name, employee_id: rec.empId,
              unpaid_pieces_count: rec.piecesCount,
              unpaid_total_amount: rec.pieceWages,
              statusFilter: rec.status?.includes('تم الصرف') ? 'all' : 'unpaid'
            }, showToast)}
          />
        )}
        {activeTab === 'accruals' && <HrAccrualsWorkspace payroll={payroll} currentUser={currentUser} currencyDisplay={currencyDisplay} showToast={showToast} />}
      </div>
      <EmployeeModal
        isOpen={employeeModalOpen} onClose={() => setEmployeeModalOpen(false)}
        onSave={handleSaveEmployee} editingEmployee={editingEmployee} currencyDisplay={currencyDisplay}
        jobRoles={jobRoles} showToast={showToast}
        onAddNewRole={(nr) => { if (setJobRoles) setJobRoles(prev => [...(prev || []).filter(r => r.role_name !== nr.role_name), nr]); }}
      />
      <AdvancesModal
        isOpen={advanceModalOpen} onClose={() => setAdvanceModalOpen(false)} onSubmitAdvance={onAdvanceSubmit}
        employees={employees} advanceEmp={advanceEmp} setAdvanceEmp={setAdvanceEmp}
        advanceAmount={advanceAmount} setAdvanceAmount={setAdvanceAmount} advanceBox={advanceBox}
        setAdvanceBox={setAdvanceBox} advanceNotes={advanceNotes} setAdvanceNotes={setAdvanceNotes}
        submittingAdvance={submittingAdvance} showToast={showToast}
      />
      <PiecesModal
        selectedTailorForPieces={selectedTailorForPieces} onClose={() => setSelectedTailorForPieces(null)}
        loadingPieces={loadingPieces} tailorPieces={tailorPieces} piecesError={hrData.piecesError} currencyDisplay={currencyDisplay}
        showToast={showToast}
        onLiquidatePieces={async (wId, ids) => {
          const res = await handleLiquidatePieces(wId, ids);
          if (showToast) showToast(res?.message || "تم اعتماد وصرف أجور القطع بنجاح 💸", "success");
        }}
        onProceedToPayout={(t) => {
          setSelectedTailorForPieces(null); setSelectedTailorForPayout(t);
          setPayoutCashAccount(''); setPayoutMethod('نقدي / كاش'); setPayoutDeductions(0); setPayoutNotes('');
        }}
      />
      <PayoutModal
        selectedTailorForPayout={selectedTailorForPayout} onClose={() => setSelectedTailorForPayout(null)}
        onSubmitPayout={onPayoutSubmit} payoutCashAccount={payoutCashAccount} setPayoutCashAccount={setPayoutCashAccount}
        payoutMethod={payoutMethod} setPayoutMethod={setPayoutMethod} payoutDeductions={payoutDeductions}
        setPayoutDeductions={setPayoutDeductions} payoutNotes={payoutNotes} setPayoutNotes={setPayoutNotes}
        submittingPayout={submittingPayout} currencyDisplay={currencyDisplay}
      />
      <PayoutVoucher activeVoucherForPrint={activeVoucherForPrint} onClose={() => setActiveVoucherForPrint(null)} />
    </div>
  );
}
export const HRLayout = HR;
export default HR;
