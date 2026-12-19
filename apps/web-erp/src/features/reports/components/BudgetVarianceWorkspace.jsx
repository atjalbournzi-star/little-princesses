import React, { useCallback, useEffect, useState } from 'react';
import AppModal from '../../../components/ui/AppModal.jsx';
import DataTable from '../../../components/ui/DataTable.jsx';
import KpiCard from '../../../components/ui/KpiCard.jsx';
import { resolveRoleFlags } from '../../../config/rbac.js';
import {
  activateBudgetApi, createBudgetRecord, fetchBudgetDetail, fetchBudgets,
  fetchBudgetVariance, formatFinNum, getActiveStoredUser, transferBudgetApi,
  updateBudgetControlModeApi, upsertBudgetLinesApi,
} from '../../../services/api/fin1Api.js';

const INP = 'mt-1 w-full h-8 px-2.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs';
const MONTHS = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12];
const STATUS_STYLE = {
  EXCEEDED: 'bg-rose-50 text-rose-700 border-rose-200',
  WARNING: 'bg-amber-50 text-amber-700 border-amber-200',
  UNDER: 'bg-emerald-50 text-emerald-700 border-emerald-200',
};

export function BudgetVarianceWorkspace({ accounts = [], currentUser = null, showToast }) {
  const { isAdmin, isAccountant } = resolveRoleFlags(getActiveStoredUser(currentUser)?.role);
  const authorized = isAdmin || isAccountant;

  const [budgets, setBudgets] = useState([]);
  const [selectedId, setSelectedId] = useState('');
  const [periodMonth, setPeriodMonth] = useState('');
  const [detail, setDetail] = useState(null);
  const [variance, setVariance] = useState(null);
  const [busy, setBusy] = useState(false);
  const [showNew, setShowNew] = useState(false);
  const [newForm, setNewForm] = useState({ budget_code: '', name: '', fiscal_year: String(new Date().getFullYear()), control_mode: 'ADVISORY', notes: '' });
  const [lineForm, setLineForm] = useState({ account_id: '', period_month: String(new Date().getMonth() + 1), planned_amount: '', notes: '' });
  const [txForm, setTxForm] = useState({ from_line_id: '', to_line_id: '', amount: '', reason: '' });

  const loadBudgets = useCallback(async () => {
    if (!authorized) return;
    setBusy(true);
    try {
      const list = await fetchBudgets();
      const arr = Array.isArray(list) ? list : [];
      setBudgets(arr);
      setSelectedId((prev) => prev || arr.find((b) => b.status === 'ACTIVE')?.id || arr[0]?.id || '');
    } catch (err) {
      if (showToast) showToast(err.message || 'تعذر جلب الموازنات', 'error');
    } finally { setBusy(false); }
  }, [authorized, showToast]);

  const loadSelected = useCallback(async () => {
    if (!authorized || !selectedId) { setDetail(null); setVariance(null); return; }
    setBusy(true);
    try {
      const [det, vr] = await Promise.all([
        fetchBudgetDetail(selectedId),
        fetchBudgetVariance(selectedId, periodMonth ? { period_month: periodMonth } : {}),
      ]);
      setDetail(det || null);
      setVariance(vr || null);
    } catch (err) {
      if (showToast) showToast(err.message || 'تعذر جلب بيانات الموازنة', 'error');
    } finally { setBusy(false); }
  }, [authorized, selectedId, periodMonth, showToast]);

  useEffect(() => { loadBudgets(); }, [loadBudgets]);
  useEffect(() => { loadSelected(); }, [loadSelected]);

  const handleCreateBudget = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      const res = await createBudgetRecord({ ...newForm, fiscal_year: Number(newForm.fiscal_year) });
      if (showToast) showToast('تم إنشاء الموازنة التقديرية بنجاح');
      setShowNew(false);
      setNewForm({ budget_code: '', name: '', fiscal_year: String(new Date().getFullYear()), control_mode: 'ADVISORY', notes: '' });
      await loadBudgets();
      if (res?.id) setSelectedId(res.id);
    } catch (err) {
      if (showToast) showToast(err.message || 'تعذر إنشاء الموازنة', 'error');
    } finally { setBusy(false); }
  };

  const handleActivate = async () => {
    if (!selectedId) return;
    setBusy(true);
    try {
      await activateBudgetApi(selectedId, { control_mode: detail?.budget?.control_mode || 'ADVISORY' });
      if (showToast) showToast('تم اعتماد وتفعيل الموازنة للسنة المالية');
      await loadBudgets();
      await loadSelected();
    } catch (err) {
      if (showToast) showToast(err.message || 'تعذر تفعيل الموازنة', 'error');
    } finally { setBusy(false); }
  };

  const handleControlMode = async (mode) => {
    if (!selectedId) return;
    setBusy(true);
    try {
      await updateBudgetControlModeApi(selectedId, mode);
      if (showToast) showToast(`تم تحديث نمط الرقابة إلى ${mode}`);
      await loadSelected();
    } catch (err) {
      if (showToast) showToast(err.message || 'تعذر تحديث نمط الرقابة', 'error');
    } finally { setBusy(false); }
  };

  const handleUpsertLine = async (e) => {
    e.preventDefault();
    if (!selectedId) return;
    setBusy(true);
    try {
      await upsertBudgetLinesApi(selectedId, {
        lines: [{ account_id: lineForm.account_id, period_month: Number(lineForm.period_month), planned_amount: Number(lineForm.planned_amount), notes: lineForm.notes }],
      });
      if (showToast) showToast('تم حفظ بند الموازنة بنجاح');
      setLineForm((p) => ({ ...p, planned_amount: '', notes: '' }));
      await loadSelected();
    } catch (err) {
      if (showToast) showToast(err.message || 'تعذر حفظ بند الموازنة', 'error');
    } finally { setBusy(false); }
  };

  const handleTransfer = async (e) => {
    e.preventDefault();
    if (!selectedId) return;
    setBusy(true);
    try {
      await transferBudgetApi(selectedId, { ...txForm, amount: Number(txForm.amount) });
      if (showToast) showToast('تم تنفيذ المناقلة بين البندين بنجاح');
      setTxForm({ from_line_id: '', to_line_id: '', amount: '', reason: '' });
      await loadSelected();
    } catch (err) {
      if (showToast) showToast(err.message || 'تعذر تنفيذ المناقلة', 'error');
    } finally { setBusy(false); }
  };

  if (!authorized) {
    return <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-rose-200 text-center text-xs font-bold text-rose-600">وصول محصور بالإدارة والمحاسبة فقط.</div>;
  }

  const hdr = detail?.budget || variance?.budget || null;
  const sum = variance?.summary || {};
  const postableAccs = (accounts || []).filter((a) => !a.is_group);
  const lines = detail?.lines || [];

  const cols = [
    { key: 'account_code', header: 'الكود', mono: true },
    { key: 'account_name', header: 'الحساب' },
    { key: 'period_month', header: 'الشهر', align: 'center', mono: true },
    { key: 'planned_amount', header: 'المخطط', numeric: true, render: (r) => formatFinNum(r.planned_amount) },
    { key: 'revised_amount', header: 'المعدّل', numeric: true, render: (r) => formatFinNum(r.revised_amount) },
    { key: 'actual_amount', header: 'الفعلي (GL)', numeric: true, render: (r) => formatFinNum(r.actual_amount) },
    { key: 'variance_amount', header: 'الانحراف', numeric: true, render: (r) => formatFinNum(r.variance_amount) },
    { key: 'utilization_pct', header: 'الاستهلاك %', numeric: true, render: (r) => `${formatFinNum(r.utilization_pct)}%` },
    { key: 'status', header: 'الحالة', align: 'center', render: (r) => <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold border ${STATUS_STYLE[r.status] || ''}`}>{r.status}</span> },
  ];

  return (
    <div className="space-y-3 animate-fadeIn" dir="rtl">
      <div className="bg-white dark:bg-[#111C38] border border-slate-200 dark:border-slate-800 rounded-2xl p-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <select value={selectedId} onChange={(e) => setSelectedId(e.target.value)} className="h-8 px-2.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs font-bold">
            <option value="">اختر الموازنة...</option>
            {budgets.map((b) => <option key={b.id} value={b.id}>{b.budget_code}  {b.name} ({b.fiscal_year} / {b.status})</option>)}
          </select>
          <select value={periodMonth} onChange={(e) => setPeriodMonth(e.target.value)} className="h-8 px-2.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs">
            <option value="">كل الأشهر</option>
            {MONTHS.map((m) => <option key={m} value={m}>شهر {m}</option>)}
          </select>
          {hdr && (
            <select value={hdr.control_mode || 'ADVISORY'} disabled={busy} onChange={(e) => handleControlMode(e.target.value)} className="h-8 px-2.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs font-mono">
              <option value="OFF">رقابة: OFF</option>
              <option value="ADVISORY">رقابة: ADVISORY</option>
              <option value="HARD_BLOCK">رقابة: HARD_BLOCK</option>
            </select>
          )}
        </div>
        <div className="flex items-center gap-1.5">
          {hdr?.status === 'DRAFT' && <button type="button" disabled={busy} onClick={handleActivate} className="h-8 px-3 rounded-full text-[11px] font-bold bg-emerald-600 text-white cursor-pointer">تفعيل الموازنة</button>}
          <button type="button" onClick={() => setShowNew(true)} className="h-8 px-3 rounded-full text-[11px] font-bold bg-rose-600 text-white cursor-pointer">+ موازنة جديدة</button>
          <button type="button" disabled={busy} onClick={loadSelected} className="h-8 px-3 rounded-full text-[11px] font-bold border border-slate-200 dark:border-slate-700 cursor-pointer">تحديث</button>
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5">
        <KpiCard label="المخطط (Planned)" value={formatFinNum(sum.planned || 0)} ltr />
        <KpiCard label="المعدّل (Revised)" value={formatFinNum(sum.revised || 0)} tone="sky" ltr />
        <KpiCard label="المنصرف الفعلي (GL)" value={formatFinNum(sum.actual || 0)} tone="amber" ltr />
        <KpiCard label="صافي الانحراف" value={formatFinNum(sum.variance || 0)} tone={(sum.exceeded_count || 0) > 0 ? 'rose' : 'emerald'} chip={`${sum.exceeded_count || 0} متجاوز`} ltr />
      </div>

      <div className="bg-white dark:bg-[#111C38] border border-slate-200 dark:border-slate-800 rounded-2xl p-3 overflow-x-auto">
        <DataTable columns={cols} rows={variance?.rows || []} rowKey="line_id" emptyMessage="لا توجد بنود موازنة مسجلة للموازنة المختارة" />
      </div>

      {selectedId && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-3">
          <form onSubmit={handleUpsertLine} className="bg-white dark:bg-[#111C38] border border-slate-200 dark:border-slate-800 rounded-2xl p-3 space-y-2 text-[11px] font-bold">
            <div className="text-xs font-extrabold">إضافة / تحديث بند موازنة</div>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 items-end">
              <label className="col-span-2">الحساب
                <select value={lineForm.account_id} onChange={(e) => setLineForm({ ...lineForm, account_id: e.target.value })} className={INP} required>
                  <option value="">اختر الحساب...</option>
                  {postableAccs.slice(0, 200).map((a) => <option key={a.id} value={a.id}>{a.code || a.account_code} - {a.name || a.account_name}</option>)}
                </select>
              </label>
              <label>الشهر
                <select value={lineForm.period_month} onChange={(e) => setLineForm({ ...lineForm, period_month: e.target.value })} className={INP}>
                  {MONTHS.map((m) => <option key={m} value={m}>{m}</option>)}
                </select>
              </label>
              <label>المبلغ المخطط<input type="number" step="0.01" min="0" value={lineForm.planned_amount} onChange={(e) => setLineForm({ ...lineForm, planned_amount: e.target.value })} className={`${INP} font-mono`} required /></label>
            </div>
            <button type="submit" disabled={busy} className="h-8 px-4 rounded-lg text-xs font-bold bg-rose-600 text-white cursor-pointer disabled:opacity-50">حفظ البند</button>
          </form>

          <form onSubmit={handleTransfer} className="bg-white dark:bg-[#111C38] border border-slate-200 dark:border-slate-800 rounded-2xl p-3 space-y-2 text-[11px] font-bold">
            <div className="text-xs font-extrabold">مناقلة مخصص بين بندين (Zero-Sum Transfer)</div>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 items-end">
              <label>من بند
                <select value={txForm.from_line_id} onChange={(e) => setTxForm({ ...txForm, from_line_id: e.target.value })} className={INP} required>
                  <option value="">اختر...</option>
                  {lines.map((l) => <option key={l.id} value={l.id}>{l.account_code} (ش{l.period_month})</option>)}
                </select>
              </label>
              <label>إلى بند
                <select value={txForm.to_line_id} onChange={(e) => setTxForm({ ...txForm, to_line_id: e.target.value })} className={INP} required>
                  <option value="">اختر...</option>
                  {lines.map((l) => <option key={l.id} value={l.id}>{l.account_code} (ش{l.period_month})</option>)}
                </select>
              </label>
              <label>المبلغ<input type="number" step="0.01" min="0.01" value={txForm.amount} onChange={(e) => setTxForm({ ...txForm, amount: e.target.value })} className={`${INP} font-mono`} required /></label>
              <label>السبب<input value={txForm.reason} onChange={(e) => setTxForm({ ...txForm, reason: e.target.value })} className={INP} /></label>
            </div>
            <button type="submit" disabled={busy || lines.length < 2} className="h-8 px-4 rounded-lg text-xs font-bold bg-slate-800 dark:bg-slate-700 text-white cursor-pointer disabled:opacity-50">تنفيذ المناقلة</button>
          </form>
        </div>
      )}

      <AppModal isOpen={showNew} onClose={() => setShowNew(false)} variant="portal" size="md" hideHeader>
        <div className="px-5 py-3 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
          <h3 className="text-xs font-extrabold">إنشاء موازنة تقديرية جديدة</h3>
          <button type="button" onClick={() => setShowNew(false)} className="w-7 h-7 rounded-full border border-slate-200 dark:border-slate-700 text-xs cursor-pointer"></button>
        </div>
        <form onSubmit={handleCreateBudget} className="p-4 space-y-3 text-xs font-bold" dir="rtl">
          <div className="grid grid-cols-2 gap-2">
            <label>رمز الموازنة *<input value={newForm.budget_code} onChange={(e) => setNewForm({ ...newForm, budget_code: e.target.value })} placeholder="BUD-2026" className={`${INP} font-mono`} required /></label>
            <label>السنة المالية *<input type="number" min="2020" max="2100" value={newForm.fiscal_year} onChange={(e) => setNewForm({ ...newForm, fiscal_year: e.target.value })} className={`${INP} font-mono`} required /></label>
          </div>
          <label className="block">اسم الموازنة *<input value={newForm.name} onChange={(e) => setNewForm({ ...newForm, name: e.target.value })} placeholder="الموازنة التشغيلية السنوية" className={INP} required /></label>
          <label className="block">نمط الرقابة
            <select value={newForm.control_mode} onChange={(e) => setNewForm({ ...newForm, control_mode: e.target.value })} className={INP}>
              <option value="ADVISORY">تحذيري (ADVISORY)</option>
              <option value="HARD_BLOCK">منع صارم (HARD_BLOCK)</option>
              <option value="OFF">معطّل (OFF)</option>
            </select>
          </label>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setShowNew(false)} className="h-8 px-4 rounded-full border border-slate-200 dark:border-slate-700 cursor-pointer">إلغاء</button>
            <button type="submit" disabled={busy} className="h-8 px-5 rounded-full bg-rose-600 text-white cursor-pointer disabled:opacity-50">إنشاء الموازنة</button>
          </div>
        </form>
      </AppModal>
    </div>
  );
}

export default BudgetVarianceWorkspace;
