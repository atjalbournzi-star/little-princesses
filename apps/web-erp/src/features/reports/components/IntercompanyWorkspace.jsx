import React, { useCallback, useEffect, useState } from 'react';
import AppModal from '../../../components/ui/AppModal.jsx';
import DataTable from '../../../components/ui/DataTable.jsx';
import KpiCard from '../../../components/ui/KpiCard.jsx';
import { getLocalTodayIso } from '../../../config/constants.js';
import { resolveRoleFlags } from '../../../config/rbac.js';
import {
  createBranchApi, fetchBranches, fetchConsolidationPackage, fetchIcTransfers,
  formatFinNum, getActiveStoredUser, postIcTransferApi, reverseIcTransferApi,
} from '../../../services/api/fin1Api.js';

const INP = 'mt-1 w-full h-8 px-2.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs';
const EMPTY_BR = { code: '', name: '', city: '', country_code: 'YE', default_currency: 'YER' };

export function IntercompanyWorkspace({ accounts = [], dateRange = {}, currentUser = null, showToast }) {
  const { isAdmin, isAccountant } = resolveRoleFlags(getActiveStoredUser(currentUser)?.role);
  const authorized = isAdmin || isAccountant;

  const [branches, setBranches] = useState([]);
  const [transfers, setTransfers] = useState([]);
  const [pkg, setPkg] = useState(null);
  const [scopeBranch, setScopeBranch] = useState('ALL');
  const [elimIc, setElimIc] = useState(true);
  const [busy, setBusy] = useState(false);
  const [showBranchModal, setShowBranchModal] = useState(false);
  const [brForm, setBrForm] = useState(EMPTY_BR);
  const [txForm, setTxForm] = useState({
    transfer_type: 'CASH', transfer_date: getLocalTodayIso(), from_branch_id: '', to_branch_id: '',
    from_account_id: '', to_account_id: '', amount: '', currency: 'YER', exchange_rate: '1', description: '',
  });

  const loadAll = useCallback(async () => {
    if (!authorized) return;
    setBusy(true);
    try {
      const q = {
        ...(scopeBranch && scopeBranch !== 'ALL' ? { branch_id: scopeBranch } : {}),
        ...(dateRange?.start ? { start_date: dateRange.start } : {}),
        ...(dateRange?.end ? { end_date: dateRange.end } : {}),
        eliminate_intercompany: elimIc ? 'true' : 'false',
      };
      const [brs, txs, cons] = await Promise.all([fetchBranches(true), fetchIcTransfers(), fetchConsolidationPackage(q)]);
      setBranches(Array.isArray(brs) ? brs : []);
      setTransfers(Array.isArray(txs) ? txs : []);
      setPkg(cons || null);
    } catch (err) {
      if (showToast) showToast(err.message || 'تعذر تحميل بيانات الفروع والتوحيد', 'error');
    } finally { setBusy(false); }
  }, [authorized, scopeBranch, elimIc, dateRange?.start, dateRange?.end, showToast]);

  useEffect(() => { loadAll(); }, [loadAll]);

  const handleCreateBranch = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      await createBranchApi(brForm);
      if (showToast) showToast('تم إنشاء الفرع الجديد بنجاح');
      setShowBranchModal(false);
      setBrForm(EMPTY_BR);
      await loadAll();
    } catch (err) { if (showToast) showToast(err.message || 'تعذر إنشاء الفرع', 'error'); } finally { setBusy(false); }
  };

  const handlePostTransfer = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      await postIcTransferApi({ ...txForm, amount: Number(txForm.amount), exchange_rate: Number(txForm.exchange_rate || 1) });
      if (showToast) showToast('تم ترحيل التحويل البيني بقيدين متناظرين بنجاح');
      setTxForm((p) => ({ ...p, amount: '', description: '' }));
      await loadAll();
    } catch (err) { if (showToast) showToast(err.message || 'تعذر ترحيل التحويل البيني', 'error'); } finally { setBusy(false); }
  };

  const handleReverse = async (t) => {
    const reason = window.prompt(`سبب عكس التحويل البيني ${t.transfer_no}:`, 'تصحيح محاسبي');
    if (reason === null) return;
    setBusy(true);
    try {
      await reverseIcTransferApi(t.id, reason);
      if (showToast) showToast(`تم عكس التحويل البيني ${t.transfer_no} بنجاح`);
      await loadAll();
    } catch (err) { if (showToast) showToast(err.message || 'تعذر عكس التحويل البيني', 'error'); } finally { setBusy(false); }
  };

  if (!authorized) {
    return <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-rose-200 text-center text-xs font-bold text-rose-600">وصول محصور بالإدارة والمحاسبة فقط.</div>;
  }

  const postableAccs = (accounts || []).filter((a) => !a.is_group).slice(0, 200);
  const activeBranches = branches.filter((b) => b.is_active);
  const brMap = Object.fromEntries(branches.map((b) => [b.id, `${b.code} - ${b.name}`]));
  const bs = pkg?.balance_sheet || {}, isStmt = pkg?.income_statement || {}, elim = pkg?.elimination_summary || {};
  const tbRows = pkg?.trial_balance?.rows || [];

  const txCols = [
    { key: 'transfer_no', header: 'رقم التحويل', mono: true },
    { key: 'transfer_date', header: 'التاريخ', mono: true },
    { key: 'transfer_type', header: 'النوع', mono: true },
    { key: 'from_branch_id', header: 'من فرع', render: (r) => brMap[r.from_branch_id] || r.from_branch_id },
    { key: 'to_branch_id', header: 'إلى فرع', render: (r) => brMap[r.to_branch_id] || r.to_branch_id },
    { key: 'base_amount', header: 'المبلغ الأساسي', numeric: true, render: (r) => `${formatFinNum(r.base_amount)} (${r.currency})` },
    { key: 'status', header: 'الحالة', align: 'center', mono: true },
    { key: 'act', header: 'إجراء', render: (r) => (r.status === 'Posted' ? <button type="button" disabled={busy} onClick={() => handleReverse(r)} className="h-6 px-2.5 rounded-full text-[10px] font-bold bg-rose-50 text-rose-700 border border-rose-200 cursor-pointer">عكس</button> : <span className="text-[10px] text-slate-400">معكوس</span>) },
  ];
  const tbCols = [
    { key: 'code', header: 'الكود', mono: true },
    { key: 'name', header: 'الحساب' },
    { key: 'debit_total', header: 'مجموع مدين', numeric: true, render: (r) => formatFinNum(r.debit_total) },
    { key: 'credit_total', header: 'مجموع دائن', numeric: true, render: (r) => formatFinNum(r.credit_total) },
    { key: 'debit_balance', header: 'رصيد مدين', numeric: true, render: (r) => formatFinNum(r.debit_balance) },
    { key: 'credit_balance', header: 'رصيد دائن', numeric: true, render: (r) => formatFinNum(r.credit_balance) },
  ];

  return (
    <div className="space-y-3 animate-fadeIn" dir="rtl">
      <div className="bg-white dark:bg-[#111C38] border border-slate-200 dark:border-slate-800 rounded-2xl p-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <select value={scopeBranch} onChange={(e) => setScopeBranch(e.target.value)} className="h-8 px-2.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs font-bold">
            <option value="ALL">القوائم الموحدة (كافة الفروع  {branches.length})</option>
            {branches.map((b) => <option key={b.id} value={b.id}>{b.code}  {b.name} {b.is_main ? '(الرئيسي)' : ''}</option>)}
          </select>
          {scopeBranch === 'ALL' && (
            <label className="flex items-center gap-1.5 text-xs font-bold cursor-pointer"><input type="checkbox" checked={elimIc} onChange={(e) => setElimIc(e.target.checked)} /><span>استبعاد جاري الفروع (110/207)</span></label>
          )}
        </div>
        <div className="flex items-center gap-1.5">
          {isAdmin && <button type="button" onClick={() => setShowBranchModal(true)} className="h-8 px-3 rounded-full text-[11px] font-bold bg-rose-600 text-white cursor-pointer">+ إضافة فرع</button>}
          <button type="button" disabled={busy} onClick={loadAll} className="h-8 px-3 rounded-full text-[11px] font-bold border border-slate-200 dark:border-slate-700 cursor-pointer">{busy ? 'تحميل...' : 'تحديث'}</button>
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5">
        <KpiCard label="إجمالي الأصول الموحدة" value={formatFinNum(bs.total_assets || 0)} ltr />
        <KpiCard label="صافي ربح النطاق" value={formatFinNum(isStmt.net_profit || 0)} tone={Number(isStmt.net_profit || 0) >= 0 ? 'emerald' : 'rose'} ltr />
        <KpiCard label="اتزان الميزانية" value={bs.is_balanced !== false ? 'متزنة 0.00' : `فارق ${formatFinNum(bs.diff || 0)}`} tone={bs.is_balanced !== false ? 'emerald' : 'rose'} />
        <KpiCard label="استبعاد التحويلات البينية" value={elim.is_fully_eliminated !== false ? 'مستبعد 0.00' : `فارق ${formatFinNum(elim.elimination_diff || 0)}`} tone={elim.is_fully_eliminated !== false ? 'sky' : 'amber'} chip={`110: ${formatFinNum(elim.due_from_eliminated || 0)}`} />
      </div>

      <form onSubmit={handlePostTransfer} className="bg-white dark:bg-[#111C38] border border-slate-200 dark:border-slate-800 rounded-2xl p-3 space-y-2 text-[11px] font-bold">
        <div className="text-xs font-extrabold">ترحيل تحويل بيني متناظر بين فرعين (Intercompany Transfer)</div>
        <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-8 gap-2 items-end">
          <label>النوع<select value={txForm.transfer_type} onChange={(e) => setTxForm({ ...txForm, transfer_type: e.target.value })} className={INP}><option value="CASH">نقدي (CASH)</option><option value="INVENTORY">مخزون (INVENTORY)</option><option value="EXPENSE_RECHARGE">إعادة تحميل مصروف</option></select></label>
          <label>من فرع<select value={txForm.from_branch_id} onChange={(e) => setTxForm({ ...txForm, from_branch_id: e.target.value })} className={INP} required><option value="">اختر...</option>{activeBranches.map((b) => <option key={b.id} value={b.id}>{b.code} - {b.name}</option>)}</select></label>
          <label>إلى فرع<select value={txForm.to_branch_id} onChange={(e) => setTxForm({ ...txForm, to_branch_id: e.target.value })} className={INP} required><option value="">اختر...</option>{activeBranches.map((b) => <option key={b.id} value={b.id}>{b.code} - {b.name}</option>)}</select></label>
          <label>حساب المصدر<select value={txForm.from_account_id} onChange={(e) => setTxForm({ ...txForm, from_account_id: e.target.value })} className={INP} required><option value="">اختر...</option>{postableAccs.map((a) => <option key={a.id} value={a.id}>{a.code || a.account_code} - {a.name || a.account_name}</option>)}</select></label>
          <label>حساب المستلم<select value={txForm.to_account_id} onChange={(e) => setTxForm({ ...txForm, to_account_id: e.target.value })} className={INP} required><option value="">اختر...</option>{postableAccs.map((a) => <option key={a.id} value={a.id}>{a.code || a.account_code} - {a.name || a.account_name}</option>)}</select></label>
          <label>المبلغ<input type="number" step="0.01" min="0.01" dir="ltr" value={txForm.amount} onChange={(e) => setTxForm({ ...txForm, amount: e.target.value })} className={`${INP} font-mono`} required /></label>
          <label>البيان<input value={txForm.description} onChange={(e) => setTxForm({ ...txForm, description: e.target.value })} className={INP} /></label>
          <button type="submit" disabled={busy || branches.length < 2} className="h-8 px-3 rounded-lg text-xs font-bold bg-rose-600 text-white cursor-pointer disabled:opacity-50">ترحيل التحويل</button>
        </div>
      </form>

      <div className="bg-white dark:bg-[#111C38] border border-slate-200 dark:border-slate-800 rounded-2xl p-3 space-y-2 overflow-x-auto">
        <div className="text-xs font-extrabold">سجل التحويلات البينية بين الفروع</div>
        <DataTable columns={txCols} rows={transfers} rowKey="id" emptyMessage="لا توجد تحويلات بينية مسجلة بعد" />
      </div>

      <div className="bg-white dark:bg-[#111C38] border border-slate-200 dark:border-slate-800 rounded-2xl p-3 space-y-2 overflow-x-auto">
        <div className="text-xs font-extrabold">ميزان المراجعة الموحد / حسب الفرع ({tbRows.length} حساب)</div>
        <DataTable columns={tbCols} rows={tbRows} rowKey="id" emptyMessage="لا توجد حركات محاسبية في النطاق المحدد" />
      </div>

      <AppModal isOpen={showBranchModal} onClose={() => setShowBranchModal(false)} variant="portal" size="md" hideHeader>
        <div className="px-5 py-3 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
          <h3 className="text-xs font-extrabold">إضافة فرع جديد (للمدير العام فقط)</h3>
          <button type="button" onClick={() => setShowBranchModal(false)} className="w-7 h-7 rounded-full border border-slate-200 dark:border-slate-700 text-xs cursor-pointer"></button>
        </div>
        <form onSubmit={handleCreateBranch} className="p-4 space-y-3 text-xs font-bold" dir="rtl">
          <div className="grid grid-cols-2 gap-2">
            <label>رمز الفرع *<input value={brForm.code} onChange={(e) => setBrForm({ ...brForm, code: e.target.value })} placeholder="RYD" className={`${INP} font-mono`} required /></label>
            <label>العملة الافتراضية *<input value={brForm.default_currency} onChange={(e) => setBrForm({ ...brForm, default_currency: e.target.value.toUpperCase() })} maxLength={3} className={`${INP} font-mono`} required /></label>
          </div>
          <label className="block">اسم الفرع *<input value={brForm.name} onChange={(e) => setBrForm({ ...brForm, name: e.target.value })} placeholder="فرع الرياض" className={INP} required /></label>
          <div className="grid grid-cols-2 gap-2">
            <label>المدينة<input value={brForm.city} onChange={(e) => setBrForm({ ...brForm, city: e.target.value })} className={INP} /></label>
            <label>رمز الدولة<input value={brForm.country_code} onChange={(e) => setBrForm({ ...brForm, country_code: e.target.value.toUpperCase() })} className={`${INP} font-mono`} /></label>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setShowBranchModal(false)} className="h-8 px-4 rounded-full border border-slate-200 dark:border-slate-700 cursor-pointer">إلغاء</button>
            <button type="submit" disabled={busy} className="h-8 px-5 rounded-full bg-rose-600 text-white cursor-pointer disabled:opacity-50">حفظ الفرع</button>
          </div>
        </form>
      </AppModal>
    </div>
  );
}

export default IntercompanyWorkspace;
